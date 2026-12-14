"""Groq adapter (OpenAI-compatible `/chat/completions`).

Deliberately small and dependency-free (stdlib `urllib`): the backend gets one
sync function it can run in a threadpool, and tests can inject a fake transport
without HTTP.

Policy implemented here (ARCHITECTURE.md sections 9 and 14):
  * key read from `GROQ_API_KEY` only - never logged, never defaulted;
  * **one** wall-clock budget per completion, taken from the caller's
    `RequestBudget` (or `GROQ_TOTAL_BUDGET_SECONDS` if none is passed) and
    measured on that budget's clock - the client never adds a timeout of its
    own, and a deadline from a different clock can no longer be misread;
  * one bounded retry (`GROQ_MAX_RETRIES`, default 1) for timeout / 5xx / 429;
  * retry sleeps are clamped to the remaining budget, so retries cannot push a
    turn past its deadline;
  * 429 honours `retry-after` and gives up instead of sleeping into the demo;
  * a 400 caused by `response_format` is retried once without JSON mode;
  * every failure is classified so the service can label the fallback
    (`timeout`, `rate_limited`, `server_error`, `auth_error`, `bad_request`...).
"""

from __future__ import annotations

import json
import os
import re
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from .budget import RequestBudget

DEFAULT_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_MODEL = "openai/gpt-oss-20b"
MIN_ATTEMPT_SECONDS = 1.0
RETRY_SLEEP_SECONDS = 0.2

Transport = Callable[[str, Dict[str, str], Dict[str, Any], float], Tuple[int, Dict[str, str], str]]


class ProviderError(RuntimeError):
    """Classified provider failure. `kind` is what the response labels."""

    KINDS = (
        "missing_key",
        "timeout",
        "rate_limited",
        "server_error",
        "auth_error",
        "bad_request",
        "network_error",
        "bad_response",
        "budget_exhausted",
    )

    def __init__(
        self,
        kind: str,
        message: str = "",
        *,
        status: Optional[int] = None,
        retry_after_s: Optional[float] = None,
        request_id: Optional[str] = None,
        attempts: int = 0,
    ) -> None:
        if kind not in self.KINDS:
            raise ValueError(f"unknown provider error kind: {kind}")
        super().__init__(message or kind)
        self.kind = kind
        self.message = message or kind
        self.status = status
        self.retry_after_s = retry_after_s
        self.request_id = request_id
        self.attempts = attempts

    def to_log(self) -> Dict[str, Any]:
        return {
            "provider_error": self.kind,
            "provider_status": self.status,
            "provider_retry_after_s": self.retry_after_s,
            "provider_request_id": self.request_id,
            "provider_attempts": self.attempts,
        }


@dataclass(frozen=True)
class Completion:
    text: str
    model: str
    request_id: Optional[str] = None
    usage: Dict[str, int] = field(default_factory=lambda: {"input": 0, "output": 0, "total": 0})
    latency_ms: int = 0
    attempts: int = 0
    json_mode: bool = True


@dataclass
class GroqConfig:
    api_key: str = ""
    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    timeout_s: float = 8.0
    total_budget_s: float = 9.0
    max_retries: int = 1
    temperature: float = 0.2
    max_tokens: int = 350
    json_mode: bool = True
    max_retry_after_s: float = 2.0

    @classmethod
    def from_env(cls, env: Optional[Dict[str, str]] = None) -> "GroqConfig":
        source = os.environ if env is None else env
        return cls(
            api_key=(source.get("GROQ_API_KEY") or "").strip(),
            base_url=(source.get("GROQ_BASE_URL") or DEFAULT_BASE_URL).strip().rstrip("/"),
            model=(source.get("GROQ_MODEL") or DEFAULT_MODEL).strip(),
            timeout_s=_clamp_float(source.get("GROQ_TIMEOUT_SECONDS"), 8.0, 1.0, 20.0),
            total_budget_s=_clamp_float(source.get("GROQ_TOTAL_BUDGET_SECONDS"), 9.0, 2.0, 30.0),
            max_retries=_clamp_int(source.get("GROQ_MAX_RETRIES"), 1, 0, 2),
            temperature=_clamp_float(source.get("GROQ_TEMPERATURE"), 0.2, 0.0, 1.0),
            max_tokens=_clamp_int(source.get("GROQ_MAX_TOKENS"), 350, 80, 900),
            json_mode=(source.get("GROQ_RESPONSE_FORMAT") or "json_object").strip().lower() != "none",
            max_retry_after_s=_clamp_float(source.get("GROQ_MAX_RETRY_AFTER_SECONDS"), 2.0, 0.0, 10.0),
        )

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def safe_summary(self) -> Dict[str, Any]:
        """Config for logs - no key, ever."""
        return {
            "provider": "groq",
            "model": self.model,
            "base_url": self.base_url,
            "timeout_s": self.timeout_s,
            "total_budget_s": self.total_budget_s,
            "max_retries": self.max_retries,
            "max_tokens": self.max_tokens,
            "json_mode": self.json_mode,
            "key_present": self.configured,
        }


