"""Structured usage / cost recorder for the assistant.

One JSON log line per assistant turn on logger `campus.copilot`, event
`assistant_turn`, plus an in-process ring buffer so the demo and tests can read
a summary without a log shipper:

    recorder summary  ->  {"turns": 12, "by_mode": {...}, "fallback_rate": 0.25,
                           "latency_ms": {"p50": 940.0, "p95": 1780.0, ...},
                           "tokens": {...}, "estimated_cost_usd": 0.0007, ...}

Privacy rules (enforced by tests):
  * never the question, the answer, the prompt, headers or the API key;
  * `request_id` is a random id minted per turn, `user_ref` is a sha256 prefix;
  * `citation_ids` are row ids the caller already owns.

Cost is an **estimate**: provider-reported token counts multiplied by
configurable per-million-token prices (`AI_PRICE_INPUT_PER_1M`,
`AI_PRICE_OUTPUT_PER_1M`). Defaults are the published list prices we assume for
`openai/gpt-oss-20b`; they are labelled assumptions, not billing data. Cached
turns cost 0 because no provider call happened for that request.
"""

from __future__ import annotations

import json
import logging
import math
import os
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence

EVENT_NAME = "assistant_turn"
DEFAULT_PRICE_INPUT_PER_1M = 0.075  # USD / 1M prompt tokens (assumed list price)
DEFAULT_PRICE_OUTPUT_PER_1M = 0.30  # USD / 1M completion tokens (assumed list price)
DEFAULT_LOG_LEVEL = "INFO"


# ---------------------------------------------------------------------------
# Pricing
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PriceTable:
    input_per_1m_usd: float = DEFAULT_PRICE_INPUT_PER_1M
    output_per_1m_usd: float = DEFAULT_PRICE_OUTPUT_PER_1M

    @classmethod
    def from_env(cls, env: Optional[Dict[str, str]] = None) -> "PriceTable":
        source = os.environ if env is None else env
        return cls(
            input_per_1m_usd=_positive_float(source.get("AI_PRICE_INPUT_PER_1M"), DEFAULT_PRICE_INPUT_PER_1M),
            output_per_1m_usd=_positive_float(source.get("AI_PRICE_OUTPUT_PER_1M"), DEFAULT_PRICE_OUTPUT_PER_1M),
        )

    def cost_usd(self, prompt_tokens: int, completion_tokens: int) -> float:
        return estimate_cost_usd(self, prompt_tokens, completion_tokens)


def _positive_float(raw: Optional[str], default: float) -> float:
    try:
        value = float(str(raw).strip()) if raw not in (None, "") else default
    except (TypeError, ValueError):
        return default
    if value < 0 or value != value:  # negative or NaN
        return default
    return value


def estimate_cost_usd(prices: PriceTable, prompt_tokens: int, completion_tokens: int) -> float:
    cost = (
        max(0, int(prompt_tokens)) * prices.input_per_1m_usd
        + max(0, int(completion_tokens)) * prices.output_per_1m_usd
    ) / 1_000_000.0
    return round(cost, 10)


# ---------------------------------------------------------------------------
# One turn
# ---------------------------------------------------------------------------

@dataclass
class TurnRecord:
    request_id: str
    user_ref: str = ""
    mode: str = "fallback"
    label: str = "offline answer"
    provider: str = "groq"
    model: Optional[str] = None
    prompt_version: str = "v1"
    latency_ms: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cached: bool = False
    fallback_reason: Optional[str] = None
    refusal: bool = False
    provider_calls: int = 0
    provider_attempts: int = 0
    citations: List[str] = field(default_factory=list)
    question_chars: int = 0
    context_digest: str = ""
    context_tokens_est: int = 0
    guardrail_flags: List[str] = field(default_factory=list)
    budget_ms: int = 0
    deadline_remaining_ms: int = 0
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_event(self) -> Dict[str, Any]:
        """Flat, JSON-safe log payload. Structured ids only - never user text."""
        total = int(self.total_tokens) or (int(self.prompt_tokens) + int(self.completion_tokens))
        event: Dict[str, Any] = {
            "event": EVENT_NAME,
            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "request_id": self.request_id,
            "user_ref": self.user_ref,
            "provider": self.provider,
            "model": self.model,
            "mode": self.mode,
            "label": self.label,
            "prompt_version": self.prompt_version,
            "latency_ms": int(self.latency_ms),
            "prompt_tokens": int(self.prompt_tokens),
            "completion_tokens": int(self.completion_tokens),
            "total_tokens": total,
            "tokens": {
                "input": int(self.prompt_tokens),
                "output": int(self.completion_tokens),
                "total": total,
            },
            "estimated_cost_usd": 0.0,
            "cached": bool(self.cached),
            "fallback_reason": self.fallback_reason,
            "refusal": bool(self.refusal),
            "provider_calls": int(self.provider_calls),
            "provider_attempts": int(self.provider_attempts),
            "citations": len(self.citations),
            "citation_ids": list(self.citations),
            "question_chars": int(self.question_chars),
            "context_digest": self.context_digest,
            "context_tokens_est": int(self.context_tokens_est),
            "guardrail_flags": list(self.guardrail_flags),
            "budget_ms": int(self.budget_ms),
            "deadline_remaining_ms": int(self.deadline_remaining_ms),
        }
        event.update(self.extra)
        return event


# ---------------------------------------------------------------------------
# Recorder
# ---------------------------------------------------------------------------

