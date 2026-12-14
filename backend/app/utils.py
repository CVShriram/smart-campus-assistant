from __future__ import annotations
import re, uuid
from datetime import datetime, timezone
from typing import Any

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")

def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)

def iso_z(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt = dt.astimezone(timezone.utc).replace(microsecond=0)
    return dt.isoformat().replace("+00:00", "Z")

def parse_uuid(value: str) -> uuid.UUID | None:
    if not isinstance(value, str):
        return None
    v = value.strip().lower()
    if not UUID_RE.match(v):
        return None
    try:
        return uuid.UUID(v)
    except Exception:
        return None

def norm_email(email: str) -> str:
    return (email or "").strip().lower()

def valid_email(email: str) -> bool:
    e = norm_email(email)
    return 3 <= len(e) <= 254 and bool(EMAIL_RE.match(e))

def clean_text(v: Any) -> str | None:
    if v is None:
        return None
    if not isinstance(v, str):
        v = str(v)
    v = v.strip()
    return v

def norm_interest(s: str) -> str:
    s = (s or "").strip().lower()
    s = re.sub(r"[\s_]+", "-", s)
    s = re.sub(r"[^a-z0-9\-]", "", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s

def clamp_int(v: Any, default: int, lo: int, hi: int) -> int:
    try:
        n = int(v)
    except Exception:
        return default
    return max(lo, min(hi, n))

def round2(v: float) -> float:
    return float(f"{v:.2f}")
