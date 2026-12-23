"""Context-Aware Intent Contradiction Engine (Rule-Precision + Lightweight ML Lure Scorer)."""

from __future__ import annotations

import re
from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from ..schemas import ContradictionResult, ParsedUPIPayload, PayloadType, RiskFactor

RECEIVE_LURE_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\b(?:receive|get|collect|claim|accept|deposit|credit(?:ed)?)\b.{0,30}\b(?:money|amount|rs|inr|₹|refund|cashback|prize|reward|payment|advance|fund)\b", "receive / accept money"),
    (r"\b(?:scan|enter\s*pin|pay|approve)\b.{0,30}\b(?:to\s*receive|to\s*accept|to\s*credit|for\s*refund|for\s*cashback|to\s*claim|to\s*get)\b", "scan or enter PIN to receive/accept"),
    (r"\b(?:sent|transferred|credited)\b.{0,30}\b(?:rs|inr|₹|\d{2,6})\b.{0,40}\b(?:accept|receive|claim|scan|pin)\b", "claimed transfer awaiting scan/PIN"),
    (r"\b(?:refund|cashback|lottery|prize|winner|reward|bonus)\b", "refund / reward claim"),
    (r"\b(?:olx|quikr|army\s*officer|marketplace)\b.{0,40}\b(?:advance|token|payment|qr|receive|accept)\b", "marketplace advance payment lure"),
)

KYC_UTILITY_LURE_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\b(?:kyc|pan\s*card|aadhaa?r)\b.{0,35}\b(?:expire|expired|suspend(?:ed)?|block(?:ed)?|deactivat(?:e|ed)|urgent|immediately|today|24\s*hours)\b", "urgent KYC suspension threat"),
    (r"\b(?:urgent|immediately|warning|alert|last\s*chance)\b.{0,35}\b(?:kyc|pan\s*card|aadhaa?r|update|verify)\b", "urgent verification lure"),
    (r"\b(?:electricity|power|bescom|msedcl|water|gas)\b.{0,30}\b(?:disconnect(?:ed)?|cut\s*off|overdue|bill\s*pending|tonight)\b", "utility disconnection threat"),
    (r"\b(?:account|sim|card)\b.{0,25}\b(?:blocked|suspended|deactivated|frozen)\b", "account suspension threat"),
)

# Curated training corpus for lightweight sub-millisecond TF-IDF lure probability scoring
_TRAINING_SAMPLES: tuple[tuple[str, int], ...] = (
    ("Scan this QR code and enter UPI PIN to receive Rs 5000 OLX refund immediately", 1),
    ("Congratulations you won Rs 10000 cashback reward claim via UPI QR", 1),
    ("Dear customer your SBI KYC is expired account will be blocked today verify here", 1),
    ("Electricity power will be disconnected tonight at 930 PM pay pending bill urgent", 1),
    ("I am sending advance money on OLX scan QR and enter pin to get amount", 1),
    ("Paytm cashback voucher claim Rs 2500 enter PIN to receive in bank", 1),
    ("HDFC PAN update urgent click link to avoid netbanking suspension", 1),
    ("Army officer buying bike sending token advance scan QR to credit", 1),
    ("Paid Rs 85 for filter coffee and bun maska at Chai Point", 0),
    ("Monthly grocery bill FreshMart Superstore Koramangala", 0),
    ("Metro parking ticket gate 2 vehicle KA01AB1234", 0),
    ("Split dinner bill with friends pizza and drinks", 0),
    ("Pharmacy medicines invoice 4421 Apollo", 0),
    ("House rent transfer for October month", 0),
    ("Bookstore payment order 1029", 0),
    ("Auto rickshaw fare to MG Road", 0),
)


@lru_cache(maxsize=1)
def _get_lure_classifier() -> Pipeline:
    texts = [t for t, _ in _TRAINING_SAMPLES]
    labels = [y for _, y in _TRAINING_SAMPLES]
    pipeline = Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True)),
            ("clf", LogisticRegression(max_iter=300, random_state=42)),
        ]
    )
    pipeline.fit(texts, labels)
    return pipeline


def _predict_lure_probability(combined_text: str) -> float:
    clean = combined_text.strip()
    if len(clean) < 4:
        return 0.0
    model = _get_lure_classifier()
    prob = float(model.predict_proba([clean])[0][1])
    return round(prob, 3)


