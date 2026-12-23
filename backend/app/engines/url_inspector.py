"""SSRF-safe URL unshortener, HTML intent extractor, and lookalike brand detector."""

from __future__ import annotations

import asyncio
import difflib
import ipaddress
import re
import socket
import unicodedata
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from ..config import (
    BRAND_KEYWORDS,
    KNOWN_SHORTENERS,
    MAX_HTML_BYTES,
    MAX_REDIRECT_HOPS,
    OFFICIAL_BRAND_DOMAINS,
    PHISHING_URL_KEYWORDS,
    REDIRECT_TIMEOUT_SECONDS,
    SUSPICIOUS_TLDS,
)
from ..db import DatabaseManager, url_cache
from ..schemas import RiskFactor, URLTraceResult

UPI_OR_INTENT_RE = re.compile(r"((?:upi|intent)://[^\s\"'<>]+)", re.IGNORECASE)
JS_REDIRECT_RE = re.compile(
    r"(?:window\.location(?:\.href)?|location\.replace)\s*(?:=|\()\s*[\"']([^\"']+)[\"']",
    re.IGNORECASE,
)


def _normalize_leet(token: str) -> str:
    nfkc = unicodedata.normalize("NFKC", token).lower()
    return (
        nfkc.replace("0", "o")
        .replace("1", "i")
        .replace("3", "e")
        .replace("4", "a")
        .replace("5", "s")
        .replace("rn", "m")
    )


def _extract_host(url: str) -> str:
    parsed = urlparse(url)
    return (parsed.hostname or "").strip().lower().rstrip(".")


def _is_official_domain(host: str) -> str | None:
    """Return official brand name if host exactly matches or is a subdomain of an official domain."""
    for brand, domains in OFFICIAL_BRAND_DOMAINS.items():
        for official in domains:
            if host == official or host.endswith(f".{official}"):
                return brand
    return None


def detect_brand_impersonation(host: str, full_url: str) -> tuple[str | None, list[str]]:
    """Detect typosquatting, homoglyphs, risky TLDs, and phishing keywords."""
    flags: list[str] = []
    if not host:
        return None, ["Missing hostname in URL"]

    if _is_official_domain(host):
        return None, []

    if host.startswith("xn--") or ".xn--" in host:
        flags.append("Punycode/IDN homoglyph domain encoding detected")

    # IP-literal URL check
    try:
        ipaddress.ip_address(host)
        flags.append("Raw IP address used instead of a registered domain name")
    except ValueError:
        pass

    tld = host.rsplit(".", 1)[-1] if "." in host else ""
    if tld in SUSPICIOUS_TLDS:
        flags.append(f"High-abuse TLD (.{tld}) frequently used in phishing links")

    parsed = urlparse(full_url)
    if parsed.scheme.lower() == "http":
        flags.append("Insecure HTTP (non-TLS) link")

    if "@" in parsed.netloc:
        flags.append("Deceptive '@' userinfo trick in URL authority")

    # Check raw IP or suspicious domain paired with brand keywords in path/query (e.g. http://198.51.100.42/sbi-login)
    path_and_query = f"{parsed.path} {parsed.query}".lower()
    sub_and_domain = host.replace("-", " ").replace(".", " ")
    tokens = [t for t in re.split(r"[^a-z0-9]+", sub_and_domain) if t]

    matched_keywords = [kw for kw in PHISHING_URL_KEYWORDS if kw in host.lower() or kw in path_and_query]
    if matched_keywords:
        flags.append(f"Urgency/credential keywords in URL: {', '.join(sorted(set(matched_keywords))[:4])}")

    impersonated_brand: str | None = None
    # 1. Direct keyword containment in non-official domain
    collapsed_host = re.sub(r"[^a-z0-9]", "", _normalize_leet(host))
    for brand, keywords in BRAND_KEYWORDS.items():
        for kw in keywords:
            if kw in collapsed_host:
                impersonated_brand = brand
                flags.append(f"Impersonates official brand '{brand}' on non-official domain '{host}'")
                break
        if impersonated_brand:
            break

    # 1b. Brand keyword in URL path/query when hosted on a raw IP or URL using '@' userinfo spoofing
    has_ip_or_userinfo = any(
        ("Raw IP address" in f) or ("userinfo trick" in f) for f in flags
    )
    if not impersonated_brand and has_ip_or_userinfo:
        collapsed_path = re.sub(r"[^a-z0-9]", "", _normalize_leet(f"{parsed.netloc} {path_and_query}"))
        for brand, keywords in BRAND_KEYWORDS.items():
            for kw in keywords:
                if kw in collapsed_path:
                    impersonated_brand = brand
                    flags.append(f"Impersonates official brand '{brand}' via deceptive IP/userinfo URL")
                    break
            if impersonated_brand:
                break

    # 2. Fuzzy similarity against brand keywords (catches e.g. 'hdfcbnak', 'sbl-kyc')
    if not impersonated_brand:
        for token in tokens:
            norm_token = _normalize_leet(token)
            if len(norm_token) < 3:
                continue
            for brand, keywords in BRAND_KEYWORDS.items():
                for kw in keywords:
                    if len(kw) < 3:
                        continue
                    ratio = difflib.SequenceMatcher(None, norm_token, kw).ratio()
                    if ratio >= 0.82 and norm_token != kw:
                        impersonated_brand = brand
                        flags.append(
                            f"Lookalike domain token '{token}' closely mimics '{brand}' ({int(ratio * 100)}% match)"
                        )
                        break
                if impersonated_brand:
                    break
            if impersonated_brand:
                break

    return impersonated_brand, flags


