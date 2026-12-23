"""Strict Pydantic v2 request and response schemas for UpiSentry API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Verdict = Literal["GREEN", "AMBER", "RED"]
Severity = Literal["high", "medium", "low", "info"]
PayloadType = Literal["upi_uri", "emvco_qr", "url", "plain_text"]
DirectionType = Literal[
    "OUTBOUND_DEBIT",
    "RECURRING_MANDATE",
    "EXTERNAL_WEB_LINK",
    "INFO_ONLY",
]


class AnalyzeRequest(BaseModel):
    """Input payload for pre-transaction QR/link fraud analysis."""

    model_config = ConfigDict(str_strip_whitespace=True)

    payload: str = Field(
        ...,
        min_length=1,
        max_length=4096,
        description="Raw QR payload (upi://pay, EMVCo TLV) or URL/link.",
    )
    context_text: str | None = Field(
        default=None,
        max_length=2000,
        description="Optional SMS or WhatsApp lure text accompanying the QR/link.",
    )
    merchant_tag: str | None = Field(
        default=None,
        max_length=100,
        description="Optional registered shop/parking tag to detect physical QR swaps.",
    )
    check_live_url: bool = Field(
        default=True,
        description="Whether to safely expand shortened HTTP(S) URLs with timeout.",
    )

    @field_validator("payload")
    @classmethod
    def validate_payload_non_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Payload cannot be empty or whitespace.")
        return value


class ParsedUPIPayload(BaseModel):
    """Structured NPCI UPI or EMVCo/BharatQR payment parameters."""

    raw_uri: str
    scheme: str = "upi"
    action: str = "pay"
    pa: str | None = None
    vpa_handle: str | None = None
    pn: str | None = None
    am: float | None = None
    am_raw: str | None = None
    cu: str | None = None
    tn: str | None = None
    tr: str | None = None
    mc: str | None = None
    orgid: str | None = None
    mode: str | None = None
    sign_present: bool = False
    is_merchant_qr: bool = False
    is_signed_qr: bool = False
    emvco_crc_valid: bool | None = None
    parse_warnings: list[str] = Field(default_factory=list)


class URLTraceResult(BaseModel):
    """Result of SSRF-safe URL redirect tracing and domain forensics."""

    original_url: str
    final_url: str
    hops: list[str] = Field(default_factory=list)
    shortener_used: bool = False
    resolved_live: bool = False
    network_status: Literal[
        "ok",
        "timeout",
        "offline_or_blocked",
        "ssrf_blocked",
        "not_applicable",
    ] = "not_applicable"
    embedded_upi_intent: str | None = None
    lookalike_brand: str | None = None
    domain_risk_flags: list[str] = Field(default_factory=list)


class ContradictionResult(BaseModel):
    """Cross-channel mismatch between message lure and decoded payload."""

    detected: bool = False
    claimed_intent: str | None = None
    actual_action: str = "UNKNOWN"
    ml_lure_probability: float = Field(default=0.0, ge=0.0, le=1.0)
    matched_phrases: list[str] = Field(default_factory=list)
    explanation: str | None = None


class MerchantCheckResult(BaseModel):
    """Physical QR standee tamper verification against Merchant Registry."""

    status: Literal[
        "verified_match",
        "tamper_mismatch",
        "unregistered_personal",
        "unregistered_merchant",
        "not_checked",
    ] = "not_checked"
    merchant_tag: str | None = None
    expected_merchant_name: str | None = None
    expected_vpa: str | None = None
    scanned_vpa: str | None = None
    message: str = "No merchant tag provided for physical standee verification."


class RiskFactor(BaseModel):
    """Single explainable security signal contributing to the risk verdict."""

    code: str
    severity: Severity
    points: int
    title: str
    detail: str


class MoneyDirectionCard(BaseModel):
    """Plain-English visual summary of who pays whom and how much."""

    direction: DirectionType
    from_party: str
    to_party: str
    to_vpa: str | None = None
    amount_inr: float | None = None
    headline: str
    plain_english_summary: str


class AnalyzeResponse(BaseModel):
    """Complete explainable risk verdict returned by POST /v1/analyze."""

    request_id: str
    verdict: Verdict
    risk_score: int = Field(..., ge=0, le=100)
    confidence: Literal["high", "medium", "low"]
    payload_type: PayloadType
    safe_handoff_allowed: bool
    handoff_uri: str | None = None
    money_card: MoneyDirectionCard
    upi_details: ParsedUPIPayload | None = None
    url_trace: URLTraceResult | None = None
    contradiction: ContradictionResult
    merchant_check: MerchantCheckResult
    risk_factors: list[RiskFactor] = Field(default_factory=list)
    recommended_action: str
    latency_ms: float
    analysis_mode: Literal["hybrid", "offline_local"]


class MerchantCreateRequest(BaseModel):
    """Register or update a legitimate merchant QR profile for tamper checks."""

    model_config = ConfigDict(str_strip_whitespace=True)

    merchant_tag: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    business_name: str = Field(..., min_length=2, max_length=120)
    verified_vpa: str = Field(..., min_length=5, max_length=120)
    mcc: str = Field(default="5499", min_length=4, max_length=4, pattern=r"^\d{4}$")
    city: str = Field(default="", max_length=80)


class MerchantRecord(BaseModel):
    """Registered merchant QR standee record."""

    merchant_tag: str
    business_name: str
    verified_vpa: str
    mcc: str
    city: str
    is_verified: bool = True
    created_at: str


class ThreatIndicatorRecord(BaseModel):
    """Stored malicious VPA or phishing domain indicator."""

    id: int
    indicator_type: Literal["vpa", "domain", "url"]
    indicator_value: str
    category: str
    severity: Literal["high", "medium"]
    source: str
    notes: str
    created_at: str


class ThreatReportRequest(BaseModel):
    """Community/analyst report to add a suspicious VPA or domain."""

    model_config = ConfigDict(str_strip_whitespace=True)

    indicator_type: Literal["vpa", "domain", "url"]
    indicator_value: str = Field(..., min_length=3, max_length=512)
    category: str = Field(default="user_reported", min_length=2, max_length=60)
    notes: str = Field(default="", max_length=300)


class ScanHistoryItem(BaseModel):
    """Compact audit log item for recent Risk API calls."""

    request_id: str
    payload_type: PayloadType
    payload_preview: str
    verdict: Verdict
    risk_score: int
    latency_ms: float
    summary: str
    created_at: str


class QRDecodeResponse(BaseModel):
    """Result of decoding a QR image upload."""

    decoded: bool
    raw_payload: str | None = None
    decoder_method: str | None = None
    message: str
    analysis: AnalyzeResponse | None = None


class HealthResponse(BaseModel):
    """Service health and database readiness status."""

    status: Literal["ok"]
    service: str
    version: str
    database_ready: bool
    merchants_count: int
    threats_count: int
    recent_scans_count: int
