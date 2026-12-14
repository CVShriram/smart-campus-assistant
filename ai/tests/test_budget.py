"""One request, one monotonic deadline.

Regression target (defect fixed in this task): `AssistantService` used
`time.perf_counter` while `GroqClient` compared the deadline against
`time.monotonic`. On Windows those are different epochs, so the client never saw
the turn budget and two 8 s attempts plus a retry sleep ran ~16.2 s against a
10 s product budget. The tests below pin the contract:

  * a `RequestBudget` is created once per request from the request clock;
  * every remaining-time calculation derives from that one deadline;
  * a hanging provider cannot push total elapsed past `AI_BUDGET_SECONDS`;
  * an already-exhausted budget still fails fast with `budget_exhausted`
    (no provider call, labelled fallback).
"""

from __future__ import annotations

import unittest

from ai.budget import DEFAULT_RESERVE_SECONDS, RequestBudget
from ai.evals.run_evals import ScriptedTransport
from ai.groq_client import GroqClient, GroqConfig, ProviderError
from ai.service import AssistantService, AssistantSettings
from ai.tests.helpers import (
    DUMMY_KEY,
    QUESTION,
    AdvancingTransport,
    FakeClock,
    StaticTransport,
    capture_logger,
    hanging_transport,
    make_service,
)

BUDGET_S = 10.0


class RequestBudgetTests(unittest.TestCase):
    def test_remaining_is_clamped_and_expiry_is_stable(self):
        clock = FakeClock(500.0)
        budget = RequestBudget.start(5.0, clock=clock)
        self.assertEqual(budget.remaining(), 5.0)
        self.assertFalse(budget.expired())
        clock.advance(2.0)
        self.assertAlmostEqual(budget.remaining(), 3.0, places=6)
        self.assertAlmostEqual(budget.usable(), 3.0 - DEFAULT_RESERVE_SECONDS, places=6)
        clock.advance(10.0)
        self.assertEqual(budget.remaining(), 0.0)
        self.assertEqual(budget.usable(), 0.0)
        self.assertTrue(budget.expired())
        self.assertEqual(budget.attempt_timeout(8.0), 0.0)
        self.assertFalse(budget.can_start(1.0))

    def test_attempt_timeout_never_exceeds_cap_or_remaining(self):
        clock = FakeClock(0.0)
        budget = RequestBudget.start(10.0, clock=clock)
        self.assertAlmostEqual(budget.attempt_timeout(3.0), 3.0, places=6)
        clock.advance(7.0)
        self.assertAlmostEqual(budget.attempt_timeout(8.0), 3.0 - DEFAULT_RESERVE_SECONDS, places=6)
        self.assertAlmostEqual(budget.attempt_timeout(0.5), 0.5, places=6)
        clock.advance(3.0)
        self.assertEqual(budget.attempt_timeout(8.0), 0.0)

    def test_until_wraps_an_absolute_deadline_on_the_given_clock(self):
        clock = FakeClock(1000.0)
        budget = RequestBudget.until(1004.0, clock=clock)
        self.assertAlmostEqual(budget.remaining(), 4.0, places=6)
        self.assertEqual(budget.elapsed_ms(), 0)
        clock.advance(4.0)
        self.assertTrue(budget.expired())