def _is_forbidden_ip(ip_str: str) -> bool:
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def _check_ssrf_sync(url: str) -> tuple[bool, str | None]:
    """Validate URL scheme/host and block internal/private networks before connecting."""
    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"}:
        return False, "Non-HTTP(S) scheme blocked"

    host = _extract_host(url)
    if not host:
        return False, "Empty hostname"

    if host in {"localhost", "0.0.0.0"} or host.endswith((".local", ".internal", ".localhost")):
        return False, f"Internal hostname '{host}' blocked for SSRF safety"

    # Literal IP check
    try:
        ipaddress.ip_address(host)
        if _is_forbidden_ip(host):
            return False, f"Private/reserved IP '{host}' blocked for SSRF safety"
        return True, None
    except ValueError:
        pass

    # Best-effort DNS resolution check (if offline, allow caller to hit httpx timeout/connect error gracefully)
    try:
        addr_info = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
        for info in addr_info:
            resolved_ip = info[4][0]
            if _is_forbidden_ip(resolved_ip):
                return False, f"Domain '{host}' resolves to private/reserved IP '{resolved_ip}'"
    except socket.gaierror:
        # DNS failed (e.g. offline environment); let HTTP step report offline_or_blocked cleanly
        pass

    return True, None


def _extract_embedded_intent_from_html(html_text: str, base_url: str) -> tuple[str | None, str | None]:
    """Extract hidden meta-refresh redirect or embedded upi:// / intent:// links."""
    upi_match = UPI_OR_INTENT_RE.search(html_text)
    embedded_upi = upi_match.group(1) if upi_match else None

    meta_redirect: str | None = None
    try:
        soup = BeautifulSoup(html_text, "html.parser")
        for meta in soup.find_all("meta"):
            http_equiv = str(meta.get("http-equiv", "")).lower()
            if http_equiv == "refresh":
                content = str(meta.get("content", ""))
                url_part = re.search(r"url\s*=\s*([^;\s\"']+)", content, re.IGNORECASE)
                if url_part:
                    meta_redirect = urljoin(base_url, url_part.group(1).strip())
                    break
        if not embedded_upi:
            for anchor in soup.find_all("a", href=True):
                href = str(anchor["href"]).strip()
                if href.lower().startswith(("upi://", "intent://")):
                    embedded_upi = href
                    break
    except Exception:
        pass

    if not meta_redirect:
        js_match = JS_REDIRECT_RE.search(html_text)
        if js_match:
            candidate = js_match.group(1).strip()
            if candidate.lower().startswith(("upi://", "intent://")):
                embedded_upi = embedded_upi or candidate
            else:
                meta_redirect = urljoin(base_url, candidate)

    return embedded_upi, meta_redirect


