"""Payload classification and parsing for UPI URIs, Intent links, EMVCo/BharatQR, and URLs."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, unquote_plus, urlencode, urlparse

from ..schemas import ParsedUPIPayload, PayloadType

UPI_URI_RE = re.compile(r"(upi://[a-zA-Z0-9_.-]+(?:\?[^\s<>\"']*)?)", re.IGNORECASE)
INTENT_URI_RE = re.compile(r"(intent://[^\s<>\"']+)", re.IGNORECASE)
HTTP_URL_RE = re.compile(r"(https?://[^\s<>\"']+)", re.IGNORECASE)
BARE_DOMAIN_RE = re.compile(
    r"^(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,24}(?:/[^\s]*)?$",
    re.IGNORECASE,
)


@dataclass
class ClassifiedPayload:
    payload_type: PayloadType
    normalized_payload: str
    upi_details: ParsedUPIPayload | None = None
    url: str | None = None


def _crc16_ccitt(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def _parse_tlv(raw: str) -> tuple[dict[str, str], list[str]]:
    """Safely parse EMVCo Tag-Length-Value payload without raising on bad input."""
    tags: dict[str, str] = {}
    warnings: list[str] = []
    idx = 0
    length_total = len(raw)

    while idx + 4 <= length_total:
        tag = raw[idx : idx + 2]
        len_str = raw[idx + 2 : idx + 4]
        if not len_str.isdigit():
            warnings.append(f"Malformed TLV length at offset {idx}.")
            break
        val_len = int(len_str)
        val_start = idx + 4
        val_end = val_start + val_len
        if val_end > length_total:
            warnings.append(f"Truncated TLV value for tag {tag}.")
            break
        tags[tag] = raw[val_start:val_end]
        idx = val_end

    if idx != length_total and not warnings:
        warnings.append("Trailing unparsed bytes in EMVCo QR.")
    return tags, warnings


def _extract_upi_from_intent(intent_uri: str) -> str | None:
    """Convert Android intent://...#Intent;scheme=upi;... into upi://... if possible."""
    lower = intent_uri.lower()
    if "scheme=upi" not in lower:
        return None
    before_fragment = intent_uri.split("#", 1)[0]
    path_and_query = before_fragment[len("intent://") :]
    return f"upi://{path_and_query}"


def parse_upi_uri(uri: str) -> ParsedUPIPayload:
    """Parse an NPCI upi://pay or upi://mandate URI safely."""
    warnings: list[str] = []
    parsed = urlparse(uri.strip())
    scheme = (parsed.scheme or "upi").lower()
    action = (parsed.netloc or parsed.path or "pay").strip("/").lower() or "pay"

    raw_qs = parse_qs(parsed.query, keep_blank_values=True)
    params: dict[str, str] = {}
    for key, values in raw_qs.items():
        if values:
            params[key.lower()] = unquote_plus(values[0]).strip()

    pa = params.get("pa") or None
    vpa_handle = pa.rsplit("@", 1)[1].lower() if pa and "@" in pa else None
    if pa and "@" not in pa:
        warnings.append("Payee VPA (pa) is missing '@' handle separator.")

    pn = params.get("pn") or None
    am_raw = params.get("am") or None
    am_val: float | None = None
    if am_raw:
        cleaned_am = am_raw.replace(",", "").strip()
        try:
            parsed_float = float(cleaned_am)
            if parsed_float < 0:
                warnings.append("Negative transaction amount detected.")
            else:
                am_val = round(parsed_float, 2)
        except ValueError:
            warnings.append(f"Non-numeric amount parameter: '{am_raw}'.")

    cu = (params.get("cu") or "INR").upper() if params.get("cu") else None
    tn = params.get("tn") or None
    tr = params.get("tr") or None
    mc = params.get("mc") or None
    orgid = params.get("orgid") or None
    mode = params.get("mode") or None
    sign = params.get("sign") or ""
    sign_present = len(sign.strip()) >= 8

    is_merchant_qr = bool(
        (mc and mc.isdigit() and mc != "0000")
        or (orgid and orgid != "000000")
        or sign_present
    )

    return ParsedUPIPayload(
        raw_uri=uri.strip(),
        scheme=scheme,
        action=action,
        pa=pa.lower() if pa else None,
        vpa_handle=vpa_handle,
        pn=pn,
        am=am_val,
        am_raw=am_raw,
        cu=cu,
        tn=tn,
        tr=tr,
        mc=mc,
        orgid=orgid,
        mode=mode,
        sign_present=sign_present,
        is_merchant_qr=is_merchant_qr,
        is_signed_qr=sign_present,
        parse_warnings=warnings,
    )