class SingleDeadlineTests(unittest.TestCase):
    def _client(self, transport, clock, *, clock_offset_s: float = 0.0):
        config = GroqConfig(
            api_key=DUMMY_KEY,
            model="openai/gpt-oss-20b-sim",
            timeout_s=8.0,
            total_budget_s=9.0,
            max_retries=1,
        )
        # clock_offset_s != 0 is the old defect: a client clock whose epoch
        # differs from the service clock. It must not matter any more.
        client_clock = clock.offset(clock_offset_s) if clock_offset_s else clock
        return GroqClient(config, transport=transport, sleep=clock.advance, clock=client_clock), config

    def _service(self, client, config, clock, *, budget_s=BUDGET_S, limiter=None):
        logger, capture = capture_logger()
        settings = AssistantSettings(budget_seconds=budget_s, rate_limit=20)
        service = AssistantService(
            config=config,
            settings=settings,
            client=client,
            clock=clock,
            logger=logger,
            limiter=limiter,
        )
        service.bundle = service_bundle = make_service().bundle  # type: ignore[attr-defined]
        self.bundle = service_bundle
        return service, capture

    def test_hanging_provider_cannot_exceed_the_product_budget(self):
        """Worst case: every attempt blocks for its full timeout (was ~16.2 s)."""
        clock = FakeClock(1000.0)
        transport = hanging_transport(clock)
        client, config = self._client(transport, clock, clock_offset_s=1_000_000.0)
        service, _capture = self._service(client, config, clock)

        started = clock.now
        result = service.ask(self.bundle.profile.user_id, QUESTION, self.bundle)
        elapsed = clock.now - started

        self.assertEqual(result.mode, "fallback")
        self.assertEqual(result.fallback_reason, "timeout")
        self.assertLessEqual(elapsed, BUDGET_S, f"elapsed {elapsed}s exceeded budget {BUDGET_S}s")
        self.assertLessEqual(sum(call["timeout"] for call in transport.calls), BUDGET_S)
        self.assertGreaterEqual(len(transport.calls), 1)
        # the budget must actually be used, not ignored in the other direction
        self.assertGreater(elapsed, BUDGET_S - 2.0)

    def test_clock_epoch_mismatch_is_irrelevant_once_the_budget_is_shared(self):
        """The client must obey the deadline even if its own clock is offset."""
        clock = FakeClock(42.0)
        transport = hanging_transport(clock)
        client, _config = self._client(transport, clock, clock_offset_s=-5_000_000.0)
        budget = RequestBudget.start(3.0, clock=clock)
        with self.assertRaises(ProviderError) as ctx:
            client.complete([{"role": "user", "content": "hi"}], deadline=budget)
        self.assertIn(ctx.exception.kind, ("timeout", "budget_exhausted"))
        self.assertLessEqual(clock.now - 42.0, 3.0)

    def test_already_exhausted_budget_skips_provider_and_labels_fallback(self):
        clock = FakeClock(2000.0)

        class SlowLimiter:
            """Consumes more than the whole budget before the provider call."""

            def check(self, user_id: str):
                clock.advance(BUDGET_S + 1.0)
                return True, 0.0

        transport = hanging_transport(clock)
        client, config = self._client(transport, clock)
        service, _capture = self._service(client, config, clock, limiter=SlowLimiter())

        result = service.ask(self.bundle.profile.user_id, QUESTION, self.bundle)
        self.assertEqual(result.mode, "fallback")
        self.assertEqual(result.fallback_reason, "budget_exhausted")
        self.assertEqual(transport.calls, [])

    def test_strict_retry_is_skipped_when_the_budget_is_gone(self):
        """A slow invalid answer must not buy a second call it cannot afford."""
        clock = FakeClock(3000.0)
        scripted = ScriptedTransport(["invalid_json", "invalid_json"], make_service().bundle)
        transport = AdvancingTransport(scripted, clock, seconds=8.4)
        client, config = self._client(transport, clock)
        service, _capture = self._service(client, config, clock)

        started = clock.now
        result = service.ask(self.bundle.profile.user_id, QUESTION, self.bundle)

        self.assertEqual(result.mode, "fallback")
        self.assertEqual(result.fallback_reason, "invalid_output")
        self.assertEqual(len(transport.calls), 1)
        self.assertLessEqual(clock.now - started, BUDGET_S)

    def test_slow_but_valid_answer_is_still_live_and_inside_budget(self):
        clock = FakeClock(4000.0)
        scripted = ScriptedTransport(["good"], make_service().bundle)
        transport = AdvancingTransport(scripted, clock, seconds=1.5)
        client, config = self._client(transport, clock)
        service, _capture = self._service(client, config, clock)

        started = clock.now
        result = service.ask(self.bundle.profile.user_id, QUESTION, self.bundle)
        self.assertEqual(result.mode, "live")
        self.assertLessEqual(clock.now - started, BUDGET_S)
        self.assertGreaterEqual(len(result.citations), 2)

    def test_direct_client_call_without_deadline_uses_its_own_budget(self):
        """Backwards compatibility: a float deadline still means 'absolute on the client clock'."""
        imports = StaticTransport([(200, {}, "{}")])
        config = GroqConfig(api_key=DUMMY_KEY, model="sim", timeout_s=1.0, total_budget_s=1.0)
        client = GroqClient(config, transport=imports)
        with self.assertRaises(ProviderError) as ctx:
            client.complete([{"role": "user", "content": "hi"}], deadline=-1.0)
        self.assertEqual(ctx.exception.kind, "budget_exhausted")
        self.assertEqual(imports.calls, [])


if __name__ == "__main__":
    unittest.main()
