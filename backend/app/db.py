"""Thread-safe SQLite store and TTL cache for UpiSentry."""

from __future__ import annotations

import hashlib
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .config import CACHE_TTL_SECONDS, DB_PATH


class TTLCache:
    """Thread-safe in-memory TTL cache to avoid repeated network/DB work."""

    def __init__(self, ttl_seconds: int = CACHE_TTL_SECONDS, max_items: int = 512) -> None:
        self._ttl = ttl_seconds
        self._max_items = max_items
        self._store: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> Any | None:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if now >= expires_at:
                del self._store[key]
                return None
            return value

    def set(self, key: str, value: Any) -> None:
        now = time.monotonic()
        with self._lock:
            if len(self._store) >= self._max_items:
                expired = [k for k, (exp, _) in self._store.items() if exp <= now]
                for k in expired:
                    del self._store[k]
                if len(self._store) >= self._max_items:
                    oldest_key = min(self._store, key=lambda k: self._store[k][0])
                    del self._store[oldest_key]
            self._store[key] = (now + self._ttl, value)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


url_cache = TTLCache()


class DatabaseManager:
    """Manages SQLite schema creation and safe CRUD queries."""

    def __init__(self, db_path: Path | str = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self._write_lock = threading.Lock()
        self._initialized = False

    def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect_raw() as conn:
            try:
                conn.execute("PRAGMA journal_mode=WAL;")
            except sqlite3.OperationalError:
                pass
            conn.execute("PRAGMA foreign_keys=ON;")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS merchants (
                    merchant_tag TEXT PRIMARY KEY,
                    business_name TEXT NOT NULL,
                    verified_vpa TEXT NOT NULL,
                    mcc TEXT NOT NULL DEFAULT '5499',
                    city TEXT NOT NULL DEFAULT '',
                    is_verified INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL DEFAULT (datetime('now'))
                );

                CREATE INDEX IF NOT EXISTS idx_merchants_vpa
                ON merchants(LOWER(verified_vpa));

                CREATE TABLE IF NOT EXISTS threat_intel (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    indicator_type TEXT NOT NULL CHECK (indicator_type IN ('vpa', 'domain', 'url')),
                    indicator_value TEXT NOT NULL UNIQUE,
                    category TEXT NOT NULL,
                    severity TEXT NOT NULL CHECK (severity IN ('high', 'medium')),
                    source TEXT NOT NULL DEFAULT 'user_reported',
                    notes TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT (datetime('now'))
                );

                CREATE INDEX IF NOT EXISTS idx_threat_lookup
                ON threat_intel(indicator_type, LOWER(indicator_value));

                CREATE TABLE IF NOT EXISTS scan_logs (
                    request_id TEXT PRIMARY KEY,
                    payload_hash TEXT NOT NULL,
                    payload_preview TEXT NOT NULL,
                    payload_type TEXT NOT NULL,
                    verdict TEXT NOT NULL,
                    risk_score INTEGER NOT NULL,
                    latency_ms REAL NOT NULL,
                    summary TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT (datetime('now'))
                );

                CREATE INDEX IF NOT EXISTS idx_scan_logs_created
                ON scan_logs(created_at DESC);
                """
            )
        self._initialized = True

    @contextmanager
    def _connect_raw(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=5.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        if not self._initialized or not self.db_path.exists():
            self.initialize()
        with self._connect_raw() as conn:
            yield conn

    def get_merchant_by_tag(self, merchant_tag: str) -> dict[str, Any] | None:
        clean_tag = merchant_tag.strip().lower()
        with self.connection() as conn:
            row = conn.execute(
                """
                SELECT merchant_tag, business_name, verified_vpa, mcc, city, is_verified, created_at
                FROM merchants
                WHERE LOWER(merchant_tag) = ?
                """,
                (clean_tag,),
            ).fetchone()
            return dict(row) if row else None

    def get_merchant_by_vpa(self, vpa: str) -> dict[str, Any] | None:
        clean_vpa = vpa.strip().lower()
        with self.connection() as conn:
            row = conn.execute(
                """
                SELECT merchant_tag, business_name, verified_vpa, mcc, city, is_verified, created_at
                FROM merchants
                WHERE LOWER(verified_vpa) = ?
                """,
                (clean_vpa,),
            ).fetchone()
            return dict(row) if row else None

    def list_merchants(self) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT merchant_tag, business_name, verified_vpa, mcc, city, is_verified, created_at
                FROM merchants
                ORDER BY business_name ASC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def upsert_merchant(
        self,
        merchant_tag: str,
        business_name: str,
        verified_vpa: str,
        mcc: str,
        city: str,
    ) -> dict[str, Any]:
        clean_tag = merchant_tag.strip().lower()
        clean_vpa = verified_vpa.strip().lower()
        with self._write_lock:
            with self.connection() as conn:
                conn.execute(
                    """
                    INSERT INTO merchants (merchant_tag, business_name, verified_vpa, mcc, city, is_verified)
                    VALUES (?, ?, ?, ?, ?, 1)
                    ON CONFLICT(merchant_tag) DO UPDATE SET
                        business_name = excluded.business_name,
                        verified_vpa = excluded.verified_vpa,
                        mcc = excluded.mcc,
                        city = excluded.city
                    """,
                    (clean_tag, business_name.strip(), clean_vpa, mcc.strip(), city.strip()),
                )
        record = self.get_merchant_by_tag(clean_tag)
        assert record is not None
        return record

    def find_threat(self, indicator_type: str, value: str) -> dict[str, Any] | None:
        clean_val = value.strip().lower()
        if not clean_val:
            return None
        with self.connection() as conn:
            row = conn.execute(
                """
                SELECT id, indicator_type, indicator_value, category, severity, source, notes, created_at
                FROM threat_intel
                WHERE indicator_type = ? AND LOWER(indicator_value) = ?
                """,
                (indicator_type, clean_val),
            ).fetchone()
            return dict(row) if row else None

    def list_threats(self, limit: int = 100) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT id, indicator_type, indicator_value, category, severity, source, notes, created_at
                FROM threat_intel
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def add_threat_report(
        self,
        indicator_type: str,
        indicator_value: str,
        category: str,
        notes: str,
    ) -> dict[str, Any]:
        clean_val = indicator_value.strip().lower()
        with self._write_lock:
            with self.connection() as conn:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO threat_intel (indicator_type, indicator_value, category, severity, source, notes)
                    VALUES (?, ?, ?, 'high', 'community_report', ?)
                    """,
                    (indicator_type, clean_val, category.strip(), notes.strip()),
                )
        threat = self.find_threat(indicator_type, clean_val)
        assert threat is not None
        return threat

    def log_scan(
        self,
        request_id: str,
        raw_payload: str,
        payload_type: str,
        verdict: str,
        risk_score: int,
        latency_ms: float,
        summary: str,
    ) -> None:
        payload_hash = hashlib.sha256(raw_payload.encode("utf-8", errors="ignore")).hexdigest()[:16]
        preview = raw_payload.strip().replace("\n", " ")[:96]
        with self._write_lock:
            with self.connection() as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO scan_logs
                    (request_id, payload_hash, payload_preview, payload_type, verdict, risk_score, latency_ms, summary)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        request_id,
                        payload_hash,
                        preview,
                        payload_type,
                        verdict,
                        int(risk_score),
                        round(float(latency_ms), 2),
                        summary[:240],
                    ),
                )

    def get_recent_scans(self, limit: int = 20) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT request_id, payload_type, payload_preview, verdict, risk_score, latency_ms, summary, created_at
                FROM scan_logs
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_stats(self) -> dict[str, int]:
        with self.connection() as conn:
            merchants_count = conn.execute("SELECT COUNT(*) FROM merchants").fetchone()[0]
            threats_count = conn.execute("SELECT COUNT(*) FROM threat_intel").fetchone()[0]
            scans_count = conn.execute("SELECT COUNT(*) FROM scan_logs").fetchone()[0]
            return {
                "merchants_count": int(merchants_count),
                "threats_count": int(threats_count),
                "recent_scans_count": int(scans_count),
            }


db = DatabaseManager()