def parse_emvco_qr(raw_qr: str) -> ParsedUPIPayload:
    """Parse an EMVCo / BharatQR TLV payload starting with '000201'."""
    tags, warnings = _parse_tlv(raw_qr.strip())
    crc_valid: bool | None = None
    if "63" in tags and len(tags["63"]) == 4:
        crc_idx = raw_qr.rfind("6304")
        if crc_idx != -1:
            expected_crc = _crc16_ccitt(raw_qr[: crc_idx + 4].encode("ascii", errors="ignore"))
            try:
                actual_crc = int(tags["63"], 16)
                crc_valid = expected_crc == actual_crc
                if not crc_valid:
                    warnings.append("EMVCo CRC16 checksum mismatch (QR may be altered).")
            except ValueError:
                crc_valid = False
                warnings.append("Invalid non-hex CRC16 checksum in EMVCo QR.")

    pa: str | None = None
    for merchant_tag in ("26", "27", "28"):
        if merchant_tag in tags:
            sub_tags, _ = _parse_tlv(tags[merchant_tag])
            candidate_pa = sub_tags.get("01")
            if candidate_pa and "@" in candidate_pa:
                pa = candidate_pa.strip().lower()
                break

    pn = tags.get("59")
    mc = tags.get("52")
    am_raw = tags.get("54")
    am_val: float | None = None
    if am_raw:
        try:
            am_val = round(float(am_raw), 2)
        except ValueError:
            warnings.append(f"Invalid EMVCo amount tag 54: '{am_raw}'.")

    tn: str | None = None
    if "62" in tags:
        addl_tags, _ = _parse_tlv(tags["62"])
        tn = addl_tags.get("08") or addl_tags.get("05") or addl_tags.get("01")

    query_parts = {}
    if pa:
        query_parts["pa"] = pa
    if pn:
        query_parts["pn"] = pn
    if am_val is not None:
        query_parts["am"] = f"{am_val:.2f}"
    if mc:
        query_parts["mc"] = mc
    if tn:
        query_parts["tn"] = tn
    query_parts["cu"] = "INR"
    canonical_uri = f"upi://pay?{urlencode(query_parts)}" if pa else raw_qr.strip()

    vpa_handle = pa.rsplit("@", 1)[1].lower() if pa and "@" in pa else None
    is_merchant_qr = bool(mc and mc.isdigit() and mc != "0000")

    return ParsedUPIPayload(
        raw_uri=canonical_uri,
        scheme="upi",
        action="pay",
        pa=pa,
        vpa_handle=vpa_handle,
        pn=pn,
        am=am_val,
        am_raw=am_raw,
        cu="INR",
        tn=tn,
        mc=mc,
        sign_present=False,
        is_merchant_qr=is_merchant_qr,
        is_signed_qr=False,
        emvco_crc_valid=crc_valid,
        parse_warnings=warnings,
    )


def classify_and_parse(raw_payload: str) -> ClassifiedPayload:
    """Classify QR or link input into UPI URI, EMVCo QR, HTTP URL, or plain text."""
    text = raw_payload.strip()
    lower = text.lower()

    if lower.startswith("upi://"):
        return ClassifiedPayload(
            payload_type="upi_uri",
            normalized_payload=text,
            upi_details=parse_upi_uri(text),
        )

    if lower.startswith("intent://"):
        extracted = _extract_upi_from_intent(text)
        if extracted:
            return ClassifiedPayload(
                payload_type="upi_uri",
                normalized_payload=extracted,
                upi_details=parse_upi_uri(extracted),
            )

    if text.startswith("000201") and len(text) >= 24:
        return ClassifiedPayload(
            payload_type="emvco_qr",
            normalized_payload=text,
            upi_details=parse_emvco_qr(text),
        )

    if lower.startswith(("http://", "https://")):
        return ClassifiedPayload(
            payload_type="url",
            normalized_payload=text,
            url=text,
        )

    if BARE_DOMAIN_RE.match(text):
        normalized_url = f"https://{text}"
        return ClassifiedPayload(
            payload_type="url",
            normalized_payload=normalized_url,
            url=normalized_url,
        )

    # Check if user pasted a message containing an embedded upi:// or http(s):// link
    upi_match = UPI_URI_RE.search(text)
    if upi_match:
        uri = upi_match.group(1)
        return ClassifiedPayload(
            payload_type="upi_uri",
            normalized_payload=uri,
            upi_details=parse_upi_uri(uri),
        )

    intent_match = INTENT_URI_RE.search(text)
    if intent_match:
        extracted = _extract_upi_from_intent(intent_match.group(1))
        if extracted:
            return ClassifiedPayload(
                payload_type="upi_uri",
                normalized_payload=extracted,
                upi_details=parse_upi_uri(extracted),
            )

    url_match = HTTP_URL_RE.search(text)
    if url_match:
        found_url = url_match.group(1).rstrip(".,);]")
        return ClassifiedPayload(
            payload_type="url",
            normalized_payload=found_url,
            url=found_url,
        )

    return ClassifiedPayload(
        payload_type="plain_text",
        normalized_payload=text,
    )