class UsageRecorder:
    """Logs one JSON line per turn and keeps a bounded in-process sample."""

    def __init__(
        self,
        *,
        prices: Optional[PriceTable] = None,
        logger: Optional[logging.Logger] = None,
        cap: int = 500,
        level: int = logging.INFO,
    ) -> None:
        self.prices = prices or PriceTable()
        self.log = logger or logging.getLogger("campus.copilot")
        self.cap = max(1, int(cap))
        self.level = level
        self._events: List[Dict[str, Any]] = []
        self._lock = threading.Lock()

    def record(self, turn: TurnRecord, level: Optional[int] = None) -> Dict[str, Any]:
        event = turn.to_event()
        event["estimated_cost_usd"] = estimate_cost_usd(
            self.prices, event["prompt_tokens"], event["completion_tokens"]
        )
        event["price_input_per_1m_usd"] = self.prices.input_per_1m_usd
        event["price_output_per_1m_usd"] = self.prices.output_per_1m_usd
        # json.dumps of our own structured fields only.
        self.log.log(self.level if level is None else level, json.dumps(event, sort_keys=True, default=str))
        with self._lock:
            self._events.append(event)
            if len(self._events) > self.cap:
                del self._events[: len(self._events) - self.cap]
        return event

    def events(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._events)

    def summary(self) -> Dict[str, Any]:
        return summarize(self.events())

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


# ---------------------------------------------------------------------------
# Summary helpers (pure functions, safe to use from the demo/tests)
# ---------------------------------------------------------------------------

def percentile(values: Sequence[float], p: float) -> Optional[float]:
    """Linear-interpolated percentile; None for no data (never raises)."""
    if not values:
        return None
    ordered = sorted(float(v) for v in values)
    if len(ordered) == 1:
        return ordered[0]
    rank = max(0.0, min(100.0, float(p))) / 100.0 * (len(ordered) - 1)
    low = int(math.floor(rank))
    high = int(math.ceil(rank))
    if low == high:
        return ordered[low]
    return ordered[low] + (ordered[high] - ordered[low]) * (rank - low)


def summarize(events: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """Counts, latency p50/p95, fallback rate, tokens and estimated cost."""
    rows = list(events)
    turns = len(rows)
    by_mode = {"live": 0, "cached": 0, "fallback": 0}
    latencies: List[float] = []
    prompt_tokens = 0
    completion_tokens = 0
    total_tokens = 0
    cost = 0.0
    provider_calls = 0
    provider_attempts = 0
    fallback_reasons: Dict[str, int] = {}
    guardrail_flags: Dict[str, int] = {}
    models: Dict[str, int] = {}

    for row in rows:
        mode = str(row.get("mode") or "fallback")
        by_mode[mode] = by_mode.get(mode, 0) + 1
        latencies.append(float(row.get("latency_ms") or 0))
        prompt_tokens += int(row.get("prompt_tokens") or 0)
        completion_tokens += int(row.get("completion_tokens") or 0)
        total_tokens += int(row.get("total_tokens") or 0)
        cost += float(row.get("estimated_cost_usd") or 0.0)
        provider_calls += int(row.get("provider_calls") or 0)
        provider_attempts += int(row.get("provider_attempts") or 0)
        reason = row.get("fallback_reason")
        if reason:
            fallback_reasons[str(reason)] = fallback_reasons.get(str(reason), 0) + 1
        for flag in row.get("guardrail_flags") or []:
            guardrail_flags[str(flag)] = guardrail_flags.get(str(flag), 0) + 1
        model = row.get("model")
        if model:
            models[str(model)] = models.get(str(model), 0) + 1

    cached = by_mode.get("cached", 0)
    fallback = by_mode.get("fallback", 0)
    return {
        "turns": turns,
        "by_mode": by_mode,
        "fallback_rate": round(fallback / turns, 4) if turns else 0.0,
        "cache_hit_rate": round(cached / turns, 4) if turns else 0.0,
        "provider_calls": provider_calls,
        "provider_attempts": provider_attempts,
        "latency_ms": {
            "p50": percentile(latencies, 50),
            "p95": percentile(latencies, 95),
            "min": int(min(latencies)) if latencies else None,
            "max": int(max(latencies)) if latencies else None,
            "mean": round(sum(latencies) / turns, 1) if turns else None,
        },
        "tokens": {
            "prompt": prompt_tokens,
            "completion": completion_tokens,
            "total": total_tokens,
        },
        "estimated_cost_usd": round(cost, 10),
        "fallback_reasons": fallback_reasons,
        "guardrail_flags": guardrail_flags,
        "models": models,
    }


def apply_log_level(logger: logging.Logger, level_name: Optional[str]) -> None:
    """Apply `AI_LOG_LEVEL`; invalid names keep the logger's current level."""
    if not level_name:
        return
    level = getattr(logging, str(level_name).strip().upper(), None)
    if isinstance(level, int):
        logger.setLevel(level)


def summary_line(summary: Dict[str, Any]) -> str:
    """One-line human summary for the demo output."""
    latency = summary.get("latency_ms") or {}
    return (
        f"turns={summary.get('turns', 0)} modes={summary.get('by_mode', {})} "
        f"fallback_rate={summary.get('fallback_rate', 0.0)} "
        f"p50={latency.get('p50')}ms p95={latency.get('p95')}ms "
        f"tokens={summary.get('tokens', {}).get('total', 0)} "
        f"cost_usd={summary.get('estimated_cost_usd', 0.0)}"
    )
