"""Typed data contract for the grounded Campus Copilot.

This module owns the boundary between the API/database layer and the LLM.
Everything here is dependency-free (stdlib only) so the backend can import it
without adding packages.

Ground truth for the field names:
  * `ARCHITECTURE.md` section 8 (logical data model) and section 4.4 (flow)
  * `docs/product/acceptance/ACCEPTANCE.md` section 2.2 (citation shape)
  * `docs/product/acceptance/ACCEPTANCE.md` section 2.9 (assistant response)

The API response shape produced by `AskResult.to_api()` is:
    {answer_text, mode, citations[], cards[], why_you[], meta{}}

`mode` is one of "live" | "cached" | "fallback". It is never inferred from
prose; it is set by the service that actually performed (or skipped) a provider
call, which is what makes G4 honesty checkable from a log line.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

# ---------------------------------------------------------------------------
# Constants shared by prompts, guardrails and fallback
# ---------------------------------------------------------------------------

PROMPT_VERSION = "v1"
LABELS = {
    "live": "live answer",
    "cached": "cached answer",
    "fallback": "offline answer",
}
VALID_MODES = ("live", "cached", "fallback")
VALID_CITATION_TYPES = ("deadline", "event", "opportunity", "profile")

# Bounds: a demo user has <= 10 rows per surface (ARCHITECTURE section 2).
MAX_DEADLINES = 8
MAX_EVENTS = 6
MAX_OPPORTUNITIES = 6
MAX_SKILLS = 12
MAX_INTERESTS = 8
MAX_QUESTION_CHARS = 500
MAX_ANSWER_CHARS = 1200
MAX_WHY_YOU = 3


class ContextError(ValueError):
    """Raised when the context payload cannot be trusted (wrong shape/owner)."""


# ---------------------------------------------------------------------------
# Small parsing helpers
# ---------------------------------------------------------------------------

def parse_datetime(value: Any) -> Optional[datetime]:
    """Parse an ISO-8601 value into an aware UTC datetime.

    Returns None for missing/unparseable input instead of raising: a single bad
    row must not break the assistant (it is dropped from context instead).
    """
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str):
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            return None
    else:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def iso_date(value: Any) -> Optional[str]:
    """Return `YYYY-MM-DD` (UTC) for a value, or None.

    Only ISO dates are emitted anywhere: the model is instructed to write
    `YYYY-MM-DD`, and the guardrail rejects other date formats. That is what
    makes AC-C3-01's "every date token must exist in citations[].date"
    mechanically checkable.
    """
    dt = parse_datetime(value)
    if dt is None:
        # Tolerate an already-normalised date string like "2026-12-12".
        if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value.strip()):
            return value.strip()
        return None
    return dt.date().isoformat()


def _as_list(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple, set)):
        out: List[str] = []
        for item in value:
            if isinstance(item, str):
                text = item.strip()
            elif isinstance(item, dict):
                text = str(item.get("name") or item.get("canonical_name") or "").strip()
            else:
                text = str(item).strip()
            if text:
                out.append(text)
        return out
    return [str(value)]


def _first(row: Dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in row and row[key] is not None:
            return row[key]
    return None


def _digest(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Context rows
# ---------------------------------------------------------------------------

@dataclass
class Profile:
    user_id: str
    display_name: str = ""
    year: str = ""
    department: str = ""
    skills: List[str] = field(default_factory=list)
    interests: List[str] = field(default_factory=list)

    @property
    def first_name(self) -> str:
        name = self.display_name.strip()
        if not name:
            return "there"
        return name.split()[0]

    def to_model_dict(self) -> Dict[str, Any]:
        """Only what the model needs. Email/phone/password are never included."""
        return {
            "first_name": self.first_name,
            "year": self.year,
            "department": self.department,
            "skills": self.skills[:MAX_SKILLS],
            "interests": self.interests[:MAX_INTERESTS],
        }


@dataclass
class Deadline:
    id: str
    title: str
    type: str
    due_at: Optional[datetime] = None
    status: str = "open"
    source_type: Optional[str] = None
    urgency_value: Optional[float] = None

    @property
    def date(self) -> Optional[str]:
        return iso_date(self.due_at)

    def to_model_dict(self) -> Dict[str, Any]:
        return {
            "kind": "deadline",
            "id": self.id,
            "title": self.title,
            "type": self.type,
            "due_date": self.date,
            "status": self.status,
        }


@dataclass
class CatalogueItem:
    """An event or an opportunity: both are ranked catalogue rows.

    `score` and `reasons` are produced by the backend scoring spine
    (`app/scoring/`) and passed through untouched. The AI module never ranks;
    it only phrases (D-002: one scoring module, no LLM-generated rankings).
    """

    kind: str  # "event" | "opportunity"
    id: str
    title: str
    type: str = ""
    date: Optional[str] = None  # starts_at / deadline_at, YYYY-MM-DD
    registration_deadline: Optional[str] = None
    required_skills: List[str] = field(default_factory=list)
    score: Optional[float] = None
    reasons: List[str] = field(default_factory=list)
    is_registered: bool = False

    def to_model_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind,
            "id": self.id,
            "title": self.title,
            "type": self.type,
            "date": self.date,
            "registration_deadline": self.registration_deadline,
            "required_skills": self.required_skills[:MAX_SKILLS],
            "match_score": self.score,
            "match_reasons": self.reasons[:3],
            "you_are_registered": self.is_registered,
        }


@dataclass
class ContextBundle:
    """Bounded, user-scoped view of the DB handed to the model.

    Invariant: every row carries an `id` that the API can resolve back to a row
    owned by `profile.user_id`. The citation guardrail relies on that.
    """

    profile: Profile
    deadlines: List[Deadline] = field(default_factory=list)
    events: List[CatalogueItem] = field(default_factory=list)
    opportunities: List[CatalogueItem] = field(default_factory=list)
    now: Optional[datetime] = None
    rows_dropped: int = 0

    # -- construction ------------------------------------------------------
    @classmethod
    def from_dict(cls, rows: Dict[str, Any], *, now: Optional[datetime] = None) -> "ContextBundle":
        if not isinstance(rows, dict):
            raise ContextError("context must be an object")
        raw_profile = rows.get("profile")
        if not isinstance(raw_profile, dict):
            raise ContextError("context.profile is required")

        user_id = str(_first(raw_profile, "user_id", "id") or "").strip()
        if not user_id:
            raise ContextError("context.profile.user_id is required")

        profile = Profile(
            user_id=user_id,
            display_name=str(_first(raw_profile, "name", "display_name", "full_name") or ""),
            year=str(_first(raw_profile, "year", "academic_year") or ""),
            department=str(_first(raw_profile, "department", "dept", "branch") or ""),
            skills=_as_list(_first(raw_profile, "skills", "user_skills"))[:MAX_SKILLS],
            interests=_as_list(raw_profile.get("interests"))[:MAX_INTERESTS],
        )

        dropped = 0
        deadlines: List[Deadline] = []
        for row in rows.get("deadlines") or []:
            if not isinstance(row, dict):
                dropped += 1
                continue
            item = Deadline(
                id=str(row.get("id") or "").strip(),
                title=str(row.get("title") or "").strip(),
                type=str(row.get("type") or "assignment").strip().lower(),
                due_at=parse_datetime(_first(row, "due_at", "due_date", "dueAt")),
                status=str(row.get("status") or "open").strip().lower(),
                source_type=row.get("source_type"),
                urgency_value=_to_float(_first(row, "urgency_value", "urgency")),
            )
            if not item.id or not item.title or item.due_at is None:
                dropped += 1
                continue
            if item.status in ("done", "completed", "cancelled"):
                dropped += 1
                continue
            deadlines.append(item)

        deadlines.sort(key=lambda d: (d.due_at or datetime.max.replace(tzinfo=timezone.utc), d.id))
        deadlines = deadlines[:MAX_DEADLINES]

        events = _catalogue(rows.get("events"), "event", MAX_EVENTS)
        opportunities = _catalogue(rows.get("opportunities"), "opportunity", MAX_OPPORTUNITIES)

        bundle = cls(
            profile=profile,
            deadlines=deadlines,
            events=events,
            opportunities=opportunities,
            now=parse_datetime(now) or parse_datetime(rows.get("now_utc")) or datetime.now(timezone.utc),
            rows_dropped=dropped,
        )
        return bundle

    # -- views -------------------------------------------------------------
    def is_empty(self) -> bool:
        return not (self.deadlines or self.events or self.opportunities)

    def citation_index(self) -> Dict[str, Dict[str, Optional[str]]]:
        """Map "type:id" -> {type, id, name, date} for every context row."""
        index: Dict[str, Dict[str, Optional[str]]] = {
            f"profile:{self.profile.user_id}": {
                "type": "profile",
                "id": self.profile.user_id,
                "name": self.profile.display_name or self.profile.first_name,
                "date": None,
            }
        }
        for d in self.deadlines:
            index[f"deadline:{d.id}"] = {"type": "deadline", "id": d.id, "name": d.title, "date": d.date}
        for item in self.events + self.opportunities:
            index[f"{item.kind}:{item.id}"] = {
                "type": item.kind,
                "id": item.id,
                "name": item.title,
                "date": item.date,
            }
        return index

    def to_model_dict(self) -> Dict[str, Any]:
        return {
            "student": self.profile.to_model_dict(),
            "today": (self.now or datetime.now(timezone.utc)).date().isoformat(),
            "deadlines": [d.to_model_dict() for d in self.deadlines],
            "events": [e.to_model_dict() for e in self.events],
            "opportunities": [o.to_model_dict() for o in self.opportunities],
        }

    def to_prompt_json(self) -> str:
        return json.dumps(self.to_model_dict(), sort_keys=True, separators=(",", ":"))

    def digest(self) -> str:
        return _digest(self.to_model_dict())

    def token_estimate(self) -> int:
        # Cheap, provider-independent upper bound used for cost logging.
        chars = len(self.to_prompt_json())
        return int(chars / 4) + 1


def _to_float(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    if isinstance(value, dict):
        value = value.get("value")
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _catalogue(raw_rows: Any, kind: str, limit: int) -> List[CatalogueItem]:
    items: List[CatalogueItem] = []
    for row in raw_rows or []:
        if not isinstance(row, dict):
            continue
        title = str(row.get("title") or "").strip()
        item_id = str(row.get("id") or "").strip()
        if not title or not item_id:
            continue
        date_source = _first(row, "date", "starts_at", "start_at", "deadline_at", "deadline")
        # Deadline is carried in `date`; keep the registration deadline separate.
        reg_deadline = _first(row, "registration_deadline", "registration_deadline_at")
        items.append(
            CatalogueItem(
                kind=kind,
                id=item_id,
                title=title,
                type=str(_first(row, "type", "kind") or "").strip().lower(),
                date=iso_date(date_source),
                registration_deadline=iso_date(reg_deadline),
                required_skills=_as_list(_first(row, "required_skills", "skills"))[:MAX_SKILLS],
                score=_to_float(_first(row, "score", "match_score")),
                reasons=_as_list(_first(row, "reasons", "match_reasons"))[:3],
                is_registered=bool(_first(row, "is_registered", "registered") or False),
            )
        )
    items.sort(key=lambda i: (-(i.score if i.score is not None else -1.0), i.date or "9999-12-31", i.id))
    return items[:limit]


# ---------------------------------------------------------------------------
# Output models
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Citation:
    type: str
    id: str
    name: str
    date: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {"type": self.type, "id": self.id, "name": self.name, "date": self.date}


@dataclass(frozen=True)
class Card:
    """Structured element (AC-C3-02): a linked row the UI can open."""

    type: str
    id: str
    title: str
    subtitle: str = ""
    score: Optional[float] = None
    reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type,
            "id": self.id,
            "title": self.title,
            "subtitle": self.subtitle,
            "score": self.score,
            "reasons": list(self.reasons),
        }


@dataclass
class AskResult:
    answer_text: str
    mode: str
    citations: List[Citation] = field(default_factory=list)
    cards: List[Card] = field(default_factory=list)
    why_you: List[str] = field(default_factory=list)
    fallback_reason: Optional[str] = None
    refusal: bool = False
    model: Optional[str] = None
    prompt_version: str = PROMPT_VERSION
    latency_ms: int = 0
    tokens: Dict[str, int] = field(default_factory=lambda: {"input": 0, "output": 0, "total": 0})
    cached: bool = False
    provider_request_id: Optional[str] = None

    def __post_init__(self) -> None:
        if self.mode not in VALID_MODES:
            raise ValueError(f"invalid mode: {self.mode!r}")
        self.answer_text = (self.answer_text or "").strip()[:MAX_ANSWER_CHARS]
        self.why_you = [w for w in self.why_you if w][:MAX_WHY_YOU]
        if self.mode == "fallback" and not self.fallback_reason:
            self.fallback_reason = "unspecified"

    @property
    def label(self) -> str:
        return LABELS[self.mode]

    def to_api(self) -> Dict[str, Any]:
        return {
            "answer_text": self.answer_text,
            "mode": self.mode,
            "citations": [c.to_dict() for c in self.citations],
            "cards": [c.to_dict() for c in self.cards],
            "why_you": list(self.why_you),
            "meta": {
                "label": self.label,
                "fallback_reason": self.fallback_reason,
                "refusal": self.refusal,
                "model": self.model,
                "prompt_version": self.prompt_version,
                "latency_ms": self.latency_ms,
                "tokens": dict(self.tokens),
                "cached": self.cached,
                "provider_request_id": self.provider_request_id,
            },
        }

    def with_timing(self, latency_ms: int) -> "AskResult":
        self.latency_ms = int(latency_ms)
        return self


def cards_from_citations(citations: Iterable[Citation], context: ContextBundle) -> List[Card]:
    """Build linked cards from validated citations only.

    Cards are derived server-side from the citation set, so a card can never
    point at a row the answer did not cite (and never at another user's row).
    """
    deadlines = {d.id: d for d in context.deadlines}
    catalogue = {i.id: i for i in context.events + context.opportunities}
    cards: List[Card] = []
    seen = set()
    for citation in citations:
        key = (citation.type, citation.id)
        if key in seen:
            continue
        seen.add(key)
        if citation.type == "deadline":
            row = deadlines.get(citation.id)
            if row is None:
                continue
            cards.append(
                Card(
                    type="deadline",
                    id=row.id,
                    title=row.title,
                    subtitle=f"{row.type} due {row.date}",
                    score=row.urgency_value,
                )
            )
        elif citation.type in ("event", "opportunity"):
            row = catalogue.get(citation.id)
            if row is None:
                continue
            cards.append(
                Card(
                    type=row.kind,
                    id=row.id,
                    title=row.title,
                    subtitle=f"{row.kind} on {row.date}" if row.date else row.kind,
                    score=row.score,
                    reasons=row.reasons,
                )
            )
    return cards[:3]
