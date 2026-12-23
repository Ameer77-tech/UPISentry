"""FastAPI application entry point for UpiSentry Risk & Safe-Scanner Engine."""

from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import CORS_ORIGINS
from .db import db
from .engines.risk_scorer import analyze_payload
from .parsers.image_qr import decode_qr_from_bytes
from .schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    HealthResponse,
    MerchantCreateRequest,
    MerchantRecord,
    QRDecodeResponse,
    ScanHistoryItem,
    ThreatIndicatorRecord,
    ThreatReportRequest,
)

logger = logging.getLogger("upisentry")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

MAX_IMAGE_UPLOAD_BYTES = 10 * 1024 * 1024


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite schema cleanly on startup."""
    db.initialize()
    logger.info("UpiSentry database initialized at %s", db.db_path)
    yield


app = FastAPI(
    title="UpiSentry Risk & Safe-Scanner API",
    description="Sub-second pre-transaction detection for fraudulent UPI QR codes and phishing/quishing links.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Ensure unexpected errors never leak raw tracebacks or crash with non-JSON 500s."""
    corr_id = uuid.uuid4().hex[:8]
    logger.exception("Unhandled error [%s] on %s %s: %s", corr_id, request.method, request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_server_error",
            "message": "An unexpected error occurred while processing your request.",
            "correlation_id": corr_id,
        },
    )


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check() -> HealthResponse:
    """Check service and SQLite readiness."""
    stats = db.get_stats()
    return HealthResponse(
        status="ok",
        service="upisentry-backend",
        version="1.0.0",
        database_ready=True,
        merchants_count=stats["merchants_count"],
        threats_count=stats["threats_count"],
        recent_scans_count=stats["recent_scans_count"],
    )


@app.post("/v1/analyze", response_model=AnalyzeResponse, tags=["Risk Engine"])
async def analyze_endpoint(request: AnalyzeRequest) -> AnalyzeResponse:
    """Analyze a UPI QR payload, EMVCo string, or URL with optional message lure context."""
    return await analyze_payload(request, db)


@app.post("/v1/decode-qr-image", response_model=QRDecodeResponse, tags=["Risk Engine"])
async def decode_qr_image_endpoint(
    file: UploadFile = File(..., description="PNG/JPG/WEBP image containing a QR code"),
    context_text: str | None = Form(default=None),
    merchant_tag: str | None = Form(default=None),
    auto_analyze: bool = Form(default=True),
    check_live_url: bool = Form(default=True),
) -> QRDecodeResponse:
    """Decode a QR image upload and optionally run full risk analysis immediately."""
    raw_bytes = await file.read(MAX_IMAGE_UPLOAD_BYTES + 1)
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(raw_bytes) > MAX_IMAGE_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds 10 MB upload limit.")

    decoded_text, method = decode_qr_from_bytes(raw_bytes)
    if method == "invalid_image":
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid image.")

    if not decoded_text:
        return QRDecodeResponse(
            decoded=False,
            raw_payload=None,
            decoder_method=method,
            message="No readable QR code detected in the uploaded image. Try a clearer crop.",
            analysis=None,
        )

    analysis_result: AnalyzeResponse | None = None
    if auto_analyze:
        analysis_result = await analyze_payload(
            AnalyzeRequest(
                payload=decoded_text,
                context_text=context_text,
                merchant_tag=merchant_tag,
                check_live_url=check_live_url,
            ),
            db,
        )

    return QRDecodeResponse(
        decoded=True,
        raw_payload=decoded_text,
        decoder_method=method,
        message="QR code decoded successfully.",
        analysis=analysis_result,
    )


@app.get("/v1/merchants", response_model=list[MerchantRecord], tags=["Merchant Registry"])
async def list_merchants() -> list[MerchantRecord]:
    """List verified merchant QR profiles used for physical tamper checks."""
    rows = db.list_merchants()
    return [MerchantRecord(**{**row, "is_verified": bool(row["is_verified"])}) for row in rows]


@app.post("/v1/merchants", response_model=MerchantRecord, status_code=201, tags=["Merchant Registry"])
async def register_merchant(req: MerchantCreateRequest) -> MerchantRecord:
    """Register or update a legitimate merchant standee VPA."""
    if "@" not in req.verified_vpa:
        raise HTTPException(status_code=422, detail="verified_vpa must be a valid UPI ID containing '@'.")
    row = db.upsert_merchant(
        merchant_tag=req.merchant_tag,
        business_name=req.business_name,
        verified_vpa=req.verified_vpa,
        mcc=req.mcc,
        city=req.city,
    )
    return MerchantRecord(**{**row, "is_verified": bool(row["is_verified"])})


@app.get("/v1/threats", response_model=list[ThreatIndicatorRecord], tags=["Threat Intel"])
async def list_threats() -> list[ThreatIndicatorRecord]:
    """List reported malicious VPAs and phishing domains."""
    return [ThreatIndicatorRecord(**row) for row in db.list_threats()]


@app.post("/v1/threats/report", response_model=ThreatIndicatorRecord, status_code=201, tags=["Threat Intel"])
async def report_threat(req: ThreatReportRequest) -> ThreatIndicatorRecord:
    """Submit a suspicious VPA, domain, or URL to the threat registry."""
    if req.indicator_type == "vpa" and "@" not in req.indicator_value:
        raise HTTPException(status_code=422, detail="VPA indicator must contain '@'.")
    row = db.add_threat_report(
        indicator_type=req.indicator_type,
        indicator_value=req.indicator_value,
        category=req.category,
        notes=req.notes,
    )
    return ThreatIndicatorRecord(**row)


@app.get("/v1/scans/recent", response_model=list[ScanHistoryItem], tags=["Audit Logs"])
async def list_recent_scans(limit: int = 20) -> list[ScanHistoryItem]:
    """Return recent scan verdicts and latencies."""
    safe_limit = max(1, min(limit, 100))
    return [ScanHistoryItem(**row) for row in db.get_recent_scans(limit=safe_limit)]
