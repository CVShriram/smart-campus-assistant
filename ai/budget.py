"""One request, one monotonic deadline.

Why this module exists
----------------------
The service and the provider client used to keep *separate* clocks: the service
built `deadline = time.perf_counter() + budget` while `GroqClient` compared that
float against `time.monotonic()`. On Windows those are different epochs
(`QueryPerformanceCounter` vs `GetTickCount64`), so the client's `remaining`
was enormous, its per-attempt timeout fell back to `GROQ_TIMEOUT_SECONDS`, and
worst-case elapsed was 8 s + 0.2 s + 8 s ~= 16.2 s against a 10 s product budget.

The fix is structural, not a magic number: a request creates exactly one
`RequestBudget` from the one clock it trusts, and every actor derives its
remaining time from that object. The client never adds a timeout of its own; it
asks the budget for the clamped attempt timeout. `reserve_s` keeps a sliver of
the budget for response parsing/logging so the wall-clock bound holds in
practice, not just in theory.

Rules:
  * `remaining()`/`usable()` are clamped at 0 and never raise;
  * `attempt_timeout(cap)` <= min(cap, usable()) and <= 0 means "do not call";
  * an already-exhausted budget keeps its old behaviour: fail fast with
    `ProviderError("budget_exhausted")`, never a provider call.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Optional

# Left for JSON parsing, validation and log emission after the last byte.
DEFAULT_RESERVE_SECONDS = 0.1


@dataclass(frozen=True)
class RequestBudget:
    """Absolute deadline on a single clock, plus the wall-clock helpers."""

    clock: Callable[[], float]
    started_at: float
    expires_at: float
    budget_s: float
    reserve_s: float = DEFAULT_RESERVE_SECONDS

    # -- construction ------------------------------------------------------
    @classmethod
    def start(
        cls,
        budget_seconds: float,
        *,
        clock: Optional[Callable[[], float]] = None,
        reserve_s: float = DEFAULT_RESERVE_SECONDS,
        started_at: Optional[float] = None,
    ) -> "RequestBudget":
        clock = clock or time.monotonic
        started = float(clock() if started_at is None else started_at)
        budget = max(0.0, float(budget_seconds))
        return cls(
            clock=clock,
            started_at=started,
            expires_at=started + budget,
            budget_s=budget,
            reserve_s=max(0.0, float(reserve_s)),
        )

    @classmethod
    def until(
        cls,
        expires_at: float,
        *,
        clock: Optional[Callable[[], float]] = None,
        reserve_s: float = DEFAULT_RESERVE_SECONDS,
    ) -> "RequestBudget":
        """Wrap an absolute deadline expressed on `clock` (legacy float API)."""
        clock = clock or time.monotonic
        now = float(clock())
        return cls(
            clock=clock,
            started_at=now,
            expires_at=float(expires_at),
            budget_s=max(0.0, float(expires_at) - now),
            reserve_s=max(0.0, float(reserve_s)),
        )

    # -- measurements ------------------------------------------------------
    def elapsed_s(self) -> float:
        return max(0.0, float(self.clock()) - self.started_at)

    def elapsed_ms(self) -> int:
        return int(round(self.elapsed_s() * 1000.0))

    def remaining(self) -> float:
        return max(0.0, self.expires_at - float(self.clock()))

    def remaining_ms(self) -> int:
        return int(round(self.remaining() * 1000.0))

    def usable(self) -> float:
        """Remaining time minus the reserve; never negative."""
        return max(0.0, self.remaining() - self.reserve_s)

    def expired(self) -> bool:
        return self.remaining() <= 0.0

    # -- decisions ---------------------------------------------------------
    def attempt_timeout(self, max_seconds: float) -> float:
        """Clamped timeout for one blocking call: never above the budget."""
        return max(0.0, min(max(0.0, float(max_seconds)), self.usable()))

    def can_start(self, min_seconds: float) -> bool:
        return self.usable() >= max(0.0, float(min_seconds))
