"""Configuration and security constants for UpiSentry backend."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_DB_PATH = (
    Path("/tmp/upisentry.db") if os.getenv("VERCEL") else DATA_DIR / "upisentry.db"
)

DB_PATH = Path(os.getenv("UPISENTRY_DB_PATH", str(DEFAULT_DB_PATH)))
REDIRECT_TIMEOUT_SECONDS = float(os.getenv("UPISENTRY_REDIRECT_TIMEOUT", "1.5"))
MAX_REDIRECT_HOPS = int(os.getenv("UPISENTRY_MAX_HOPS", "5"))
MAX_HTML_BYTES = 65_536
CACHE_TTL_SECONDS = 300

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "UPISENTRY_CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001",
    ).split(",")
    if origin.strip()
]

# Common URL shorteners abused in phishing/quishing SMS & QR campaigns
KNOWN_SHORTENERS: frozenset[str] = frozenset(
    {
        "bit.ly",
        "tinyurl.com",
        "t.co",
        "goo.gl",
        "ow.ly",
        "is.gd",
        "buff.ly",
        "cutt.ly",
        "rb.gy",
        "shorturl.at",
        "tiny.cc",
        "rebrand.ly",
        "t.ly",
        "s.id",
        "clck.ru",
        "wa.me",
        "qrfy.io",
        "qr.ae",
        "lnkd.in",
    }
)

# High-abuse TLDs frequently seen in Indian banking/utility phishing
SUSPICIOUS_TLDS: frozenset[str] = frozenset(
    {
        "xyz",
        "top",
        "click",
        "tk",
        "ml",
        "ga",
        "cf",
        "gq",
        "icu",
        "vip",
        "shop",
        "buzz",
        "work",
        "loan",
        "support",
        "live",
        "online",
        "site",
        "club",
        "info",
    }
)

# Official domains for major Indian banks, UPI apps, utilities, and govt portals
OFFICIAL_BRAND_DOMAINS: dict[str, tuple[str, ...]] = {
    "SBI": ("sbi.co.in", "onlinesbi.sbi", "onlinesbi.com", "sbicard.com"),
    "HDFC Bank": ("hdfcbank.com", "hdfc.com"),
    "ICICI Bank": ("icicibank.com", "icici.com"),
    "Axis Bank": ("axisbank.com",),
    "Kotak Bank": ("kotak.com", "kotakbank.com"),
    "PNB": ("pnbindia.in", "netpnb.com"),
    "NPCI / BHIM": ("npci.org.in", "bhimupi.org.in"),
    "PhonePe": ("phonepe.com",),
    "Paytm": ("paytm.com", "paytmbank.com"),
    "Google Pay": ("pay.google.com", "google.com"),
    "Razorpay": ("razorpay.com",),
    "India Post": ("indiapost.gov.in",),
    "UIDAI": ("uidai.gov.in",),
    "BESCOM": ("bescom.karnataka.gov.in", "bescom.co.in"),
    "MSEDCL": ("mahadiscom.in",),
    "EPFO": ("epfindia.gov.in",),
}

BRAND_KEYWORDS: dict[str, tuple[str, ...]] = {
    "SBI": ("sbi", "onlinesbi", "yosbi", "yono"),
    "HDFC Bank": ("hdfc", "hdfcbank"),
    "ICICI Bank": ("icici", "icicibank", "imobile"),
    "Axis Bank": ("axis", "axisbank"),
    "Kotak Bank": ("kotak", "kotak811"),
    "PNB": ("pnb", "pnbindia"),
    "NPCI / BHIM": ("npci", "bhim", "upi"),
    "PhonePe": ("phonepe", "phonpe"),
    "Paytm": ("paytm", "paytmbank"),
    "Google Pay": ("gpay", "googlepay"),
    "Razorpay": ("razorpay",),
    "India Post": ("indiapost", "postoffice"),
    "UIDAI": ("uidai", "aadhaar", "aadhar"),
    "BESCOM": ("bescom",),
    "MSEDCL": ("mahadiscom", "msedcl"),
    "EPFO": ("epfo", "epfindia"),
}

# Consumer P2P / common UPI PSP handles
CONSUMER_UPI_HANDLES: frozenset[str] = frozenset(
    {
        "ybl",
        "ibl",
        "axl",
        "okaxis",
        "okicici",
        "okhdfcbank",
        "oksbi",
        "paytm",
        "ptsbi",
        "ptyes",
        "pthdfc",
        "ptaxis",
        "apl",
        "yapl",
        "rapl",
        "upi",
        "fbl",
        "barodampay",
        "aubank",
        "kotak",
        "indus",
        "federal",
        "sbi",
        "icici",
        "hdfcbank",
        "axisbank",
    }
)

# Comprehensive allowlist of real Indian NPCI UPI bank & PSP handles
KNOWN_UPI_PSP_HANDLES: frozenset[str] = CONSUMER_UPI_HANDLES | frozenset(
    {
        "waaxis",
        "wahdfcbank",
        "waicici",
        "wasbi",
        "axisb",
        "naviaxis",
        "superyes",
        "slice",
        "sliceaxis",
        "fam",
        "jupiteraxis",
        "ikwik",
        "mbk",
        "airtel",
        "airtelpaymentsbank",
        "jio",
        "freecharge",
        "fi",
        "oneyes",
        "niyoicici",
        "popclub",
        "idfcbank",
        "idfcfirst",
        "rbl",
        "pnb",
        "cnrb",
        "canara",
        "unionbank",
        "uboi",
        "boi",
        "indianbank",
        "iob",
        "centralbank",
        "cbin",
        "ucobank",
        "idbi",
        "mahb",
        "psb",
        "ippb",
        "postbank",
        "kvb",
        "sib",
        "tmb",
        "csb",
        "cub",
        "karb",
        "kbl",
        "jkb",
        "bandhan",
        "equitas",
        "ujjivan",
        "esaf",
        "finobank",
        "nsdl",
        "hsbc",
        "citi",
        "scb",
        "dbs",
        "pingpay",
        "tapicici",
        "kmbl",
        "timecosmos",
        "bob",
        "payzapp",
        "pz",
        "eazypay",
        "razorpay",
        "rzp",
        "cashfree",
        "payu",
        "bharatpe",
    }
)

FAKE_OR_PLACEHOLDER_HANDLES: frozenset[str] = frozenset(
    {
        "bank",
        "upi123",
        "test",
        "fake",
        "demo",
        "example",
        "sample",
        "scam",
        "dummy",
        "placeholder",
        "xyz",
    }
)

PLACEHOLDER_UPI_TERMS: tuple[str, ...] = (
    "yourname",
    "your name",
    "your shop",
    "shop name",
    "merchant name",
    "business name",
    "enter name",
    "sample",
    "placeholder",
    "dummy",
    "testuser",
    "testshop",
    "demo",
    "fake",
    "example",
)

# Keywords in UPI `pn` / `tn` / `pa` that signal social-engineering deception
UPI_DECEPTIVE_KEYWORDS: tuple[str, ...] = (
    "refund",
    "cashback",
    "reward",
    "prize",
    "lottery",
    "winner",
    "claim",
    "bonus",
    "credit",
    "receive",
    "kyc",
    "verify",
    "verification",
    "olx",
    "army",
    "helpdesk",
    "customercare",
    "customer care",
    "support",
    "unblock",
    "reactivate",
    "disconnect",
    "electricity",
    "penalty",
    "challan",
    "clearance",
)

PHISHING_URL_KEYWORDS: tuple[str, ...] = (
    "kyc",
    "verify",
    "update",
    "pan",
    "aadhaar",
    "aadhar",
    "blocked",
    "suspend",
    "unblock",
    "refund",
    "cashback",
    "reward",
    "claim",
    "prize",
    "electricity",
    "bill",
    "disconnect",
    "challan",
    "login",
    "secure",
    "netbanking",
    "yono",
)
