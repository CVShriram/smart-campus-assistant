"""Shared deterministic doubles for the ai tests: no network, no real sleeping.

Everything here is a test double, not production code:
  * `FakeClock` - a monotonic clock under test control; `advance()` simulates
    wall-clock time spent in a blocking call (socket read, retry sleep);
  * `hanging_transport` - a provider that blocks for exactly the timeout it was
    given and then raises `TimeoutError` (the worst case for the deadline);
  * `AdvancingTransport` - charges simulated time and then delegates, so a
    scripted provider can be "slow but successful";
  * `StaticTransport` - fixed HTTP status/body responses for 401/429/500 paths.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

from ai.context import build_context, demo_rows
from ai.evals.run_evals import ScriptedTransport
from ai.groq_client import GroqClient, GroqConfig
from ai.service import AssistantService, AssistantSettings

DUMMY_KEY = "unit-test-key-not-real"
QUESTION = "What should I focus on this week?"


class FakeClock:
    """Monotonic clock whose value only moves when the test moves it."""

    def __init__(self, start: float = 1000.0) -> None:
        self.now = float(start)

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> float:
        self.now += max(0.0, float(seconds))
        return self.now

    def offset(self, seconds: float) -> Callable[[], float]:
        """A clock with the same rate but a different epoch (the old defect)."""
        base = self
        offset_s = float(seconds)
        return lambda: base.now + offset_s


class LogCapture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.messages: List[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


def capture_logger(name: Optional[str] = None) -> Tuple[logging.Logger, LogCapture]:
    name = name or f"campus.copilot.tests.{uuid.uuid4().hex[:8]}"
    logger = logging.getLogger(name)
    logger.handlers.clear()
    logger.setLevel(logging.INFO)
    logger.propagate = False
    capture = LogCapture()
    logger.addHandler(capture)
    return logger, capture


def hanging_transport(clock: FakeClock, calls: Optional[List[Dict[str, Any]]] = None):
    """Block for the whole per-attempt timeout, then time out (worst case)."""
    calls = calls if calls is not None else []

    def transport(url: str, headers: Dict[str, str], payload: Dict[str, Any], timeout: float):
        calls.append({"timeout": timeout, "payload": payload})
        clock.advance(timeout)
        raise TimeoutError("simulated provider timeout")

    transport.calls = calls  # type: ignore[attr-defined]
    return transport


class AdvancingTransport:
    """Charge simulated wall-clock time, then delegate to another transport."""

    def __init__(self, inner: Any, clock: FakeClock, seconds: float) -> None:
        self.inner = inner
        self.clock = clock
        self.seconds = float(seconds)
        self.calls: List[Dict[str, Any]] = []

    def __call__(self, url: str, headers: Dict[str, str], payload: Dict[str, Any], timeout: float):
        self.clock.advance(self.seconds)
        self.calls.append({"timeout": timeout, "payload": payload})
        return self.inner(url, headers, payload, timeout)


class StaticTransport:
    """Return fixed `(status, headers, body)` tuples in order."""

    def __init__(self, responses: List[Tuple[int, Dict[str, str], str]], *, clock: Optional[FakeClock] = None, seconds: float = 0.0) -> None:
        self.responses = list(responses)
        self.clock = clock
        self.seconds = float(seconds)
        self.calls: List[Dict[str, Any]] = []

    def __call__(self, url: str, headers: Dict[str, str], payload: Dict[str, Any], timeout: float):
        if self.clock is not None:
            self.clock.advance(self.seconds)
        self.calls.append({"timeout": timeout, "payload": payload, "headers": dict(headers)})
        return self.responses.pop(0)


def make_service(
    *,
    transport: Any = None,
    client: Any = None,
    clock: Any = None,
    logger: Optional[logging.Logger] = None,
    key: str = "present",
    bundle: Any = None,
    config: Optional[GroqConfig] = None,
    settings: Optional[AssistantSettings] = None,
    recorder: Any = None,
    limiter: Any = None,
    **settings_kwargs: Any,
) -> AssistantService:
    """Build a service wired to deterministic doubles (never touches the network)."""
    bundle = bundle or build_context(demo_rows("aarav"))
    config = config or GroqConfig(
        api_key=DUMMY_KEY if key == "present" else "",
        model="openai/gpt-oss-20b-sim",
        timeout_s=8.0,
        total_budget_s=9.0,
        max_retries=1,
    )
    if settings is None:
        settings_kwargs.setdefault("budget_seconds", 10.0)
        settings = AssistantSettings(**settings_kwargs)
    if logger is None:
        logger, capture = capture_logger()
    else:
        capture = None
    if client is None:
        transport = transport if transport is not None else ScriptedTransport([], bundle)
        sleep_fn = clock.advance if isinstance(clock, FakeClock) else (lambda _seconds: None)
        client = GroqClient(
            config,
            transport=transport,
            sleep=sleep_fn,
            clock=clock if clock is not None else time.monotonic,
        )
    service = AssistantService(
        config=config,
        settings=settings,
        client=client,
        logger=logger,
        clock=clock if clock is not None else time.monotonic,
        recorder=recorder,
        limiter=limiter,
    )
    service.bundle = bundle  # type: ignore[attr-defined]
    service.log_capture = capture  # type: ignore[attr-defined]
    service.transport = transport  # type: ignore[attr-defined]
    return service
