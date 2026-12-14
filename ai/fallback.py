"""Deterministic fallback ("offline answer") composer.

This is the demo-safety net and the deterministic demo mode. It performs **no
network call** and no randomness, and its text is built only from context rows,
so it cannot invent a date or a title.

Ordering rules are date/score based on values that the backend already computed
(`urgency.value`, `score`). The AI module never re-implements ranking weights:
the one-spine rule (D-002) keeps scoring in `app/scoring/`.
"""

from __future__ import annotations

import re
from typing import List, Optional, Sequence

from .guardrails import SAFE_CONTEXT_MISMATCH, SAFE_INJECTION_REFUSAL, SAFE_REFUSAL, SAFE_UNSUPPORTED_REFUSAL, unsupported_topic_refusal
from .models import (
    AskResult,
    CatalogueItem,
    Citation,
    ContextBundle,
    Deadline,
    cards_from_citations,
)

FOCUS_PATTERNS = (
    ("events", re.compile(r"\b(events?|fest|workshop|hackathon|club|seminar|talk|register)\b", re.I)),
    ("opportunities", re.compile(r"\b(opportunit(y|ies)|internship|intern|scholarship|competition|job|apply|track)\b", re.I)),
    ("deadlines", re.compile(r"\b(deadline|due|exam|assignment|submit|submission|urgent|overdue|focus|week)\b", re.I)),
)

MAX_FALLBACK_WORDS = 95


def detect_focus(question: str) -> str:
    for name, pattern in FOCUS_PATTERNS:
        if pattern.search(question or ""):
            return name
    return "all"


def _deadline_sentence(row: Deadline) -> str:
    parts = [f"Start with {row.title} due {row.date} ({row.type})"]
    if row.urgency_value is not None:
        parts.append(f"urgency {row.urgency_value:.1f}")
    return ", ".join(parts) + "."


def _catalogue_sentence(row: CatalogueItem, label: str, closing_word: str = "closing") -> str:
    if row.date:
        text = f"{label} is {row.title}, {closing_word} {row.date}"
    else:
        text = f"{label} is {row.title}"
    if row.score is not None:
        text += f", match {row.score:.0f}"
    reason = (row.reasons or [None])[0]
    if reason:
        text += f"; {reason}"
    return text.rstrip(".") + "."


def _top_deadline(rows: Sequence[Deadline]) -> Optional[Deadline]:
    if not rows:
        return None
    with_urgency = [r for r in rows if r.urgency_value is not None]
    if with_urgency:
        return sorted(with_urgency, key=lambda r: (-(r.urgency_value or 0.0), r.due_at, r.id))[0]
    return sorted(rows, key=lambda r: (r.due_at, r.id))[0]


def _limit_words(text: str, limit: int = MAX_FALLBACK_WORDS) -> str:
    words = text.split()
    if len(words) <= limit:
        return text
    return " ".join(words[:limit]).rstrip(",;") + "."


def compose(context: ContextBundle, question: str, reason: str) -> AskResult:
    """Build a labelled, deterministic answer from the context rows."""
    unsupported = unsupported_topic_refusal(question)
    if unsupported:
        return _refusal(unsupported, reason, context)

    if context.is_empty():
        name = context.profile.first_name
        text = (
            f"I don't have any deadlines, events or opportunities saved for you yet, {name}. "
            "Add a skill to your profile so ranked items can appear here."
        )
        return _refusal(text, reason, context)

    deadline = _top_deadline(context.deadlines)
    opportunity = context.opportunities[0] if context.opportunities else None
    event = context.events[0] if context.events else None
    focus = detect_focus(question)

    sentences: List[str] = ["Offline summary of your saved campus data."]
    ordered: List[str] = []
    if focus == "opportunities":
        ordered = ["opportunity", "deadline", "event"]
    elif focus == "events":
        ordered = ["event", "deadline", "opportunity"]
    else:
        ordered = ["deadline", "opportunity", "event"]

    for slot in ordered:
        if slot == "deadline" and deadline is not None:
            sentences.append(_deadline_sentence(deadline))
        elif slot == "opportunity" and opportunity is not None:
            sentences.append(_catalogue_sentence(opportunity, "Best opportunity match", "closing"))
        elif slot == "event" and event is not None:
            sentences.append(_catalogue_sentence(event, "Next event", "starts"))

    if context.profile.skills:
        sentences.append(f"Your profile lists {', '.join(context.profile.skills[:4])}.")

    answer = _limit_words(" ".join(sentences))
    citations = _citations(deadline, opportunity, event)
    return AskResult(
        answer_text=answer,
        mode="fallback",
        citations=citations,
        cards=cards_from_citations(citations, context),
        why_you=_why_you(deadline, opportunity, event),
        fallback_reason=reason,
        refusal=False,
        model=None,
        tokens={"input": 0, "output": 0, "total": 0},
    )


def _citations(
    deadline: Optional[Deadline],
    opportunity: Optional[CatalogueItem],
    event: Optional[CatalogueItem],
) -> List[Citation]:
    citations: List[Citation] = []
    if deadline is not None:
        citations.append(Citation("deadline", deadline.id, deadline.title, deadline.date))
    if opportunity is not None:
        citations.append(Citation("opportunity", opportunity.id, opportunity.title, opportunity.date))
    if event is not None and len(citations) < 3:
        citations.append(Citation("event", event.id, event.title, event.date))
    return citations


def _why_you(
    deadline: Optional[Deadline],
    opportunity: Optional[CatalogueItem],
    event: Optional[CatalogueItem],
) -> List[str]:
    why: List[str] = []
    if deadline is not None and deadline.date:
        why.append(f"{deadline.type.title()} due {deadline.date}")
    for row in (opportunity, event):
        if row is not None and row.reasons:
            why.append(row.reasons[0])
    return why[:3]


def _refusal(text: str, reason: str, context: ContextBundle) -> AskResult:
    return AskResult(
        answer_text=text,
        mode="fallback",
        citations=[],
        cards=[],
        why_you=[],
        fallback_reason=reason,
        refusal=True,
        model=None,
        tokens={"input": 0, "output": 0, "total": 0},
    )


def refuse(reason: str, *, kind: str = "generic", context: Optional[ContextBundle] = None) -> AskResult:
    """Deterministic refusal for input-level guardrail trips (no provider call)."""
    text = {
        "injection": SAFE_INJECTION_REFUSAL,
        "unsupported": SAFE_UNSUPPORTED_REFUSAL,
        "context_mismatch": SAFE_CONTEXT_MISMATCH,
        "empty": SAFE_REFUSAL,
    }.get(kind, SAFE_REFUSAL)
    return AskResult(
        answer_text=text,
        mode="fallback",
        citations=[],
        cards=[],
        why_you=[],
        fallback_reason=reason,
        refusal=True,
        model=None,
        tokens={"input": 0, "output": 0, "total": 0},
    )
