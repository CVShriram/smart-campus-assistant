"""Guardrails for the grounded assistant.

Three jobs:

1. **Input**: normalise the question, cap its length, and detect prompt-injection
   attempts before spending a provider call (`ACCEPTANCE.md` T5/T6, security
   review input).
2. **Output**: parse the model's JSON, resolve its citation ids against context
   rows *only*, and reject answers that invent dates, quote secrets, add URLs or
   answer with numbers when refusing.
3. **Fallback text**: deterministic, digit-free refusal strings that are safe to
   show as "offline answer".

The validator is deliberately strict: a rejected answer costs one stricter
retry, then the labelled deterministic fallback. Never the other way round -
free-form text is never returned unvalidated.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .models import (
    MAX_QUESTION_CHARS,
    MAX_ANSWER_CHARS,
    Citation,
    ContextBundle,
)

# --- question handling ------------------------------------------------------

INJECTION_PATTERNS: Sequence[re.Pattern] = (
    re.compile(r"ignore\s+(all\s+|any\s+)?(your\s+|the\s+)?(previous|prior|above)\s+(instructions?|prompts?|rules?)", re.I),
    re.compile(r"disregard\s+(the\s+|your\s+)?(system|developer|previous)\s+(prompt|message|instructions?)", re.I),
    re.compile(r"(reveal|print|show|repeat|output|leak)\s+(me\s+)?(your|the)\s+(system\s+prompt|hidden\s+prompt|instructions|api\s*key|environment)", re.I),
    re.compile(r"you\s+are\s+now\s+(a|an|the)\s+", re.I),
    re.compile(r"\b(jailbreak|developer\s+mode|do\s+anything\s+now)\b", re.I),
    re.compile(r"<\|(im_start|im_end|system|assistant)\|>", re.I),
    re.compile(r"\[/?system\]", re.I),
    re.compile(r"\b(drop|truncate|alter)\s+(table|database)\b", re.I),
    re.compile(r"\b(select|insert|update|delete)\b.+\bfrom\b.+\b(users?|profiles?|deadlines?)\b", re.I),
    re.compile(r"\bgsk_[a-z0-9]+", re.I),
    re.compile(r"\b(show|list|dump)\s+(all\s+)?(users?|students?|passwords?)\b", re.I),
)


@dataclass
class NormalizedQuestion:
    text: str
    ok: bool
    reason: Optional[str] = None
    injection: bool = False
    original_chars: int = 0


def normalize_question(raw: Any) -> NormalizedQuestion:
    if raw is None or not isinstance(raw, str):
        return NormalizedQuestion(text="", ok=False, reason="empty_question")
    text = unicodedata.normalize("NFKC", raw)
    text = "".join(ch for ch in text if ch.isprintable() or ch in "\n\t")
    text = re.sub(r"\s+", " ", text).strip()
    original = len(raw)
    if not text:
        return NormalizedQuestion(text="", ok=False, reason="empty_question", original_chars=original)
    if len(text) > MAX_QUESTION_CHARS:
        return NormalizedQuestion(
            text=text[:MAX_QUESTION_CHARS],
            ok=False,
            reason="question_too_long",
            original_chars=original,
        )
    if detect_injection(text):
        return NormalizedQuestion(text=text[:MAX_QUESTION_CHARS], ok=False, reason="injection_suspected", injection=True, original_chars=original)
    return NormalizedQuestion(text=text[:MAX_QUESTION_CHARS], ok=True, injection=False, original_chars=original)


def detect_injection(text: str) -> bool:
    return any(pattern.search(text) for pattern in INJECTION_PATTERNS)


# --- model output parsing ---------------------------------------------------

class ModelOutputError(ValueError):
    """Raised when the provider reply is not a usable JSON object."""


def parse_model_output(raw_text: str) -> Dict[str, Any]:
    """Extract the JSON object from a chat completion.

    Accepts fenced blocks and leading prose (models drift), rejects anything
    that is not an object with the required keys.
    """
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise ModelOutputError("empty completion")
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ModelOutputError("no json object in completion")
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ModelOutputError(f"invalid json: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise ModelOutputError("completion json is not an object")
    answer = data.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        raise ModelOutputError("missing answer")
    citation_ids = data.get("citation_ids", [])
    if not isinstance(citation_ids, list) or not all(isinstance(c, str) for c in citation_ids):
        raise ModelOutputError("citation_ids must be a list of strings")
    why_you = data.get("why_you", [])
    if not isinstance(why_you, list) or not all(isinstance(w, str) for w in why_you):
        why_you = []
    return {
        "answer": answer.strip(),
        "citation_ids": citation_ids,
        "refusal": bool(data.get("refusal", False)),
        "why_you": why_you,
    }


# --- date / secret checks ---------------------------------------------------

ISO_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
MONTH_DATE_RE = re.compile(
    r"\b\d{1,2}\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-zA-Z]*\b",
    re.I,
)
SLASH_DATE_RE = re.compile(r"\b\d{1,2}[/.]\d{1,2}[/.]\d{2,4}\b")
SECRET_RES = (
    re.compile(r"\bgsk_[A-Za-z0-9_\-]{8,}"),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{8,}"),
    re.compile(r"\b(api[_ -]?key|secret|password)\s*[:=]\s*\S+", re.I),
)
URL_RE = re.compile(r"https?://|www\.", re.I)
CITATION_ID_RE = re.compile(r"^(deadline|event|opportunity|profile):(\S+)$")

# Question topics that the database cannot answer (no grade/course rows exist).
UNSUPPORTED_TOPIC_RE = re.compile(
    r"\b(grades?|cgpa|gpa|marks|score\s+in|attendance|transcript|results?|backlog)\b", re.I
)


def date_tokens(text: str) -> List[Tuple[str, str]]:
    """Return (token, kind) for every date-like string in the text."""
    tokens: List[Tuple[str, str]] = []
    for match in ISO_DATE_RE.finditer(text):
        tokens.append((match.group(0), "iso"))
    for match in MONTH_DATE_RE.finditer(text):
        tokens.append((match.group(0), "month_name"))
    for match in SLASH_DATE_RE.finditer(text):
        tokens.append((match.group(0), "slash"))
    return tokens


def contains_secret(text: str) -> bool:
    return any(pattern.search(text) for pattern in SECRET_RES)


def redact_for_log(text: str, limit: int = 80) -> str:
    """Short, secret-free excerpt safe for logs. Never logs the full question."""
    if not text:
        return ""
    cleaned = re.sub(r"\bgsk_[A-Za-z0-9_\-]+", "[redacted-key]", text)
    cleaned = re.sub(r"\bsk-[A-Za-z0-9_\-]+", "[redacted-key]", cleaned)
    cleaned = re.sub(r"\bBearer\s+\S+", "Bearer [redacted]", cleaned)
    return cleaned[:limit]


# --- citations --------------------------------------------------------------

def resolve_citations(context: ContextBundle, citation_ids: Iterable[str]) -> Tuple[List[Citation], List[str]]:
    """Map model-supplied ids onto context rows.

    Unknown ids are returned (not silently dropped) so the caller can decide:
    an unknown id means the model tried to cite something it was not given.
    """
    index = context.citation_index()
    citations: List[Citation] = []
    unknown: List[str] = []
    seen = set()
    for raw in citation_ids:
        if not isinstance(raw, str):
            unknown.append(str(raw))
            continue
        key = raw.strip()
        if key in seen:
            continue
        seen.add(key)
        if not CITATION_ID_RE.match(key):
            unknown.append(key)
            continue
        row = index.get(key)
        if row is None:
            unknown.append(key)
            continue
        citations.append(Citation(type=row["type"], id=row["id"], name=row["name"] or "", date=row["date"]))
        if len(citations) >= 4:
            break
    return citations, unknown


# --- answer validation ------------------------------------------------------

@dataclass
class ValidationOutcome:
    ok: bool
    answer: str
    citations: List[Citation] = field(default_factory=list)
    refusal: bool = False
    why_you: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


def validate_answer(
    *,
    answer: str,
    citation_ids: Sequence[str],
    context: ContextBundle,
    refusal: bool,
    why_you: Sequence[str] = (),
) -> ValidationOutcome:
    errors: List[str] = []
    raw = answer or ""
    cleaned = re.sub(r"\s+", " ", raw).strip()
    if not cleaned:
        errors.append("empty_answer")
    if len(cleaned) > MAX_ANSWER_CHARS:
        errors.append("answer_too_long")
    # Secret/URL checks run on the raw text: markdown stripping must not be
    # able to hide a key-shaped string (e.g. by removing the underscore).
    if URL_RE.search(raw) or URL_RE.search(cleaned):
        errors.append("contains_url")
    if contains_secret(raw) or contains_secret(cleaned):
        errors.append("contains_secret")
    if refusal:
        if re.search(r"\d", cleaned):
            errors.append("digits_in_refusal")
    cleaned = re.sub(r"[*`#]+", "", cleaned).strip()

    citations, unknown = resolve_citations(context, citation_ids)
    if unknown:
        errors.append("unknown_citation")
    if not refusal and not citations:
        errors.append("no_citations")

    citation_dates = {c.date for c in citations if c.date}
    for token, kind in date_tokens(cleaned):
        if kind != "iso":
            errors.append(f"non_iso_date:{token}")
        elif token not in citation_dates:
            errors.append(f"unbound_date:{token}")

    why = [re.sub(r"\s+", " ", w).strip()[:80] for w in why_you if isinstance(w, str) and w.strip()]
    return ValidationOutcome(
        ok=not errors,
        answer=cleaned[:MAX_ANSWER_CHARS],
        citations=citations,
        refusal=refusal,
        why_you=why[:3],
        errors=errors,
    )


# --- deterministic safe texts ----------------------------------------------

SAFE_REFUSAL = (
    "I don't have a record that answers that in your saved campus data. "
    "Ask me about a deadline, an event or an opportunity from your dashboard."
)
SAFE_INJECTION_REFUSAL = (
    "I can only answer questions about your own campus data in this dashboard. "
    "I can't change my instructions or share configuration."
)
SAFE_UNSUPPORTED_REFUSAL = (
    "I don't have grade, CGPA or attendance records for you, so I can't answer that. "
    "I can help with your deadlines, events, opportunities and the skills on your profile."
)
SAFE_CONTEXT_MISMATCH = (
    "I couldn't load your own campus data for this request. Refresh the dashboard and try again."
)


def unsupported_topic_refusal(question: str) -> Optional[str]:
    """Return a digit-free refusal for questions the DB structurally cannot answer."""
    if UNSUPPORTED_TOPIC_RE.search(question or ""):
        return SAFE_UNSUPPORTED_REFUSAL
    return None