def _clamp_float(raw: Optional[str], default: float, low: float, high: float) -> float:
    try:
        value = float(raw) if raw not in (None, "") else default
    except (TypeError, ValueError):
        value = default
    return max(low, min(high, value))


def _clamp_int(raw: Optional[str], default: int, low: int, high: int) -> int:
    try:
        value = int(raw) if raw not in (None, "") else default
    except (TypeError, ValueError):
        value = default
    return max(low, min(high, value))


def _parse_retry_after(value: Optional[str]) -> Optional[float]:
    if not value:
        return None
    try:
        return max(0.0, float(value.strip()))
    except ValueError:
        pass
    try:
        when = parsedate_to_datetime(value)
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError):
        return None


def _urllib_transport(url: str, headers: Dict[str, str], payload: Dict[str, Any], timeout: float) -> Tuple[int, Dict[str, str], str]:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url=url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return int(response.status), dict(response.headers), response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:  # non-2xx still carries a body/headers
        return int(exc.code), dict(exc.headers or {}), exc.read().decode("utf-8", "replace")


class GroqClient:
    def __init__(
        self,
        config: Optional[GroqConfig] = None,
        *,
        transport: Optional[Transport] = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.config = config or GroqConfig.from_env()
        self._transport = transport or _urllib_transport
        self._sleep = sleep
        self._clock = clock

    # -- public ------------------------------------------------------------
    def complete(
        self,
        messages: List[Dict[str, str]],
        *,
        deadline: Optional[Union[RequestBudget, float]] = None,
    ) -> Completion:
        """One completion, bounded by a single deadline.

        `deadline` should be the request's `RequestBudget` so the client and the
        service share one monotonic clock. A bare float is still accepted for
        backwards compatibility and is interpreted as an absolute deadline on
        this client's clock.
        """
        if not self.config.configured:
            raise ProviderError("missing_key", "GROQ_API_KEY is not set")
        budget = self._resolve_budget(deadline)
        attempts = 0
        json_mode = self.config.json_mode
        last_error: Optional[ProviderError] = None

        while attempts <= self.config.max_retries:
            # Clamped: never more time than the request has left.
            attempt_timeout = budget.attempt_timeout(self.config.timeout_s)
            if attempt_timeout < MIN_ATTEMPT_SECONDS:
                raise ProviderError("budget_exhausted", "no time left for another provider attempt", attempts=attempts)
            attempts += 1
            payload = self._payload(messages, json_mode=json_mode)
            headers = {
                "Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "smart-campus-assistant/ai-v1",
            }
            request_started = budget.clock()
            try:
                status, response_headers, body = self._transport(
                    f"{self.config.base_url}/chat/completions",
                    headers,
                    payload,
                    attempt_timeout,
                )
            except (socket.timeout, TimeoutError) as exc:
                last_error = ProviderError("timeout", f"provider timed out: {exc.__class__.__name__}", attempts=attempts)
                if not self._can_retry(attempts, budget):
                    raise last_error
                continue
            except urllib.error.URLError as exc:
                reason = getattr(exc, "reason", exc)
                if isinstance(reason, (socket.timeout, TimeoutError)) or "timed out" in str(reason).lower():
                    last_error = ProviderError("timeout", "provider timed out", attempts=attempts)
                else:
                    last_error = ProviderError("network_error", f"network error: {reason.__class__.__name__}", attempts=attempts)
                if not self._can_retry(attempts, budget):
                    raise last_error
                continue
            except Exception as exc:  # noqa: BLE001 - transport must never crash the request
                last_error = ProviderError("network_error", f"transport failure: {exc.__class__.__name__}", attempts=attempts)
                if not self._can_retry(attempts, budget):
                    raise last_error
                continue

            latency_ms = int((budget.clock() - request_started) * 1000)
            lower_headers = {str(k).lower(): str(v) for k, v in (response_headers or {}).items()}

            if 200 <= status < 300:
                parsed = self._parse_success(body, attempts, latency_ms, json_mode)
                return parsed

            # 429: honour retry-after; never sleep past the budget.
            if status == 429:
                retry_after = _parse_retry_after(lower_headers.get("retry-after"))
                err = ProviderError(
                    "rate_limited",
                    "provider rate limit",
                    status=status,
                    retry_after_s=retry_after,
                    request_id=lower_headers.get("x-request-id"),
                    attempts=attempts,
                )
                wait = retry_after if retry_after is not None else 0.0
                can_wait = (
                    attempts <= self.config.max_retries
                    and wait <= self.config.max_retry_after_s
                    and budget.usable() > wait + MIN_ATTEMPT_SECONDS
                )
                if not can_wait:
                    raise err
                self._sleep(wait)
                continue

            if 500 <= status < 600:
                last_error = ProviderError(
                    "server_error",
                    "provider 5xx",
                    status=status,
                    request_id=lower_headers.get("x-request-id"),
                    attempts=attempts,
                )
                if not self._can_retry(attempts, budget):
                    raise last_error
                self._sleep(min(RETRY_SLEEP_SECONDS, max(0.0, budget.usable() - MIN_ATTEMPT_SECONDS)))
                continue

            if status in (400, 404, 422) and json_mode:
                # Some models reject response_format; retry plainly rather than
                # losing the turn. Still bounded by max_retries.
                message = _error_message(body)
                if attempts <= self.config.max_retries and "response_format" in message.lower():
                    json_mode = False
                    continue

            if status in (401, 403):
                raise ProviderError("auth_error", "provider rejected the API key", status=status, attempts=attempts)

            if 400 <= status < 500:
                raise ProviderError(
                    "bad_request",
                    f"provider rejected the request ({status}): {_error_message(body)}",
                    status=status,
                    attempts=attempts,
                )

            raise ProviderError("bad_response", f"unexpected provider status {status}", status=status, attempts=attempts)

        raise last_error or ProviderError("server_error", "provider call failed", attempts=attempts)

    def _resolve_budget(self, deadline: Optional[Union[RequestBudget, float]]) -> RequestBudget:
        """Exactly one deadline per call, on exactly one clock."""
        if isinstance(deadline, RequestBudget):
            return deadline
        if deadline is None:
            return RequestBudget.start(self.config.total_budget_s, clock=self._clock)
        return RequestBudget.until(float(deadline), clock=self._clock)

    # -- internals ---------------------------------------------------------
    def _payload(self, messages: List[Dict[str, str]], *, json_mode: bool) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        return payload

    def _can_retry(self, attempts: int, budget: RequestBudget) -> bool:
        return attempts <= self.config.max_retries and budget.can_start(MIN_ATTEMPT_SECONDS + RETRY_SLEEP_SECONDS)

    def _parse_success(self, body: str, attempts: int, latency_ms: int, json_mode: bool) -> Completion:
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            raise ProviderError("bad_response", "provider body is not json", attempts=attempts) from None
        choices = data.get("choices") or []
        if not choices:
            raise ProviderError("bad_response", "provider returned no choices", attempts=attempts)
        message = choices[0].get("message") or {}
        content = message.get("content")
        if not isinstance(content, str):
            raise ProviderError("bad_response", "provider message has no text content", attempts=attempts)
        usage = data.get("usage") or {}
        request_id = data.get("id")
        groq_meta = data.get("x_groq")
        if isinstance(groq_meta, dict) and groq_meta.get("id"):
            request_id = groq_meta["id"]
        return Completion(
            text=content,
            model=str(data.get("model") or self.config.model),
            request_id=request_id,
            usage={
                "input": int(usage.get("prompt_tokens") or 0),
                "output": int(usage.get("completion_tokens") or 0),
                "total": int(usage.get("total_tokens") or 0),
            },
            latency_ms=latency_ms,
            attempts=attempts,
            json_mode=json_mode,
        )


def _error_message(body: str) -> str:
    if not body:
        return ""
    try:
        data = json.loads(body)
        message = data.get("error", {}).get("message") if isinstance(data.get("error"), dict) else data.get("message")
        text = str(message or "")
    except (json.JSONDecodeError, AttributeError):
        text = body
    text = re.sub(r"\s+", " ", text).strip()
    return text[:200]


def provider_summary(client: GroqClient) -> Dict[str, Any]:
    return client.config.safe_summary()
