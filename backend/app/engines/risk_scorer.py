"""Unified Risk Scoring Orchestrator and Money-Direction Card Generator."""

from __future__ import annotations

import time
import uuid

from ..db import DatabaseManager
from ..parsers.qr_payload import classify_and_parse, parse_upi_uri
from ..schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    ContradictionResult,
    MerchantCheckResult,
    MoneyDirectionCard,
    ParsedUPIPayload,
    RiskFactor,
    URLTraceResult,
    Verdict,
)
from .contradiction import evaluate_contradiction
from .upi_forensics import analyze_upi_payload
from .url_inspector import score_url_trace, trace_url_safely


def _build_money_card(
    payload_type: str,
    upi_details: ParsedUPIPayload | None,
    url_trace: URLTraceResult | None,
    contradiction: ContradictionResult,
) -> MoneyDirectionCard:
    if upi_details is not None:
        to_party = upi_details.pn or upi_details.pa or "Unknown Recipient"
        amt = upi_details.am
        amt_text = f"₹{amt:,.2f}" if amt is not None else "an entered amount"
        direction = "RECURRING_MANDATE" if upi_details.action == "mandate" else "OUTBOUND_DEBIT"

        if direction == "RECURRING_MANDATE":
            headline = f"AUTHORIZES RECURRING AUTO-DEBIT TO {to_party.upper()}"
            summary = (
                f"Approving this QR sets up automatic future deductions ({amt_text}) "
                f"from your bank account to {upi_details.pa or to_party}."
            )
        elif contradiction.detected and contradiction.claimed_intent == "receive_money":
            headline = f"TRAP: SENDS {amt_text} FROM YOUR BANK TO {to_party.upper()}"
            summary = (
                f"Even though the message promises you will receive money, scanning and entering "
                f"your UPI PIN will SEND {amt_text} OUT of your bank account to {upi_details.pa or to_party}."
            )
        else:
            headline = f"SENDS {amt_text} OUT OF YOUR BANK TO {to_party}"
            summary = (
                f"Your bank account will SEND {amt_text} to {to_party}"
                + (f" ({upi_details.pa})" if upi_details.pa else "")
                + ". UPI QR scans never deposit money into your account."
            )

        return MoneyDirectionCard(
            direction=direction,
            from_party="YOUR BANK ACCOUNT",
            to_party=to_party,
            to_vpa=upi_details.pa,
            amount_inr=amt,
            headline=headline,
            plain_english_summary=summary,
        )

    if url_trace is not None:
        return MoneyDirectionCard(
            direction="EXTERNAL_WEB_LINK",
            from_party="YOUR DEVICE / BROWSER",
            to_party=url_trace.final_url,
            to_vpa=None,
            amount_inr=None,
            headline="OPENS EXTERNAL WEBSITE (NOT A DIRECT UPI PAYMENT)",
            plain_english_summary=(
                f"This QR/link navigates your browser to '{url_trace.final_url}'. "
                "Do not enter banking PINs, OTPs, or PAN details on unfamiliar sites."
            ),
        )

    return MoneyDirectionCard(
        direction="INFO_ONLY",
        from_party="YOUR DEVICE",
        to_party="Plain Text QR",
        to_vpa=None,
        amount_inr=None,
        headline="NON-PAYMENT TEXT PAYLOAD",
        plain_english_summary="This QR does not contain a UPI payment intent or web link.",
    )


