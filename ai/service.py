"""Assistant orchestration: one grounded turn, bounded and honest.

Turn pipeline (see `ai/README.md` for the full table):

    context/user check -> question normalise -> injection guard -> cache
    -> context-size guard -> rate limit -> provider (or demo/forced fallback)
    -> parse + validate -> one stricter retry -> labelled deterministic fallback

Guarantees:
  * never raises to the caller; worst case is a labelled fallback result;
  * one `RequestBudget` per turn: total wall-clock stays inside
    `AI_BUDGET_SECONDS`, including both provider attempts and the strict retry;
  * `mode` is only "live" when a provider completion actually succeeded;
  * the model never sees another user's rows and never ranks anything;
  * one logical provider call on the happy path, cache returns zero;
  * one structured usage/cost log line per turn with no prompt, answer, key or
    PII (see `ai/observability.py`).
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

from . import fallback
from .budget import RequestBudget
from .cache import SlidingWindowLimiter, TTLCache
from .guardrails import ModelOutputError, normalize_question, parse_model_output, validate_answer
from .groq_client import GroqClient, GroqConfig, ProviderError
from .models import PROMPT_VERSION, AskResult, ContextBundle, cards_from_citations
from .observability import PriceTable, TurnRecord, UsageRecorder, apply_log_level
from .prompts import prompt_store

LOGGER_NAME = "campus.copilot"
MIN_RETRY_SECONDS = 2.5
DEFAULT_MAX_CONTEXT_TOKENS = 1500


@dataclass
class AssistantSettings:
    """Runtime switches, all env-driven (see README)."""

    mode: str = "auto"  # auto | demo | live
    force_fallback: bool = False
    budget_seconds: float = 10.0
    cache_ttl_s: float = 300.0
    cache_entries: int = 64
    rate_limit: int = 10
    rate_window_s: float = 60.0
    log_level: str = "INFO"
    max_context_tokens: int = DEFAULT_MAX_CONTEXT_TOKENS

    @classmethod
    def from_env(cls, env: Optional[Dict[str, str]] = None) -> "AssistantSettings":
        source = os.environ if env is None else env

        def _flag(name: str, default: bool = False) -> bool:
            raw = (source.get(name) or "").strip().lower()
            if raw in ("1", "true", "yes", "on"):
                return True
            if raw in ("0", "false", "no", "off"):
                return False
            return default

        def _num(name: str, default: float, low: float, high: float) -> float:
            try:
                value = float(source.get(name, default))
            except (TypeError, ValueError):
                value = default
            return max(low, min(high, value))

        mode = (source.get("AI_MODE") or "auto").strip().lower()
        if mode not in ("auto", "demo", "live"):
            mode = "auto"
        return cls(
            mode=mode,
            force_fallback=_flag("AI_FORCE_FALLBACK"),
            budget_seconds=_num("AI_BUDGET_SECONDS", 10.0, 3.0, 20.0),
            cache_ttl_s=_num("AI_CACHE_TTL_SECONDS", 300.0, 0.0, 3600.0),
            cache_entries=int(_num("AI_CACHE_ENTRIES", 64, 1, 512)),
            rate_limit=int(_num("AI_RATE_LIMIT_PER_MIN", 10, 1, 120)),
            rate_window_s=_num("AI_RATE_WINDOW_SECONDS", 60.0, 5.0, 300.0),
            log_level=(source.get("AI_LOG_LEVEL") or "INFO").strip().upper(),
            max_context_tokens=int(_num("AI_MAX_CONTEXT_TOKENS", DEFAULT_MAX_CONTEXT_TOKENS, 200, 8000)),
        )


def _user_ref(user_id: str) -> str:
    return hashlib.sha256(str(user_id).encode("utf-8")).hexdigest()[:8]


class AssistantService:
    def __init__(
        self,
        *,
        config: Optional[GroqConfig] = None,
        settings: Optional[AssistantSettings] = None,
        client: Optional[GroqClient] = None,
        cache: Optional[TTLCache] = None,
        limiter: Optional[SlidingWindowLimiter] = None,
        logger: Optional[logging.Logger] = None,
        recorder: Optional[UsageRecorder] = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.config = config or GroqConfig.from_env()
        self.settings = settings or AssistantSettings.from_env()
        self.client = client or GroqClient(self.config)
        self.cache = cache or TTLCache(max_entries=self.settings.cache_entries, ttl_seconds=self.settings.cache_ttl_s)
        self.limiter = limiter or SlidingWindowLimiter(self.settings.rate_limit, self.settings.rate_window_s)
        self.log = logger or logging.getLogger(LOGGER_NAME)
        apply_log_level(self.log, self.settings.log_level)
        # One request clock for the whole service: the budget, the latency
        # measurement and the client all read this same monotonic source.
        self._clock = clock
        self.recorder = recorder or UsageRecorder(prices=PriceTable.from_env(), logger=self.log)
        self.metrics: Dict[str, int] = {"turns": 0, "live": 0, "cached": 0, "fallback": 0, "provider_calls": 0, "provider_attempts": 0}

    # -- public API --------------------------------------------------------
    def ask(
        self,
        user_id: str,
        question: str,
        context: ContextBundle,
        *,
        force_fallback: Optional[bool] = None,
    ) -> AskResult:
        """Answer one question. Always returns an `AskResult`; never raises.

        `context` must be built with `build_context(rows)` from the rows of the
        authenticated user; a mismatched `user_id` is refused, not answered.
        """
        # The single deadline for this request. Created here, derived everywhere
        # else (client attempts, strict retry, logging) - never a fresh timeout.
        budget = RequestBudget.start(self.settings.budget_seconds, clock=self._clock)
        started = budget.started_at
        request_id = uuid.uuid4().hex[:8]
        try:
            return self._ask(user_id, question, context, request_id, budget, force_fallback)
        except Exception as exc:  # noqa: BLE001 - a crash must never 500 the demo
            result = fallback.refuse("internal_error", kind="generic")
            result.with_timing(budget.elapsed_ms())
            self._record(
                request_id=request_id,
                user_id=user_id,
                result=result,
                started=started,
                question_chars=len(question or ""),
                provider_calls=0,
                context_digest="",
                extra={"exception": exc.__class__.__name__},
                budget=budget,
                level=logging.ERROR,
            )
            return result

    def usage_summary(self) -> Dict[str, Any]:
        """Counts, latency p50/p95, fallback rate, tokens and estimated cost."""
        return self.recorder.summary()

    # -- internals ---------------------------------------------------------
    def _ask(
        self,
        user_id: str,
        question: str,
        context: ContextBundle,
        request_id: str,
        budget: RequestBudget,
        force_fallback: Optional[bool],
    ) -> AskResult:
        state = {"provider_calls": 0, "provider_attempts": 0}
        context_digest = ""
        context_tokens_est = 0
        question_chars = len(question or "")

        def finish(result: AskResult, extra: Dict[str, Any]) -> AskResult:
            """Close out a turn: timing, counters and the usage log line."""
            payload: Dict[str, Any] = {"context_tokens_est": context_tokens_est}
            payload.update(extra)
            return self._finish(
                result,
                request_id,
                user_id,
                budget.started_at,
                question_chars,
                state["provider_calls"],
                context_digest,
                payload,
                budget,
                provider_attempts=state["provider_attempts"],
            )

        if context is None or str(getattr(context.profile, "user_id", "")) != str(user_id):
            result = fallback.refuse("context_mismatch", kind="context_mismatch")
            return finish(result, {"context_ok": False})

        context_digest = context.digest()
        normalized = normalize_question(question)
        if not normalized.ok:
            kind = "injection" if normalized.injection else "empty"
            result = fallback.refuse(normalized.reason or "invalid_question", kind=kind)
            return finish(result, {"guardrail": normalized.reason})

        # Defensive bound: the bundle is already row-capped, so this only trips
        # on pathological text. A labelled fallback beats a 413 from the model.
        context_tokens_est = context.token_estimate()
        if context_tokens_est > self.settings.max_context_tokens:
            result = fallback.compose(context, normalized.text, "context_too_large")
            return finish(result, {"max_context_tokens": self.settings.max_context_tokens})

        cache_key = self._cache_key(user_id, normalized.text, context_digest)
        cached = self.cache.get(cache_key)
        if cached is not None:
            result = copy.copy(cached)
            result.mode = "cached" if cached.mode == "live" else cached.mode
            result.cached = True
            result.latency_ms = budget.elapsed_ms()
            return finish(result, {"cache": "hit"})

        forced = self.settings.force_fallback if force_fallback is None else bool(force_fallback)
        demo_mode = self.settings.mode == "demo"

        if demo_mode:
            result = fallback.compose(context, normalized.text, "demo_mode")
            return finish(result, {"mode_switch": "demo"})
        if forced:
            result = fallback.compose(context, normalized.text, "forced_fallback")
            return finish(result, {"mode_switch": "forced"})
        # AI_MODE=live without a key is a configuration error, not a live call.
        if not self.config.configured:
            result = fallback.compose(context, normalized.text, "no_api_key")
            return finish(result, {"key_present": False})

        allowed, retry_after = self.limiter.check(str(user_id))
        if not allowed:
            result = fallback.compose(context, normalized.text, "rate_limited")
            return finish(result, {"limiter": "blocked", "retry_after_s": retry_after})

        context_json = context.to_prompt_json()
        completion = None
        try:
            messages = prompt_store.build_messages(context_json, normalized.text)
            state["provider_calls"] += 1
            self.metrics["provider_calls"] += 1
            completion = self.client.complete(messages, deadline=budget)
            state["provider_attempts"] += completion.attempts
            self.metrics["provider_attempts"] += completion.attempts
            outcome = self._validate(completion.text, context)
        except ProviderError as exc:
            state["provider_attempts"] += max(0, exc.attempts)
            self.metrics["provider_attempts"] += max(0, exc.attempts)
            result = fallback.compose(context, normalized.text, exc.kind)
            return finish(
                result,
                {"provider_error": exc.kind, "provider_status": exc.status, "retry_after_s": exc.retry_after_s},
            )

        if not outcome["ok"]:
            self._log_validation_failure(request_id, outcome["errors"])
            # The strict retry is a *second* call on the same budget: if the
            # first answer already ate the turn, fall back instead of
            # overrunning the deadline.
            retry_affordable = budget.remaining() > MIN_RETRY_SECONDS
            if retry_affordable:
                try:
                    state["provider_calls"] += 1
                    self.metrics["provider_calls"] += 1
                    completion = self.client.complete(
                        prompt_store.build_messages(context_json, normalized.text, strict=True),
                        deadline=budget,
                    )
                    state["provider_attempts"] += completion.attempts
                    self.metrics["provider_attempts"] += completion.attempts
                    outcome = self._validate(completion.text, context)
                except ProviderError as exc:
                    state["provider_attempts"] += max(0, exc.attempts)
                    self.metrics["provider_attempts"] += max(0, exc.attempts)
                    result = fallback.compose(context, normalized.text, exc.kind)
                    return finish(result, {"provider_error": exc.kind, "strict_retry": True})
            if not outcome["ok"]:
                result = fallback.compose(context, normalized.text, "invalid_output")
                return finish(result, {"validation_errors": outcome["errors"][:3], "strict_retry": retry_affordable})

        assert completion is not None
        citations = outcome["citations"]
        if outcome["refusal"]:
            citations = []
        result = AskResult(
            answer_text=outcome["answer"],
            mode="live",
            citations=citations,
            cards=cards_from_citations(citations, context) if citations else [],
            why_you=[] if outcome["refusal"] else outcome["why_you"],
            fallback_reason=None,
            refusal=bool(outcome["refusal"]),
            model=completion.model,
            prompt_version=PROMPT_VERSION,
            tokens=dict(completion.usage),
            provider_request_id=completion.request_id,
        )
        self.cache.set(cache_key, result)
        return finish(result, {"provider_latency_ms": completion.latency_ms, "provider_attempts": completion.attempts})

    def _validate(self, raw_text: str, context: ContextBundle) -> Dict[str, Any]:
        try:
            parsed = parse_model_output(raw_text)
        except ModelOutputError as exc:
            return {"ok": False, "errors": [f"unparsable:{exc}"], "answer": "", "citations": [], "refusal": True, "why_you": []}
        outcome = validate_answer(
            answer=parsed["answer"],
            citation_ids=parsed["citation_ids"],
            context=context,
            refusal=parsed["refusal"],
            why_you=parsed["why_you"],
        )
        return {
            "ok": outcome.ok,
            "errors": outcome.errors,
            "answer": outcome.answer,
            "citations": outcome.citations,
            "refusal": outcome.refusal,
            "why_you": outcome.why_you,
        }

    def _cache_key(self, user_id: str, question: str, context_digest: str) -> str:
        raw = "|".join([str(user_id), PROMPT_VERSION, self.config.model, question.strip().lower(), context_digest])
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _finish(
        self,
        result: AskResult,
        request_id: str,
        user_id: str,
        started: float,
        question_chars: int,
        provider_calls: int,
        context_digest: str,
        extra: Dict[str, Any],
        budget: Optional[RequestBudget] = None,
        provider_attempts: int = 0,
    ) -> AskResult:
        result.with_timing(budget.elapsed_ms() if budget is not None else int((self._clock() - started) * 1000))
        self.metrics["turns"] += 1
        if result.mode == "fallback":
            self.metrics["fallback"] += 1
        elif result.mode == "cached":
            self.metrics["cached"] += 1
        else:
            self.metrics["live"] += 1
        self._record(
            request_id=request_id,
            user_id=user_id,
            result=result,
            started=started,
            question_chars=question_chars,
            provider_calls=provider_calls,
            context_digest=context_digest,
            extra=extra,
            budget=budget,
            provider_attempts=provider_attempts,
        )
        return result

    def _record(
        self,
        *,
        request_id: str,
        user_id: str,
        result: AskResult,
        started: float,
        question_chars: int,
        provider_calls: int,
        context_digest: str,
        extra: Dict[str, Any],
        budget: Optional[RequestBudget] = None,
        provider_attempts: int = 0,
        level: int = logging.INFO,
    ) -> Dict[str, Any]:
        """Emit the single usage/cost line for this turn.

        Only structured, non-user fields are passed on: no question, no answer,
        no prompt, no headers, no key (see `ai/observability.py`).
        """
        # A cached turn consumed no tokens for this request: bill it at zero.
        tokens = {"input": 0, "output": 0, "total": 0} if result.cached else dict(result.tokens or {})
        turn = TurnRecord(
            request_id=request_id,
            user_ref=_user_ref(user_id),
            mode=result.mode,
            label=result.label,
            provider="groq",
            model=result.model,
            prompt_version=result.prompt_version,
            latency_ms=result.latency_ms,
            prompt_tokens=int(tokens.get("input") or 0),
            completion_tokens=int(tokens.get("output") or 0),
            total_tokens=int(tokens.get("total") or 0),
            cached=result.cached,
            fallback_reason=result.fallback_reason,
            refusal=result.refusal,
            provider_calls=provider_calls,
            provider_attempts=provider_attempts,
            citations=[f"{c.type}:{c.id}" for c in result.citations],
            question_chars=question_chars,
            context_digest=context_digest,
            context_tokens_est=int(extra.get("context_tokens_est") or 0),
            guardrail_flags=_guardrail_flags(result, extra),
            budget_ms=int(round((budget.budget_s if budget is not None else self.settings.budget_seconds) * 1000)),
            deadline_remaining_ms=budget.remaining_ms() if budget is not None else 0,
            extra=extra,
        )
        return self.recorder.record(turn, level=level)

    def _log_validation_failure(self, request_id: str, errors: Any) -> None:
        self.log.warning(
            json.dumps(
                {"event": "assistant_validation_failed", "request_id": request_id, "errors": list(errors)[:3]},
                sort_keys=True,
            )
        )


def _guardrail_flags(result: AskResult, extra: Dict[str, Any]) -> list:
    """Which guardrails fired for this turn (names only, no user text)."""
    flags = []
    reason = extra.get("guardrail")
    if reason:
        flags.append(str(reason))
    if extra.get("context_ok") is False:
        flags.append("context_mismatch")
    if extra.get("validation_errors"):
        flags.append("invalid_output")
    if extra.get("max_context_tokens"):
        flags.append("context_too_large")
    if result.refusal and "refusal" not in flags:
        flags.append("refusal")
    return flags


# ---------------------------------------------------------------------------
# Module-level convenience for the backend
# ---------------------------------------------------------------------------

_default_service: Optional[AssistantService] = None


def get_service() -> AssistantService:
    global _default_service
    if _default_service is None:
        _default_service = AssistantService()
    return _default_service


def ask(user_id: str, question: str, context: ContextBundle, *, force_fallback: Optional[bool] = None) -> Dict[str, Any]:
    """One-call helper: returns the API response body (`AskResult.to_api()`)."""
    return get_service().ask(user_id, question, context, force_fallback=force_fallback).to_api()