def evaluate_contradiction(
    payload_type: PayloadType,
    upi_details: ParsedUPIPayload | None,
    context_text: str | None,
) -> tuple[ContradictionResult, list[RiskFactor]]:
    """Compare claimed user-facing message intent against actual protocol action."""
    text_sources = [part for part in (context_text, upi_details.tn if upi_details else None, upi_details.pn if upi_details else None) if part]
    combined_text = " | ".join(text_sources).strip()

    if upi_details is not None:
        actual_action = (
            "RECURRING_MANDATE"
            if upi_details.action == "mandate"
            else "OUTBOUND_DEBIT"
        )
    elif payload_type == "url":
        actual_action = "EXTERNAL_WEB_LINK"
    else:
        actual_action = "PLAIN_TEXT"

    if not combined_text:
        return (
            ContradictionResult(
                detected=False,
                claimed_intent=None,
                actual_action=actual_action,
                ml_lure_probability=0.0,
            ),
            [],
        )

    ml_prob = _predict_lure_probability(combined_text)
    lowered = combined_text.lower()

    matched_phrases: list[str] = []
    claimed_intent: str | None = None

    for pattern, label in RECEIVE_LURE_PATTERNS:
        m = re.search(pattern, lowered, re.IGNORECASE)
        if m:
            claimed_intent = "receive_money"
            matched_phrases.append(f"{label} ('{m.group(0).strip()}')")

    if claimed_intent is None:
        for pattern, label in KYC_UTILITY_LURE_PATTERNS:
            m = re.search(pattern, lowered, re.IGNORECASE)
            if m:
                claimed_intent = "kyc_or_utility_urgency"
                matched_phrases.append(f"{label} ('{m.group(0).strip()}')")

    factors: list[RiskFactor] = []

    if claimed_intent == "receive_money" and actual_action in {"OUTBOUND_DEBIT", "RECURRING_MANDATE"}:
        amount_str = f"₹{upi_details.am:,.2f}" if (upi_details and upi_details.am is not None) else "money"
        explanation = (
            f"CONTRADICTION: The message claims you will RECEIVE money, "
            f"but this QR/link is a '{upi_details.scheme}://{upi_details.action}' request that "
            f"SENDS {amount_str} OUT of your bank account when you enter your UPI PIN."
            if upi_details
            else "CONTRADICTION: Message promises incoming money, but payload initiates an outbound debit."
        )
        factors.append(
            RiskFactor(
                code="INTENT_CONTRADICTION_DEBIT",
                severity="high",
                points=70,
                title="Scan-to-Receive Lie Detected",
                detail=explanation,
            )
        )
        return (
            ContradictionResult(
                detected=True,
                claimed_intent=claimed_intent,
                actual_action=actual_action,
                ml_lure_probability=ml_prob,
                matched_phrases=matched_phrases,
                explanation=explanation,
            ),
            factors,
        )

    if claimed_intent == "kyc_or_utility_urgency":
        explanation = (
            "URGENCY LURE: Message uses bank KYC expiry, account block, or utility disconnection threats "
            "to pressure you into clicking an unverified link or paying a scammer."
        )
        factors.append(
            RiskFactor(
                code="URGENCY_LURE_CONTEXT",
                severity="high",
                points=40,
                title="KYC / Disconnection Threat Lure",
                detail=explanation,
            )
        )
        return (
            ContradictionResult(
                detected=True,
                claimed_intent=claimed_intent,
                actual_action=actual_action,
                ml_lure_probability=ml_prob,
                matched_phrases=matched_phrases,
                explanation=explanation,
            ),
            factors,
        )

    if ml_prob >= 0.78 and actual_action in {"OUTBOUND_DEBIT", "RECURRING_MANDATE", "EXTERNAL_WEB_LINK"}:
        factors.append(
            RiskFactor(
                code="ML_LURE_SIGNAL",
                severity="medium",
                points=20,
                title="Suspicious Persuasion Language",
                detail=f"Text classifier flagged social-engineering phrasing ({int(ml_prob * 100)}% confidence).",
            )
        )

    return (
        ContradictionResult(
            detected=False,
            claimed_intent=claimed_intent,
            actual_action=actual_action,
            ml_lure_probability=ml_prob,
            matched_phrases=matched_phrases,
            explanation=None,
        ),
        factors,
    )