async def trace_url_safely(raw_url: str, check_live: bool = True) -> URLTraceResult:
    """Safely unshorten URLs across up to MAX_REDIRECT_HOPS without SSRF or unhandled errors."""
    cache_key = f"{int(check_live)}:{raw_url}"
    cached = url_cache.get(cache_key)
    if cached is not None:
        return cached

    current_url = raw_url.strip()
    hops: list[str] = [current_url]
    orig_host = _extract_host(current_url)
    shortener_used = orig_host in KNOWN_SHORTENERS

    network_status: str = "not_applicable"
    resolved_live = False
    embedded_upi_intent: str | None = None

    if check_live:
        safe, _reason = await asyncio.to_thread(_check_ssrf_sync, current_url)
        if not safe:
            network_status = "ssrf_blocked"
        else:
            timeout = httpx.Timeout(REDIRECT_TIMEOUT_SECONDS)
            try:
                async with httpx.AsyncClient(
                    timeout=timeout,
                    follow_redirects=False,
                    headers={"User-Agent": "UpiSentry-RiskScanner/1.0"},
                ) as client:
                    for _hop in range(MAX_REDIRECT_HOPS):
                        safe_hop, _ = await asyncio.to_thread(_check_ssrf_sync, current_url)
                        if not safe_hop:
                            network_status = "ssrf_blocked"
                            break

                        resp = await client.get(current_url)
                        resolved_live = True
                        network_status = "ok"

                        if resp.is_redirect or resp.status_code in {301, 302, 303, 307, 308}:
                            location = resp.headers.get("location", "").strip()
                            if not location:
                                break
                            if location.lower().startswith(("upi://", "intent://")):
                                embedded_upi_intent = location
                                hops.append(location)
                                break
                            next_url = urljoin(current_url, location)
                            if next_url in hops:
                                break
                            hops.append(next_url)
                            current_url = next_url
                            if _extract_host(current_url) in KNOWN_SHORTENERS:
                                shortener_used = True
                            continue

                        content_type = resp.headers.get("content-type", "").lower()
                        if "html" in content_type or not content_type:
                            snippet = resp.text[:MAX_HTML_BYTES]
                            found_upi, meta_next = _extract_embedded_intent_from_html(snippet, current_url)
                            if found_upi:
                                embedded_upi_intent = found_upi
                            if meta_next and meta_next not in hops:
                                hops.append(meta_next)
                                current_url = meta_next
                                continue
                        break
            except httpx.TimeoutException:
                network_status = "timeout"
            except httpx.RequestError:
                network_status = "offline_or_blocked"
            except Exception:
                network_status = "offline_or_blocked"

    final_host = _extract_host(current_url)
    lookalike_brand, domain_flags = detect_brand_impersonation(final_host, current_url)
    if orig_host != final_host and orig_host:
        orig_brand, orig_flags = detect_brand_impersonation(orig_host, raw_url)
        lookalike_brand = lookalike_brand or orig_brand
        for flag in orig_flags:
            if flag not in domain_flags:
                domain_flags.append(flag)

    result = URLTraceResult(
        original_url=raw_url,
        final_url=current_url,
        hops=hops,
        shortener_used=shortener_used,
        resolved_live=resolved_live,
        network_status=network_status,  # type: ignore[arg-type]
        embedded_upi_intent=embedded_upi_intent,
        lookalike_brand=lookalike_brand,
        domain_risk_flags=domain_flags,
    )
    url_cache.set(cache_key, result)
    return result