async def analyze_payload(req: AnalyzeRequest, db: DatabaseManager) -> AnalyzeResponse:
    """Execute full multi-layer fraud analysis under sub-second latency guarantees."""
    start = time.perf_counter()
    request_id = uuid.uuid4().hex[:12]

    classified = classify_and_parse(req.payload)
    payload_type = classified.payload_type
    upi_details = classified.upi_details
    url_trace: URLTraceResult | None = None
    risk_factors: list[RiskFactor] = []

    analysis_mode: str = "offline_local"

    # 1. URL tracing & phishing/brand analysis if input is a web link
    if classified.url:
        url_trace = await trace_url_safely(classified.url, check_live=req.check_live_url)
        if url_trace.resolved_live:
            analysis_mode = "hybrid"
        risk_factors.extend(score_url_trace(url_trace, db))

        # If redirect or HTML uncovered an embedded upi:// or intent:// payment trigger, parse it too!
        if url_trace.embedded_upi_intent and upi_details is None:
            intent_classified = classify_and_parse(url_trace.embedded_upi_intent)
            if intent_classified.upi_details:
                upi_details = intent_classified.upi_details
            else:
                upi_details = parse_upi_uri(url_trace.embedded_upi_intent)

    # 2. Structural UPI Forensics & Merchant Tamper Registry
    merchant_check = MerchantCheckResult()
    if upi_details is not None:
        merchant_check, upi_factors = analyze_upi_payload(upi_details, req.merchant_tag, db)
        risk_factors.extend(upi_factors)
    if payload_type == "plain_text":
        raw_text = req.payload.strip()
        lower_text = raw_text.lower()

        if lower_text.startswith(("javascript:", "data:", "vbscript:", "file:")):
            risk_factors.append(
                RiskFactor(
                    code="DANGEROUS_URI_SCHEME",
                    severity="high",
                    points=85,
                    title="Dangerous Script or Local File QR",
                    detail=f"QR uses an unsafe '{lower_text.split(':', 1)[0]}:' scheme instead of a UPI payment.",
                )
            )
        elif lower_text.startswith(("tel:", "sms:", "smsto:", "mmsto:")):
            scheme, rest = lower_text.split(":", 1)
            target = rest.strip()
            if not target:
                risk_factors.append(
                    RiskFactor(
                        code="EMPTY_FAKE_ACTION_QR",
                        severity="high",
                        points=75,
                        title="Fake / Broken Action QR ('" + scheme + ":')",
                        detail=(
                            f"This QR contains an empty '{scheme}:' command with no phone number or UPI payment ID. "
                            "Fake QRs like this are not valid for UPI payments."
                        ),
                    )
                )
            elif "*" in target or "#" in target:
                risk_factors.append(
                    RiskFactor(
                        code="USSD_DIALER_TRAP_QR",
                        severity="high",
                        points=80,
                        title="Hidden USSD / Dialer Code QR",
                        detail=f"QR triggers a phone dialer code ('{raw_text}') which can execute silent banking/SIM commands.",
                    )
                )
            else:
                risk_factors.append(
                    RiskFactor(
                        code="PHONE_DIAL_OR_SMS_QR",
                        severity="medium",
                        points=45,
                        title=f"Opens Phone {'Dialer' if scheme == 'tel' else 'SMS'} (Not a UPI Payment)",
                        detail=f"Scanning this QR does not pay via UPI—it opens your {scheme.upper()} app for '{target}'.",
                    )
                )
        else:
            risk_factors.append(
                RiskFactor(
                    code="UNRECOGNIZED_QR_FORMAT",
                    severity="medium",
                    points=35,
                    title="Not a Valid UPI Payment QR",
                    detail="Payload does not contain a valid UPI payment ID (`upi://`) or web link. Do not treat this as a verified merchant QR.",
                )
            )

    # 3. Cross-Channel Context Contradiction Engine
    contradiction, contra_factors = evaluate_contradiction(
        payload_type=payload_type,
        upi_details=upi_details,
        context_text=req.context_text,
    )
    risk_factors.extend(contra_factors)

    # Escalate phone/SMS action QRs accompanied by payment/refund lures
    if (
        payload_type == "plain_text"
        and contradiction.claimed_intent == "receive_money"
        and any(f.code == "PHONE_DIAL_OR_SMS_QR" for f in risk_factors)
    ):
        risk_factors.append(
            RiskFactor(
                code="INTENT_CONTRADICTION_DEBIT",
                severity="high",
                points=40,
                title="Fake Refund Phone-Call Trap",
                detail="Message promises incoming money/refund, but this QR opens your phone dialer or SMS app instead of a real payment.",
            )
        )

    # 3.5 Guard: non-UPI plain text paired with receive_money lure should also flag contradiction clearly
    if (
        payload_type == "plain_text"
        and any(f.code == "PHONE_DIAL_OR_SMS_QR" for f in risk_factors)
        and contradiction.claimed_intent == "receive_money"
        and not contradiction.detected
    ):
        contradiction.detected = True
        contradiction.explanation = (
            "Message claims you will receive money/refund, but this QR opens your phone dialer or SMS app."
        )
    raw_score = sum(factor.points for factor in risk_factors)
    risk_score = max(0, min(100, raw_score))

    critical_codes = {
        "INTENT_CONTRADICTION_DEBIT",
        "MERCHANT_QR_TAMPER",
        "KNOWN_MALICIOUS_VPA",
        "KNOWN_MALICIOUS_URL",
        "KNOWN_MALICIOUS_DOMAIN",
        "BRAND_IMPERSONATION",
        "URL_USERINFO_SPOOF",
        "EMVCO_CRC_INVALID",
        "DANGEROUS_URI_SCHEME",
        "EMPTY_FAKE_ACTION_QR",
        "USSD_DIALER_TRAP_QR",
        "PLACEHOLDER_OR_FAKE_QR",
        "INVALID_VPA_FORMAT",
    }
    has_critical_hit = any(f.code in critical_codes for f in risk_factors)

    if has_critical_hit or risk_score >= 60:
        verdict: Verdict = "RED"
        risk_score = max(risk_score, 75 if has_critical_hit else 60)
    elif risk_score >= 25:
        verdict = "AMBER"
    else:
        verdict = "GREEN"

    # Sort highest severity/points factors first for UI clarity
    risk_factors.sort(key=lambda f: f.points, reverse=True)

    # Safe handoff allowed only for UPI payloads that are not RED
    handoff_uri = upi_details.raw_uri if upi_details else None
    safe_handoff_allowed = bool(handoff_uri and verdict != "RED")

    if verdict == "RED":
        recommended_action = (
            "DO NOT PAY or follow this QR. Block the sender and report suspicious scams on 1930 or cybercrime.gov.in."
        )
        confidence = "high"
    elif verdict == "AMBER":
        recommended_action = (
            "PROCEED WITH CAUTION: Verify the recipient's real name and purpose directly before opening your UPI app."
            if handoff_uri
            else "NOT A VERIFIED UPI QR: Do not treat this as a valid shop payment QR unless you expected plain text or a phone number."
        )
        confidence = "medium"
    else:
        recommended_action = (
            "SAFE TO PROCEED: Verified payment details. You can tap 'Pay in UPI App' to complete payment."
            if handoff_uri
            else "Verified official destination—no threats detected."
        )
        confidence = "high"

    money_card = _build_money_card(payload_type, upi_details, url_trace, contradiction)
    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)

    # Persist anonymized audit log safely (never fail request if logging fails)
    try:
        db.log_scan(
            request_id=request_id,
            raw_payload=req.payload,
            payload_type=payload_type,
            verdict=verdict,
            risk_score=risk_score,
            latency_ms=latency_ms,
            summary=money_card.headline,
        )
    except Exception:
        pass

    return AnalyzeResponse(
        request_id=request_id,
        verdict=verdict,
        risk_score=risk_score,
        confidence=confidence,
        payload_type=payload_type,
        safe_handoff_allowed=safe_handoff_allowed,
        handoff_uri=handoff_uri,
        money_card=money_card,
        upi_details=upi_details,
        url_trace=url_trace,
        contradiction=contradiction,
        merchant_check=merchant_check,
        risk_factors=risk_factors,
        recommended_action=recommended_action,
        latency_ms=latency_ms,
        analysis_mode=analysis_mode,  # type: ignore[arg-type]
    )
