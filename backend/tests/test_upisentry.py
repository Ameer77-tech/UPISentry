"""Comprehensive automated test suite for UpiSentry backend."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import cv2
import httpx
from fastapi.testclient import TestClient
from PIL import Image, ImageOps

# Point DB to an isolated temporary file before importing app modules
_TEST_DIR = tempfile.TemporaryDirectory()
os.environ["UPISENTRY_DB_PATH"] = str(Path(_TEST_DIR.name) / "test_upisentry.db")

from app.db import db, url_cache  # noqa: E402
from app.engines.url_inspector import trace_url_safely  # noqa: E402
from app.main import app  # noqa: E402
from app.parsers.qr_payload import _crc16_ccitt, classify_and_parse  # noqa: E402


def _build_emvco_qr(pa: str, pn: str, am: str = "250.00", mc: str = "5814") -> str:
    def tlv(tag: str, val: str) -> str:
        return f"{tag}{len(val):02d}{val}"

    merchant_acct = tlv("00", "in.gov.npci") + tlv("01", pa)
    body = (
        tlv("00", "01")
        + tlv("01", "12")
        + tlv("26", merchant_acct)
        + tlv("52", mc)
        + tlv("53", "356")
        + tlv("54", am)
        + tlv("58", "IN")
        + tlv("59", pn)
        + tlv("60", "Bengaluru")
        + "6304"
    )
    crc = _crc16_ccitt(body.encode("ascii"))
    return f"{body}{crc:04X}"


def _encode_qr_png(payload: str) -> bytes:
    encoder = cv2.QRCodeEncoder.create()
    matrix = encoder.encode(payload)
    padded = cv2.copyMakeBorder(matrix, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255)
    pil_qr = Image.fromarray(padded).resize((320, 320), Image.Resampling.NEAREST)
    buf = io.BytesIO()
    pil_qr.save(buf, format="PNG")
    return buf.getvalue()


class UpiSentryBackendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        db.initialize()
        cls.client = TestClient(app)

    def setUp(self) -> None:
        url_cache.clear()

    def test_health_starts_clean_without_fake_seed_data(self) -> None:
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "ok")
        self.assertTrue(data["database_ready"])
        self.assertGreaterEqual(data["merchants_count"], 0)
        self.assertGreaterEqual(data["threats_count"], 0)

    def test_scan_to_receive_contradiction_detected(self) -> None:
        res = self.client.post(
            "/v1/analyze",
            json={
                "payload": "upi://pay?pa=unknown99@ybl&pn=Cashback%20Desk&am=5000&cu=INR",
                "context_text": "Congratulations! Scan this QR and enter UPI PIN to receive ₹5000 cashback.",
                "check_live_url": False,
            },
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["verdict"], "RED")
        self.assertFalse(body["safe_handoff_allowed"])
        self.assertTrue(body["contradiction"]["detected"])
        self.assertEqual(body["contradiction"]["claimed_intent"], "receive_money")
        self.assertIn("TRAP: SENDS", body["money_card"]["headline"])

        # Hinglish phrasing without "refund" or "advance"
        hinglish_res = self.client.post(
            "/v1/analyze",
            json={
                "payload": "upi://pay?pa=vikram91@ybl&pn=Vikram&am=4200&cu=INR",
                "context_text": "Bhaiya I transferred 4200, scan QR and enter UPI PIN to accept money",
                "check_live_url": False,
            },
        )
        self.assertEqual(hinglish_res.status_code, 200)
        self.assertEqual(hinglish_res.json()["verdict"], "RED")
        self.assertTrue(hinglish_res.json()["contradiction"]["detected"])

    def test_legitimate_dynamic_merchant_qr_no_false_positive(self) -> None:
        self.client.post(
            "/v1/merchants",
            json={
                "merchant_tag": "freshmart-koramangala",
                "business_name": "FreshMart Superstore",
                "verified_vpa": "freshmart.pos@hdfcbank",
                "mcc": "5411",
                "city": "Bengaluru",
            },
        )
        res = self.client.post(
            "/v1/analyze",
            json={
                "payload": "upi://pay?pa=freshmart.pos@hdfcbank&pn=FreshMart%20Superstore&am=1240.50&cu=INR&mc=5411&tn=Grocery%20Bill&sign=MEUCIQDvalidSignature12345",
                "context_text": "Monthly grocery bill FreshMart Superstore Koramangala",
                "merchant_tag": "freshmart-koramangala",
                "check_live_url": False,
            },
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["verdict"], "GREEN")
        self.assertTrue(body["safe_handoff_allowed"])
        self.assertEqual(body["merchant_check"]["status"], "verified_match")
        self.assertEqual(body["money_card"]["amount_inr"], 1240.50)

    def test_physical_qr_tamper_swap_and_merchant_registration(self) -> None:
        create_resp = self.client.post(
            "/v1/merchants",
            json={
                "merchant_tag": "metro-gate-test",
                "business_name": "Metro Test Parking",
                "verified_vpa": "metro.test@sbi",
                "mcc": "7523",
                "city": "Bengaluru",
            },
        )
        self.assertEqual(create_resp.status_code, 201)

        tamper_resp = self.client.post(
            "/v1/analyze",
            json={
                "payload": "upi://pay?pa=fraudster123@ybl&pn=Metro%20Parking&cu=INR",
                "merchant_tag": "metro-gate-test",
                "check_live_url": False,
            },
        )
        self.assertEqual(tamper_resp.status_code, 200)
        body = tamper_resp.json()
        self.assertEqual(body["verdict"], "RED")
        self.assertEqual(body["merchant_check"]["status"], "tamper_mismatch")
        self.assertFalse(body["safe_handoff_allowed"])

    def test_upi_mandate_and_intent_wrapper_parsing(self) -> None:
        intent_uri = "intent://mandate?pa=auto.sub@ybl&pn=Prize%20Club&am=1999&cu=INR#Intent;scheme=upi;package=com.phonepe.app;end"
        res = self.client.post(
            "/v1/analyze",
            json={
                "payload": intent_uri,
                "context_text": "Claim your reward amount by approving this UPI request",
                "check_live_url": False,
            },
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["verdict"], "RED")
        self.assertEqual(body["payload_type"], "upi_uri")
        self.assertEqual(body["upi_details"]["action"], "mandate")
        self.assertEqual(body["money_card"]["direction"], "RECURRING_MANDATE")

    def test_emvco_bharatqr_valid_and_tampered_crc(self) -> None:
        valid_qr = _build_emvco_qr("shop.pos@icici", "Corner Shop", am="80.00", mc="5814")
        res_ok = self.client.post(
            "/v1/analyze",
            json={"payload": valid_qr, "check_live_url": False},
        )
        self.assertEqual(res_ok.status_code, 200)
        body_ok = res_ok.json()
        self.assertEqual(body_ok["payload_type"], "emvco_qr")
        self.assertTrue(body_ok["upi_details"]["emvco_crc_valid"])
        self.assertEqual(body_ok["verdict"], "GREEN")

        bad_crc_qr = valid_qr[:-1] + ("0" if valid_qr[-1] != "0" else "1")
        res_bad = self.client.post(
            "/v1/analyze",
            json={"payload": bad_crc_qr, "check_live_url": False},
        )
        self.assertEqual(res_bad.status_code, 200)
        body_bad = res_bad.json()
        self.assertFalse(body_bad["upi_details"]["emvco_crc_valid"])
        self.assertEqual(body_bad["verdict"], "RED")

    def test_malformed_emvco_never_crashes(self) -> None:
        parsed = classify_and_parse("0002015999broken_truncated_tlv")
        self.assertEqual(parsed.payload_type, "emvco_qr")
        self.assertIsNotNone(parsed.upi_details)
        self.assertGreater(len(parsed.upi_details.parse_warnings), 0)

    def test_official_domain_vs_lookalike_phishing(self) -> None:
        safe_res = self.client.post(
            "/v1/analyze",
            json={"payload": "https://www.onlinesbi.sbi/personal/login", "check_live_url": False},
        )
        self.assertEqual(safe_res.status_code, 200)
        self.assertEqual(safe_res.json()["verdict"], "GREEN")
        self.assertIsNone(safe_res.json()["url_trace"]["lookalike_brand"])

        uidai_res = self.client.post(
            "/v1/analyze",
            json={
                "payload": "https://uidai.gov.in/en/my-aadhaar/update-aadhaar.html",
                "context_text": "Check your Aadhaar update status on the official UIDAI portal",
                "check_live_url": False,
            },
        )
        self.assertEqual(uidai_res.status_code, 200)
        self.assertEqual(uidai_res.json()["verdict"], "GREEN")
        self.assertFalse(uidai_res.json()["contradiction"]["detected"])

        phish_res = self.client.post(
            "/v1/analyze",
            json={"payload": "https://hdfc-pan-verify.top/kyc", "check_live_url": False},
        )
        self.assertEqual(phish_res.status_code, 200)
        phish_body = phish_res.json()
        self.assertEqual(phish_body["verdict"], "RED")
        self.assertEqual(phish_body["url_trace"]["lookalike_brand"], "HDFC Bank")

    def test_ssrf_internal_urls_are_blocked(self) -> None:
        for internal_url in (
            "http://127.0.0.1:8000/health",
            "http://169.254.169.254/latest/meta-data/",
            "http://localhost:3000/secret",
        ):
            res = self.client.post(
                "/v1/analyze",
                json={"payload": internal_url, "check_live_url": True},
            )
            self.assertEqual(res.status_code, 200)
            body = res.json()
            self.assertEqual(body["url_trace"]["network_status"], "ssrf_blocked")
            codes = {f["code"] for f in body["risk_factors"]}
            self.assertIn("INTERNAL_NETWORK_URL", codes)

    def test_shortener_offline_graceful_fallback(self) -> None:
        with patch("app.engines.url_inspector.httpx.AsyncClient") as mock_client_cls:
            instance = mock_client_cls.return_value.__aenter__.return_value
            instance.get = AsyncMock(side_effect=httpx.ConnectError("Network unreachable"))

            res = self.client.post(
                "/v1/analyze",
                json={"payload": "https://bit.ly/3xDemoLink", "check_live_url": True},
            )
            self.assertEqual(res.status_code, 200)
            body = res.json()
            self.assertEqual(body["verdict"], "AMBER")
            self.assertEqual(body["url_trace"]["network_status"], "offline_or_blocked")
            self.assertTrue(body["url_trace"]["shortener_used"])

    def test_mocked_redirect_to_hidden_upi_intent(self) -> None:
        transport = httpx.MockTransport(
            lambda request: (
                httpx.Response(302, headers={"Location": "https://reward-claim.xyz/promo"})
                if "bit.ly" in str(request.url)
                else httpx.Response(
                    200,
                    headers={"Content-Type": "text/html"},
                    text='<html><body><a href="upi://pay?pa=trap.claim@ybl&pn=Reward&am=4999&cu=INR">Claim</a></body></html>',
                )
            )
        )

        real_async_client = httpx.AsyncClient
        with (
            patch("app.engines.url_inspector._check_ssrf_sync", return_value=(True, None)),
            patch(
                "app.engines.url_inspector.httpx.AsyncClient",
                side_effect=lambda **kwargs: real_async_client(
                    transport=transport,
                    **{k: v for k, v in kwargs.items() if k != "transport"},
                ),
            ),
        ):
            import asyncio

            trace = asyncio.run(trace_url_safely("https://bit.ly/claim-now", check_live=True))
            self.assertTrue(trace.resolved_live)
            self.assertTrue(trace.shortener_used)
            self.assertEqual(trace.final_url, "https://reward-claim.xyz/promo")
            self.assertEqual(
                trace.embedded_upi_intent,
                "upi://pay?pa=trap.claim@ybl&pn=Reward&am=4999&cu=INR",
            )

    def test_qr_image_upload_validation_and_blank_image(self) -> None:
        empty_resp = self.client.post(
            "/v1/decode-qr-image",
            files={"file": ("empty.png", b"", "image/png")},
        )
        self.assertEqual(empty_resp.status_code, 400)

        bad_resp = self.client.post(
            "/v1/decode-qr-image",
            files={"file": ("corrupt.png", b"not-an-image", "image/png")},
        )
        self.assertEqual(bad_resp.status_code, 400)

        buf = io.BytesIO()
        Image.new("RGB", (200, 200), color=(255, 255, 255)).save(buf, format="PNG")
        blank_resp = self.client.post(
            "/v1/decode-qr-image",
            files={"file": ("blank.png", buf.getvalue(), "image/png")},
        )
        self.assertEqual(blank_resp.status_code, 200)
        self.assertFalse(blank_resp.json()["decoded"])

    def test_real_qr_light_and_dark_mode_decode_and_analyze(self) -> None:
        qr_bytes = _encode_qr_png("upi://pay?pa=trap.user@okaxis&pn=Refund&am=15000&cu=INR")

        decode_resp = self.client.post(
            "/v1/decode-qr-image",
            files={"file": ("trap.png", qr_bytes, "image/png")},
            data={
                "context_text": "Scan QR and enter PIN to receive Rs 15000 refund",
                "auto_analyze": "true",
                "check_live_url": "false",
            },
        )
        self.assertEqual(decode_resp.status_code, 200)
        body = decode_resp.json()
        self.assertTrue(body["decoded"])
        self.assertIn("trap.user@okaxis", body["raw_payload"])
        self.assertEqual(body["analysis"]["verdict"], "RED")

        # Dark-mode inverted QR (white modules on black background)
        dark_img = ImageOps.invert(Image.open(io.BytesIO(qr_bytes)).convert("RGB"))
        dark_buf = io.BytesIO()
        dark_img.save(dark_buf, format="PNG")
        dark_resp = self.client.post(
            "/v1/decode-qr-image",
            files={"file": ("dark_mode_qr.png", dark_buf.getvalue(), "image/png")},
            data={"auto_analyze": "true", "check_live_url": "false"},
        )
        self.assertEqual(dark_resp.status_code, 200)
        self.assertTrue(dark_resp.json()["decoded"])
        self.assertIn("trap.user@okaxis", dark_resp.json()["raw_payload"])

    def test_bare_domain_and_embedded_sms_payload_extraction(self) -> None:
        bare_res = self.client.post(
            "/v1/analyze",
            json={"payload": "sbi-kyc-update.xyz/login", "check_live_url": False},
        )
        self.assertEqual(bare_res.status_code, 200)
        self.assertEqual(bare_res.json()["payload_type"], "url")
        self.assertEqual(bare_res.json()["verdict"], "RED")

        sms_res = self.client.post(
            "/v1/analyze",
            json={
                "payload": "Pay here to claim refund: upi://pay?pa=refund.desk99@ybl&am=2500&cu=INR",
                "context_text": "Click to receive Rs 2500 refund",
                "check_live_url": False,
            },
        )
        self.assertEqual(sms_res.status_code, 200)
        self.assertEqual(sms_res.json()["payload_type"], "upi_uri")
        self.assertEqual(sms_res.json()["verdict"], "RED")

    def test_threat_reporting_and_audit_logs(self) -> None:
        report_resp = self.client.post(
            "/v1/threats/report",
            json={
                "indicator_type": "vpa",
                "indicator_value": "fresh.scam.test@ybl",
                "category": "olx_scam",
                "notes": "Reported during automated test",
            },
        )
        self.assertEqual(report_resp.status_code, 201)

        analyze_resp = self.client.post(
            "/v1/analyze",
            json={"payload": "upi://pay?pa=fresh.scam.test@ybl&cu=INR", "check_live_url": False},
        )
        self.assertEqual(analyze_resp.status_code, 200)
        self.assertEqual(analyze_resp.json()["verdict"], "RED")
        codes = {f["code"] for f in analyze_resp.json()["risk_factors"]}
        self.assertIn("KNOWN_MALICIOUS_VPA", codes)

        scans_resp = self.client.get("/v1/scans/recent?limit=5")
        self.assertEqual(scans_resp.status_code, 200)
        self.assertGreaterEqual(len(scans_resp.json()), 1)

    def test_invalid_payload_returns_422(self) -> None:
        res = self.client.post("/v1/analyze", json={"payload": "   "})
        self.assertEqual(res.status_code, 422)

    def test_fake_empty_tel_and_non_upi_plain_text_never_return_green(self) -> None:
        empty_tel = self.client.post(
            "/v1/analyze",
            json={"payload": "tel:", "check_live_url": False},
        )
        self.assertEqual(empty_tel.status_code, 200)
        self.assertEqual(empty_tel.json()["verdict"], "RED")
        self.assertFalse(empty_tel.json()["safe_handoff_allowed"])

        ussd_tel = self.client.post(
            "/v1/analyze",
            json={"payload": "tel:*99*1*3#", "check_live_url": False},
        )
        self.assertEqual(ussd_tel.status_code, 200)
        self.assertEqual(ussd_tel.json()["verdict"], "RED")

        plain_qr = self.client.post(
            "/v1/analyze",
            json={"payload": "Random non-UPI text QR", "check_live_url": False},
        )
        self.assertEqual(plain_qr.status_code, 200)
        self.assertEqual(plain_qr.json()["verdict"], "AMBER")
        self.assertNotEqual(plain_qr.json()["verdict"], "GREEN")

        fake_template = self.client.post(
            "/v1/analyze",
            json={"payload": "upi://pay?pa=yourname@bank&pn=Your%20Shop%20Name&cu=INR", "check_live_url": False},
        )
        self.assertEqual(fake_template.status_code, 200)
        self.assertEqual(fake_template.json()["verdict"], "RED")
        self.assertFalse(fake_template.json()["safe_handoff_allowed"])
        codes = {f["code"] for f in fake_template.json()["risk_factors"]}
        self.assertIn("PLACEHOLDER_OR_FAKE_QR", codes)

        for edge_payload, edge_ctx, expected_verdict in (
            ("http://198.51.100.42/sbi-login", None, "RED"),
            ("https://sbi.co.in@evil-phish.top/login", None, "RED"),
            ("tel:+919876543210", "Scan QR and enter PIN to receive Rs 5000 refund", "RED"),
            ("upi://pay?pa=invalidvpa&pn=Shop&cu=INR", None, "RED"),
        ):
            edge_res = self.client.post(
                "/v1/analyze",
                json={"payload": edge_payload, "context_text": edge_ctx, "check_live_url": False},
            )
            self.assertEqual(edge_res.status_code, 200)
            self.assertEqual(edge_res.json()["verdict"], expected_verdict, msg=f"Failed edge: {edge_payload}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
