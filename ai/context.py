"""DB rows -> bounded context bundle.

The backend owns the SQL. This module owns the *shape* the AI path accepts, so
there is exactly one place to look when a field is renamed.

Backend usage (FastAPI, after auth):

    rows = {
        "profile": {"user_id": user.id, "name": user.name, "year": profile.year,
                    "department": profile.department,
                    "skills": [s.canonical_name for s in user_skills],
                    "interests": profile.interests},
        "deadlines": [...],          # <= 10 rows, ordered by due_at
        "events": [...],             # scoring.score_events() output
        "opportunities": [...],      # scoring.score_opportunities() output
    }
    context = build_context(rows)

Rules enforced here:
  * identity/PII minimisation: email, phone, password hash and tokens are
    dropped even if the caller passes them;
  * bounds: at most 8 deadlines / 6 events / 6 opportunities / 12 skills;
  * only rows with an id, a title and a usable date reach the model;
  * the service re-checks `context.profile.user_id` against the authenticated
    user id (cross-user isolation, AC-C3-07).

Read `ai/README.md` for the full field table.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from .models import ContextBundle, ContextError, parse_datetime

CONTEXT_SCHEMA_VERSION = "1"
EVALS_DIR = Path(__file__).resolve().parent / "evals"


def build_context(rows: Dict[str, Any], *, now: Optional[datetime] = None) -> ContextBundle:
    """Validate + bound raw rows from Postgres.

    Raises `ContextError` if the profile is missing or has no user id; the
    service converts that into a labelled fallback, never a 500.
    """
    if not isinstance(rows, dict):
        raise ContextError("rows must be a dict")
    sanitized = _strip_pii(rows)
    return ContextBundle.from_dict(sanitized, now=now)


def _strip_pii(rows: Dict[str, Any]) -> Dict[str, Any]:
    """Remove fields the model never needs (defence in depth, G6).

    The seed data is synthetic, but this keeps the contract safe if real rows
    are ever wired in by mistake.
    """
    forbidden = {
        "email", "password", "password_hash", "hashed_password", "phone",
        "phone_number", "address", "token", "access_token", "jwt",
        "student_id", "roll_number", "date_of_birth", "dob",
    }
    out: Dict[str, Any] = {}
    for key, value in rows.items():
        if key == "profile" and isinstance(value, dict):
            out[key] = {k: v for k, v in value.items() if k.lower() not in forbidden}
        elif isinstance(value, list):
            out[key] = [
                {k: v for k, v in item.items() if k.lower() not in forbidden}
                if isinstance(item, dict) else item
                for item in value
            ]
        else:
            out[key] = value
    return out


def context_stats(bundle: ContextBundle) -> Dict[str, Any]:
    """Small, PII-free summary for structured logs."""
    return {
        "context_version": CONTEXT_SCHEMA_VERSION,
        "context_digest": bundle.digest(),
        "deadlines": len(bundle.deadlines),
        "events": len(bundle.events),
        "opportunities": len(bundle.opportunities),
        "skills": len(bundle.profile.skills),
        "rows_dropped": bundle.rows_dropped,
        "context_tokens_est": bundle.token_estimate(),
    }


def load_context_file(name: str = "aarav_context.json") -> Dict[str, Any]:
    path = EVALS_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"fixture not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def demo_rows(kind: str = "aarav") -> Dict[str, Any]:
    """Fixture rows for the deterministic demo (`python -m ai.demo`)."""
    if kind == "empty":
        return {
            "profile": {
                "user_id": "user-fresh-qa",
                "name": "Fresh QA",
                "year": "1",
                "department": "CSE",
                "skills": [],
                "interests": [],
            },
            "deadlines": [],
            "events": [],
            "opportunities": [],
        }
    return load_context_file(f"{kind}_context.json")


def parsed_now(rows: Dict[str, Any]) -> Optional[datetime]:
    return parse_datetime(rows.get("now_utc"))
