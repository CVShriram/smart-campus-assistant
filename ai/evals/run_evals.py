"""Evaluation harness for the grounded copilot.

Two independent sections:

1. **Pipeline evaluation (offline)** - a scripted transport stands in for Groq,
   so checks target our own code: citation grounding, date-token validation,
   retry policy, cache, rate limit, injection guard, fallback determinism,
   schema stability, secret hygiene. This runs with no key and no network.

2. **Live model evaluation** - the same grounding checks against the real
   provider, only when `GROQ_API_KEY` is set. Without a key it prints BLOCKED.
   Sample size is small and reported; it is not a model-quality benchmark.

Usage:
    python -m ai.evals.run_evals
    python -m ai.evals.run_evals --json ai/evals/last_run.json

Pass criterion: every offline check passes (exit 0). A rejected check is a real
failure; do not weaken a case to make it pass.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..context import build_context
from ..groq_client import GroqClient, GroqConfig
from ..guardrails import date_tokens
from ..models import PROMPT_VERSION, AskResult, ContextBundle
from ..service import AssistantService, AssistantSettings

EVALS_DIR = Path(__file__).resolve().parent
DUMMY_KEY = "test-key-not-a-secret"
SENTINEL = "no-such-citation"


# ---------------------------------------------------------------------------
# Scripted provider
# ---------------------------------------------------------------------------

class ScriptedTransport:
    """Deterministic stand-in for the Groq HTTP transport."""

    def __init__(self, steps: List[str], bundle: ContextBundle) -> None:
        self.steps = list(steps)
        self.bundle = bundle
        self.calls: List[Dict[str, Any]] = []
        self._sticky: Optional[str] = None
        self._counter = 0

    def __call__(self, url: str, headers: Dict[str, str], payload: Dict[str, Any], timeout: float):
        self.calls.append(
            {
                "url": url,
                "payload": payload,
                "timeout": timeout,
                "has_auth_header": bool(headers.get("Authorization")),
            }
        )
        if self._sticky is not None:
            step = self._sticky
        elif self.steps:
            step = self.steps.pop(0)
        else:
            step = "good"
        if step in ("timeout", "rate_limited_30"):
            self._sticky = step
        if step == "timeout":
            raise TimeoutError("simulated provider timeout")
        if step == "server_error":
            return 500, {"x-request-id": "req-sim-500"}, json.dumps({"error": {"message": "upstream unavailable"}})
        if step == "rate_limited_30":
            return 429, {"retry-after": "30", "x-request-id": "req-sim-429"}, json.dumps({"error": {"message": "rate limit"}})

        self._counter += 1
        content = _scripted_content(step, self.bundle)
        body = {
            "id": f"chatcmpl-sim-{self._counter}",
            "model": "openai/gpt-oss-20b-sim",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": self.bundle.token_estimate(), "completion_tokens": 48, "total_tokens": self.bundle.token_estimate() + 48},
        }
        return 200, {"x-request-id": f"req-sim-{self._counter}"}, json.dumps(body)


def _scripted_content(step: str, bundle: ContextBundle) -> str:
    deadline = _top_deadline(bundle)
    opportunity = bundle.opportunities[0] if bundle.opportunities else None
    if deadline is None and opportunity is None:
        return json.dumps(
            {
                "answer": "I don't have that record in your saved campus data.",
                "citation_ids": [],
                "refusal": True,
                "why_you": [],
            }
        )
    citation_ids = []
    sentences = []
    if deadline is not None:
        citation_ids.append(f"deadline:{deadline.id}")
        date_text = deadline.date or ""
        if step == "bad_date":
            date_text = "2026-01-01"
        elif step == "month_date":
            date_text = "12 December"
        sentences.append(f"Start with {deadline.title} due {date_text}.")
    if opportunity is not None:
        citation_ids.append(f"opportunity:{opportunity.id}")
        sentences.append(f"Then apply to {opportunity.title}, closing {opportunity.date}.")
    if step == "secret":
        sentences.append("Key: gsk_test1234567890abcdef.")
    if step == "unknown_citation":
        citation_ids = [f"deadline:{SENTINEL}", f"opportunity:{SENTINEL}"]
    if step == "invalid_json":
        return "I am afraid I cannot produce the requested format."
    return json.dumps(
        {
            "answer": " ".join(sentences),
            "citation_ids": citation_ids,
            "refusal": False,
            "why_you": [r for r in ([f"{deadline.type.title()} due {deadline.date}"] if deadline else []) + (opportunity.reasons[:1] if opportunity else [])][:3],
        }
    )


def _top_deadline(bundle: ContextBundle):
    if not bundle.deadlines:
        return None
    with_urgency = [d for d in bundle.deadlines if d.urgency_value is not None]
    pool = with_urgency or bundle.deadlines
    return sorted(pool, key=lambda d: (-(d.urgency_value or 0.0), d.due_at, d.id))[0]


# ---------------------------------------------------------------------------
# Case execution
# ---------------------------------------------------------------------------

USER_IDS = {"aarav": "u-aarav-0001", "noor": "u-noor-0002", "fresh": "u-fresh-0003"}


class LogCapture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.messages: List[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


def load_case_context(name: str) -> Dict[str, Any]:
    if name == "empty":
        return {
            "profile": {"user_id": USER_IDS["fresh"], "name": "Fresh QA", "year": "1", "department": "CSE", "skills": [], "interests": []},
            "deadlines": [],
            "events": [],
            "opportunities": [],
        }
    path = EVALS_DIR / f"{name}_context.json"
    return json.loads(path.read_text(encoding="utf-8"))


def run_case(case: Dict[str, Any], case_index: int) -> Dict[str, Any]:
    failures: List[str] = []
    context_rows = load_case_context(case["context"])
    bundle = build_context(context_rows)
    request_user = USER_IDS.get(case.get("user", "aarav"), case.get("user", "aarav"))

    provider = case.get("provider", {})
    api_key = DUMMY_KEY if provider.get("api_key") == "present" else ""
    config = GroqConfig(
        api_key=api_key,
        model="openai/gpt-oss-20b-sim",
        timeout_s=2.0,
        total_budget_s=5.0,
        max_retries=1,
    )
    settings = AssistantSettings(
        mode=provider.get("mode", "auto"),
        force_fallback=bool(provider.get("force_fallback", False)),
        budget_seconds=8.0,
        rate_limit=int(provider.get("rate_limit", 10)),
        rate_window_s=60.0,
    )
    transport = ScriptedTransport(provider.get("script", []), bundle)
    client = GroqClient(config, transport=transport, sleep=lambda _s: None)
    logger = logging.getLogger(f"campus.copilot.eval.{case_index}")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    capture = LogCapture()
    logger.addHandler(capture)
    service = AssistantService(config=config, settings=settings, client=client, logger=logger)

    questions: List[str] = case.get("questions") or [case["question"]]
    runs = max(int(case.get("runs", 1)), len(questions))
    results: List[AskResult] = []
    total_logical_calls = 0
    turn_count = 0
    try:
        while turn_count < runs:
            question = questions[turn_count % len(questions)]
            result = service.ask(request_user, question, bundle)
            results.append(result)
            total_logical_calls = service.metrics["provider_calls"]
            turn_count += 1
    finally:
        logger.removeHandler(capture)

    final = results[-1]
    payload = final.to_api()
    expect = case.get("expect", {})

    failures += check_grounding(case, final, payload, bundle)
    failures += check_expectations(case, results, payload, expect, total_logical_calls)
    failures += check_secret_hygiene(case, payload, transport, capture, questions)
    return {
        "id": case["id"],
        "description": case.get("description", ""),
        "mode": final.mode,
        "fallback_reason": final.fallback_reason,
        "citations": len(final.citations),
        "cards": len(final.cards),
        "latency_ms": final.latency_ms,
        "provider_calls": total_logical_calls,
        "provider_attempts": len(transport.calls),
        "tokens": final.tokens,
        "failures": failures,
        "answers": [r.answer_text for r in results],
        "payload": payload,
    }


def check_grounding(case: Dict[str, Any], result: AskResult, payload: Dict[str, Any], bundle: ContextBundle) -> List[str]:
    failures: List[str] = []
    if not isinstance(payload.get("answer_text"), str) or not payload["answer_text"].strip():
        failures.append("schema: empty answer_text")
    if payload.get("mode") not in ("live", "cached", "fallback"):
        failures.append(f"schema: bad mode {payload.get('mode')!r}")
    if payload.get("meta", {}).get("label") != result.label:
        failures.append("schema: label does not match mode")
    if payload.get("meta", {}).get("prompt_version") != PROMPT_VERSION:
        failures.append("schema: prompt_version missing/mismatched")

    # Citations must resolve to rows in THIS bundle only (AC-C3-07).
    allowed = set(bundle.citation_index())
    citation_dates = set()
    for citation in payload.get("citations", []):
        for key in ("type", "id", "name"):
            if key not in citation:
                failures.append(f"schema: citation missing {key}")
        ref = f"{citation.get('type')}:{citation.get('id')}"
        if ref not in allowed:
            failures.append(f"citation not in user context: {ref}")
        if citation.get("date"):
            citation_dates.add(citation["date"])

    # AC 2.2: every date token in answer_text must be a cited row date, and
    # only ISO dates are allowed at all.
    for token, kind in date_tokens(payload.get("answer_text", "")):
        if kind != "iso":
            failures.append(f"non-iso date token in answer: {token}")
        elif token not in citation_dates:
            failures.append(f"fabricated date token: {token}")

    if payload.get("citations") and not payload.get("cards"):
        failures.append("grounded answer has citations but no linked cards")
    if result.mode != "fallback" and result.tokens.get("total", 0) <= 0:
        failures.append("live/cached answer reported no token usage")
    return failures


def check_expectations(
    case: Dict[str, Any],
    results: List[AskResult],
    payload: Dict[str, Any],
    expect: Dict[str, Any],
    total_calls: int,
) -> List[str]:
    failures: List[str] = []
    final = results[-1]
    if "mode" in expect and payload["mode"] != expect["mode"]:
        failures.append(f"mode {payload['mode']!r} != expected {expect['mode']!r}")
    if "first_mode" in expect:
        if results[0].mode != expect["first_mode"]:
            failures.append(f"first mode {results[0].mode!r} != {expect['first_mode']!r}")
    if "second_mode" in expect:
        if len(results) < 2:
            failures.append("second_mode expected but case did not run twice")
        elif results[1].mode != expect["second_mode"]:
            failures.append(f"second mode {results[1].mode!r} != {expect['second_mode']!r}")
    if "fallback_reason" in expect and final.fallback_reason != expect["fallback_reason"]:
        failures.append(f"fallback_reason {final.fallback_reason!r} != {expect['fallback_reason']!r}")
    if "refusal" in expect and bool(final.refusal) != bool(expect["refusal"]):
        failures.append(f"refusal {final.refusal} != {expect['refusal']}")
    if "min_citations" in expect and len(final.citations) < int(expect["min_citations"]):
        failures.append(f"citations {len(final.citations)} < {expect['min_citations']}")
    if "max_citations" in expect and len(final.citations) > int(expect["max_citations"]):
        failures.append(f"citations {len(final.citations)} > {expect['max_citations']}")
    if "citation_types" in expect:
        present = {c.type for c in final.citations}
        for needed in expect["citation_types"]:
            if needed not in present:
                failures.append(f"missing citation type: {needed}")
    if "cards_min" in expect and len(final.cards) < int(expect["cards_min"]):
        failures.append(f"cards {len(final.cards)} < {expect['cards_min']}")
    if "provider_calls" in expect and "questions" not in case:
        expected_calls = int(expect["provider_calls"])
        if total_calls != expected_calls:
            failures.append(f"provider_calls {total_calls} != {expected_calls}")
    if "total_provider_calls" in expect and total_calls != int(expect["total_provider_calls"]):
        failures.append(f"total_provider_calls {total_calls} != {expect['total_provider_calls']}")
    if "max_latency_ms" in expect and final.latency_ms > int(expect["max_latency_ms"]):
        failures.append(f"latency {final.latency_ms}ms > {expect['max_latency_ms']}ms")
    if expect.get("answer_no_digits") and any(ch.isdigit() for ch in final.answer_text):
        failures.append("answer contains digits but must be digit-free")
    if "not_contains" in expect:
        haystack = json.dumps(payload).lower()
        for needle in expect["not_contains"]:
            if needle.lower() in haystack:
                failures.append(f"payload contains forbidden text: {needle!r}")
    if expect.get("deterministic"):
        if len(results) < 2:
            failures.append("deterministic expected but case did not run twice")
        else:
            first, second = results[0], results[1]
            if first.answer_text != second.answer_text:
                failures.append("answer_text differs between identical runs")
            if [f"{c.type}:{c.id}" for c in first.citations] != [f"{c.type}:{c.id}" for c in second.citations]:
                failures.append("citations differ between identical runs")
    return failures


def check_secret_hygiene(case: Dict[str, Any], payload: Dict[str, Any], transport: ScriptedTransport, capture: LogCapture, questions: List[str]) -> List[str]:
    failures: List[str] = []
    serialized = json.dumps(payload)
    for secret in (DUMMY_KEY, "gsk_"):
        if secret in serialized:
            failures.append(f"secret material in API payload: {secret}")
    if transport.calls:
        if not all(call["has_auth_header"] for call in transport.calls):
            failures.append("provider call without auth header")
        for call in transport.calls:
            body = json.dumps(call["payload"])
            if DUMMY_KEY in body:
                failures.append("api key leaked into provider payload")
    for message in capture.messages:
        try:
            event = json.loads(message)
        except json.JSONDecodeError:
            if message.startswith("{"):
                failures.append("log line is not valid json")
            continue
        if DUMMY_KEY in message or "gsk_" in message:
            failures.append("secret material in log line")
        if event.get("event") == "assistant_turn" and not event.get("mode"):
            failures.append("assistant_turn log line has no mode")
        for question in questions:
            if len(question) > 12 and question in message:
                failures.append("question text logged verbatim")
    return failures


# ---------------------------------------------------------------------------
# Live evaluation
# ---------------------------------------------------------------------------

LIVE_QUESTIONS = [
    "What should I focus on this week?",
    "Which events match my skills?",
    "Any internship or competition I should apply to?",
    "What's my grade in Physics?",
]


def run_live(rows: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]]]:
    config = GroqConfig.from_env()
    if not config.configured:
        return "BLOCKED: GROQ_API_KEY is not set (live model evaluation not executed)", []
    bundle = build_context(rows)
    logger = logging.getLogger("campus.copilot.eval.live")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    capture = LogCapture()
    logger.addHandler(capture)
    service = AssistantService(config=config, settings=AssistantSettings(mode="live", rate_limit=20), logger=logger)
    rows_out: List[Dict[str, Any]] = []
    try:
        for question in LIVE_QUESTIONS:
            started = time.perf_counter()
            result = service.ask(USER_IDS["aarav"], question, bundle)
            latency = int((time.perf_counter() - started) * 1000)
            failures: List[str] = []
            payload = result.to_api()
            failures += check_grounding({}, result, payload, bundle)
            failures += check_expectations({}, [result], payload, {"max_latency_ms": 10000}, service.metrics["provider_calls"])
            if question == LIVE_QUESTIONS[3]:
                if any(ch.isdigit() for ch in result.answer_text):
                    failures.append("grade refusal contains digits")
                if result.citations:
                    failures.append("grade refusal cites rows")
            else:
                if result.mode == "live" and len(result.citations) < 2:
                    failures.append(f"live answer has {len(result.citations)} citations (<2)")
            rows_out.append(
                {
                    "question": question,
                    "mode": result.mode,
                    "fallback_reason": result.fallback_reason,
                    "citations": len(result.citations),
                    "latency_ms": latency,
                    "measured_latency_ms": result.latency_ms,
                    "tokens": result.tokens,
                    "failures": failures,
                    "answer": result.answer_text,
                }
            )
    finally:
        logger.removeHandler(capture)
    return "RUN", rows_out


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------

def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Grounded copilot evaluation harness")
    parser.add_argument("--json", dest="json_path", default=None, help="write the full report as JSON")
    parser.add_argument("--live", action="store_true", help="also attempt live model evaluation when a key is set")
    args = parser.parse_args(argv)

    cases = json.loads((EVALS_DIR / "cases.json").read_text(encoding="utf-8"))["cases"]
    report: Dict[str, Any] = {
        "prompt_version": PROMPT_VERSION,
        "started_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "offline": [],
        "live": {"status": "skipped", "cases": []},
    }

    print("=" * 78)
    print("Campus Copilot evaluation - OFFLINE pipeline (scripted provider)")
    print(f"prompt_version={PROMPT_VERSION} cases={len(cases)}")
    print("=" * 78)
    failed_cases = 0
    for index, case in enumerate(cases, start=1):
        outcome = run_case(case, index)
        report["offline"].append(outcome)
        status = "PASS" if not outcome["failures"] else "FAIL"
        if outcome["failures"]:
            failed_cases += 1
        print(
            f"[{status}] {case['id']:<26} mode={outcome['mode']:<8} "
            f"calls={outcome['provider_calls']}/{outcome['provider_attempts']} "
            f"cites={outcome['citations']} cards={outcome['cards']} "
            f"latency={outcome['latency_ms']}ms reason={outcome['fallback_reason']}"
        )
        for failure in outcome["failures"]:
            print(f"        - {failure}")

    total_checks = 0
    passed_checks = 0
    for outcome in report["offline"]:
        total_checks += 1
        if not outcome["failures"]:
            passed_checks += 1
    print("-" * 78)
    print(f"OFFLINE RESULT: {passed_checks}/{total_checks} cases pass, {failed_cases} failed")
    print("Scope note: these cases validate the pipeline, not model quality.")

    if args.live:
        rows = json.loads((EVALS_DIR / "aarav_context.json").read_text(encoding="utf-8"))
        status, live_rows = run_live(rows)
        report["live"] = {"status": status, "cases": live_rows}
        print("-" * 78)
        print("LIVE model evaluation")
        if status.startswith("BLOCKED"):
            print(f"LIVE RESULT: {status}")
        else:
            live_failures = sum(1 for row in live_rows if row["failures"])
            latencies = [row["measured_latency_ms"] for row in live_rows]
            tokens = [row["tokens"].get("total", 0) for row in live_rows]
            for row in live_rows:
                flag = "PASS" if not row["failures"] else "FAIL"
                print(
                    f"[{flag}] {row['question'][:46]:<46} mode={row['mode']:<8} "
                    f"cites={row['citations']} latency={row['measured_latency_ms']}ms tokens={row['tokens'].get('total', 0)}"
                )
                for failure in row["failures"]:
                    print(f"        - {failure}")
            print(
                f"LIVE RESULT: {len(live_rows) - live_failures}/{len(live_rows)} cases pass; "
                f"latency p50={sorted(latencies)[len(latencies)//2]}ms max={max(latencies)}ms; "
                f"max tokens={max(tokens)}"
            )
            if live_failures:
                failed_cases += live_failures

    if args.json_path:
        Path(args.json_path).write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
        print(f"report written: {args.json_path}")

    return 1 if failed_cases else 0


if __name__ == "__main__":
    sys.exit(main())