def score_url_trace(trace: URLTraceResult, db: DatabaseManager) -> list[RiskFactor]:
    """Convert URLTraceResult + Threat Intel DB matches into explainable RiskFactors."""
    factors: list[RiskFactor] = []

    hosts_to_check = {_extract_host(trace.original_url), _extract_host(trace.final_url)}
    for url_candidate in (trace.original_url, trace.final_url):
        threat = db.find_threat("url", url_candidate)
        if threat:
            factors.append(
                RiskFactor(
                    code="KNOWN_MALICIOUS_URL",
                    severity="high",
                    points=75,
                    title="Known Phishing/Scam URL",
                    detail=f"Matched threat feed ({threat['category']}): {threat['notes']}",
                )
            )
            break

    for host in hosts_to_check:
        if not host:
            continue
        threat = db.find_threat("domain", host)
        if threat:
            factors.append(
                RiskFactor(
                    code="KNOWN_MALICIOUS_DOMAIN",
                    severity="high",
                    points=75,
                    title=f"Blacklisted Phishing Domain ({host})",
                    detail=f"Matched threat feed ({threat['category']}): {threat['notes']}",
                )
            )
            break

    if trace.lookalike_brand:
        factors.append(
            RiskFactor(
                code="BRAND_IMPERSONATION",
                severity="high",
                points=60,
                title=f"Fake {trace.lookalike_brand} Lookalike Domain",
                detail=f"Domain '{_extract_host(trace.final_url)}' mimics {trace.lookalike_brand} without using an official domain.",
            )
        )

    if trace.network_status == "ssrf_blocked":
        factors.append(
            RiskFactor(
                code="INTERNAL_NETWORK_URL",
                severity="high",
                points=55,
                title="Unsafe / Internal Network Target",
                detail="URL points to a private, localhost, or non-HTTP target.",
            )
        )
    elif trace.shortener_used and not trace.resolved_live:
        factors.append(
            RiskFactor(
                code="UNEXPANDED_SHORTLINK",
                severity="medium",
                points=30,
                title="Unverified Shortened Link",
                detail=(
                    f"Shortener '{_extract_host(trace.original_url)}' hides the true destination "
                    "and could not be expanded live (offline or blocked)."
                ),
            )
        )
    elif trace.shortener_used and len(trace.hops) > 1:
        factors.append(
            RiskFactor(
                code="SHORTENER_OBFUSCATION",
                severity="low",
                points=15,
                title="Shortened Link Redirect Chain",
                detail=f"Expanded through {len(trace.hops) - 1} redirect hop(s) to '{_extract_host(trace.final_url)}'.",
            )
        )

    for idx, flag in enumerate(trace.domain_risk_flags):
        if "Impersonates official brand" in flag or "closely mimics" in flag:
            continue
        if "userinfo trick" in flag:
            factors.append(
                RiskFactor(
                    code="URL_USERINFO_SPOOF",
                    severity="high",
                    points=70,
                    title="Deceptive '@' Address Spoofing Trick",
                    detail="URL uses '@' before the real host to disguise the true phishing website.",
                )
            )
            continue
        severity = "medium" if ("TLD" in flag or "IP address" in flag or "Punycode" in flag) else "low"
        points = 20 if severity == "medium" else 12
        factors.append(
            RiskFactor(
                code=f"URL_HEURISTIC_{idx + 1}",
                severity=severity,
                points=points,
                title="Suspicious Link Attribute",
                detail=flag,
            )
        )

    if trace.embedded_upi_intent:
        factors.append(
            RiskFactor(
                code="WEB_TO_UPI_HIJACK",
                severity="medium",
                points=25,
                title="Web Link Triggers Hidden UPI Payment",
                detail="This web link redirects into a UPI payment intent.",
            )
        )

    official_brand = _is_official_domain(_extract_host(trace.final_url))
    if official_brand and not factors:
        factors.append(
            RiskFactor(
                code="OFFICIAL_DOMAIN_VERIFIED",
                severity="info",
                points=0,
                title=f"Official {official_brand} Domain",
                detail=f"Destination host '{_extract_host(trace.final_url)}' matches the official {official_brand} domain allowlist.",
            )
        )

    return factors
