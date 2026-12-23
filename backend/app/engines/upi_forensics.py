"""Structural NPCI UPI payload forensics and Merchant QR Tamper verification."""

from __future__ import annotations

from ..config import (
    CONSUMER_UPI_HANDLES,
    FAKE_OR_PLACEHOLDER_HANDLES,
    KNOWN_UPI_PSP_HANDLES,
    PLACEHOLDER_UPI_TERMS,
    UPI_DECEPTIVE_KEYWORDS,
)
from ..db import DatabaseManager
from ..schemas import MerchantCheckResult, ParsedUPIPayload, RiskFactor

SUSPICIOUS_VPA_PREFIXES: tuple[str, ...] = (
    "refund",
    "cashback",
    "olx",
    "helpdesk",
    "customercare",
    "kyc",
    "support",
    "prize",
    "lottery",
    "verify",
    "claim",
)


def analyze_upi_payload(
    upi: ParsedUPIPayload,
    merchant_tag: str | None,
    db: DatabaseManager,
) -> tuple[MerchantCheckResult, list[RiskFactor]]:
    """Inspect UPI structural fields, threat-intel VPA hits, and physical QR tampering."""
    factors: list[RiskFactor] = []

    if not upi.pa:
        factors.append(
            RiskFactor(
                code="MISSING_PAYEE_VPA",
                severity="high",
                points=55,
                title="Missing Payee UPI ID (VPA)",
                detail="Payload does not contain a valid payee address ('pa').",
            )
        )

    for warn in upi.parse_warnings:
        if "missing '@'" in warn.lower():
            factors.append(
                RiskFactor(
                    code="INVALID_VPA_FORMAT",
                    severity="high",
                    points=65,
                    title="Invalid UPI ID Format (Missing '@')",
                    detail="A real UPI payment ID must contain '@' followed by a bank handle (e.g., name@ybl).",
                )
            )
            continue
        factors.append(
            RiskFactor(
                code="MALFORMED_UPI_PARAM",
                severity="medium",
                points=25,
                title="Malformed Payment Payload",
                detail=warn,
            )
        )

    if upi.emvco_crc_valid is False:
        factors.append(
            RiskFactor(
                code="EMVCO_CRC_INVALID",
                severity="high",
                points=55,
                title="Corrupted / Tampered BharatQR Checksum",
                detail="EMVCo CRC16 checksum failed; QR payload may have been modified.",
            )
        )

    if upi.action == "mandate":
        factors.append(
            RiskFactor(
                code="UPI_AUTOPAY_MANDATE",
                severity="medium",
                points=35,
                title="Recurring Auto-Debit Mandate",
                detail="This QR sets up recurring automatic deductions from your bank account.",
            )
        )

    # 1. Known malicious VPA check
    if upi.pa:
        vpa_threat = db.find_threat("vpa", upi.pa)
        if vpa_threat:
            factors.append(
                RiskFactor(
                    code="KNOWN_MALICIOUS_VPA",
                    severity="high",
                    points=75,
                    title=f"Blacklisted Scam UPI ID ({upi.pa})",
                    detail=f"Matched threat database ({vpa_threat['category']}): {vpa_threat['notes']}",
                )
            )

    # 2. Merchant QR Tamper Registry check
    merchant_check = MerchantCheckResult(scanned_vpa=upi.pa, merchant_tag=merchant_tag)
    if merchant_tag:
        registered = db.get_merchant_by_tag(merchant_tag)
        if registered:
            expected_vpa = registered["verified_vpa"].lower()
            expected_name = registered["business_name"]
            if upi.pa and upi.pa.lower() == expected_vpa:
                merchant_check = MerchantCheckResult(
                    status="verified_match",
                    merchant_tag=merchant_tag,
                    expected_merchant_name=expected_name,
                    expected_vpa=expected_vpa,
                    scanned_vpa=upi.pa,
                    message=f"Verified match with registered merchant '{expected_name}'.",
                )
                factors.append(
                    RiskFactor(
                        code="MERCHANT_VERIFIED_MATCH",
                        severity="info",
                        points=-15,
                        title="Verified Merchant QR Match",
                        detail=f"Payee VPA '{upi.pa}' matches registered standee for {expected_name}.",
                    )
                )
            else:
                merchant_check = MerchantCheckResult(
                    status="tamper_mismatch",
                    merchant_tag=merchant_tag,
                    expected_merchant_name=expected_name,
                    expected_vpa=expected_vpa,
                    scanned_vpa=upi.pa,
                    message=(
                        f"PHYSICAL QR TAMPER ALERT: Expected '{expected_vpa}' ({expected_name}), "
                        f"but scanned QR sends money to '{upi.pa or 'unknown'}'."
                    ),
                )
                factors.append(
                    RiskFactor(
                        code="MERCHANT_QR_TAMPER",
                        severity="high",
                        points=75,
                        title="Physical QR Sticker Swap Detected",
                        detail=merchant_check.message,
                    )
                )
        else:
            merchant_check = MerchantCheckResult(
                status="unregistered_merchant",
                merchant_tag=merchant_tag,
                scanned_vpa=upi.pa,
                message=f"Merchant tag '{merchant_tag}' is not yet enrolled in the Merchant Registry.",
            )
    elif upi.pa:
        matched_merchant = db.get_merchant_by_vpa(upi.pa)
        if matched_merchant:
            merchant_check = MerchantCheckResult(
                status="verified_match",
                merchant_tag=matched_merchant["merchant_tag"],
                expected_merchant_name=matched_merchant["business_name"],
                expected_vpa=matched_merchant["verified_vpa"],
                scanned_vpa=upi.pa,
                message=f"Recognized verified merchant: {matched_merchant['business_name']}.",
            )
            factors.append(
                RiskFactor(
                    code="KNOWN_VERIFIED_MERCHANT",
                    severity="info",
                    points=-10,
                    title="Recognized Verified Merchant",
                    detail=f"Payee belongs to registered merchant '{matched_merchant['business_name']}'.",
                )
            )
        elif not upi.is_merchant_qr:
            merchant_check = MerchantCheckResult(
                status="unregistered_personal",
                scanned_vpa=upi.pa,
                message="Unverified personal P2P UPI ID (missing merchant MCC and NPCI signature).",
            )

    # 3. Deceptive keywords inside UPI parameters (`pn`, `tn`, `pa`)
    upi_text_blob = " ".join(filter(None, [upi.pn, upi.tn, upi.pa])).lower()
    deceptive_hits = [kw for kw in UPI_DECEPTIVE_KEYWORDS if kw in upi_text_blob]
    if deceptive_hits:
        factors.append(
            RiskFactor(
                code="DECEPTIVE_UPI_METADATA",
                severity="high",
                points=40,
                title="Deceptive Payee Name or Note",
                detail=f"UPI fields contain social-engineering keywords: {', '.join(sorted(set(deceptive_hits))[:4])}.",
            )
        )

    # 4. Suspicious personal VPA prefix on consumer PSP handle
    if upi.pa and "@" in upi.pa:
        local_part, handle = upi.pa.split("@", 1)
        if handle in CONSUMER_UPI_HANDLES and any(prefix in local_part for prefix in SUSPICIOUS_VPA_PREFIXES):
            factors.append(
                RiskFactor(
                    code="IMPERSONATOR_VPA_PATTERN",
                    severity="high",
                    points=35,
                    title="Impersonation Pattern in UPI ID",
                    detail=f"Consumer P2P handle '@{handle}' uses deceptive prefix '{local_part}'.",
                )
            )

        # 4b. Placeholder / template QR check (e.g. yourname@bank, Your Shop Name)
        pn_lower = (upi.pn or "").lower()
        matched_placeholder = [
            term for term in PLACEHOLDER_UPI_TERMS if term in local_part or term in pn_lower
        ]
        if matched_placeholder or handle in FAKE_OR_PLACEHOLDER_HANDLES:
            factors.append(
                RiskFactor(
                    code="PLACEHOLDER_OR_FAKE_QR",
                    severity="high",
                    points=70,
                    title="Fake or Template Placeholder UPI QR",
                    detail=(
                        f"UPI ID '{upi.pa}' or name '{upi.pn or ''}' uses dummy/placeholder values "
                        "instead of a real registered bank account."
                    ),
                )
            )
        elif handle not in KNOWN_UPI_PSP_HANDLES:
            factors.append(
                RiskFactor(
                    code="UNRECOGNIZED_UPI_HANDLE",
                    severity="medium",
                    points=30,
                    title=f"Unrecognized UPI Bank Handle (@{handle})",
                    detail=(
                        f"'@{handle}' is not a standard NPCI bank/PSP handle (such as @ybl, @okaxis, @oksbi, @paytm). "
                        "Verify the recipient carefully before paying."
                    ),
                )
            )

    # 5. Structural distinction: Personal pre-filled QR vs. Legitimate Merchant Dynamic QR
    if not upi.is_merchant_qr and merchant_check.status != "verified_match":
        if upi.am is not None and upi.am > 0:
            severity = "high" if upi.am >= 2000 else "medium"
            pts = 35 if upi.am >= 2000 else 25
            factors.append(
                RiskFactor(
                    code="PREFILLED_PERSONAL_DEBIT",
                    severity=severity,
                    points=pts,
                    title=f"Pre-Filled ₹{upi.am:,.2f} Request to Personal Account",
                    detail=(
                        "Unlike verified merchant checkout QRs, this personal P2P QR locks in an amount "
                        "without a Merchant Category Code (MCC) or digital signature."
                    ),
                )
            )
        else:
            factors.append(
                RiskFactor(
                    code="UNVERIFIED_PERSONAL_P2P",
                    severity="medium",
                    points=25,
                    title="Unverified Personal P2P QR",
                    detail=(
                        "No Merchant Category Code (MCC) or NPCI digital signature found. "
                        "Confirm the recipient's real name before paying."
                    ),
                )
            )
    elif upi.is_merchant_qr and not upi.is_signed_qr and merchant_check.status != "verified_match":
        factors.append(
            RiskFactor(
                code="UNSIGNED_MERCHANT_QR",
                severity="info",
                points=5,
                title="Merchant MCC Present (Unsigned Static QR)",
                detail=f"Merchant Category Code '{upi.mc}' present, though cryptographic signature ('sign') is absent.",
            )
        )
    elif upi.is_signed_qr:
        factors.append(
            RiskFactor(
                code="NPCI_SIGNED_QR",
                severity="info",
                points=-10,
                title="NPCI Cryptographic Signature Present",
                detail="QR includes a digital 'sign' parameter issued by a payment service provider.",
            )
        )

    return merchant_check, factors
