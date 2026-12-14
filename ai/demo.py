"""Deterministic demo / smoke CLI (no key required).

    python -m ai.demo --ask "What should I focus on this week?"
    python -m ai.demo --ask "What should I focus on this week?" --live
    python -m ai.demo --self-check
    python -m ai.demo --eval            # same checks as ai.evals.run_evals

Default is fixture mode: no network, deterministic, labelled "offline answer".
`--live` needs GROQ_API_KEY; without it the command refuses rather than
pretending a fallback was a model call.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Optional

from .context import build_context, demo_rows
from .groq_client import GroqConfig
from .models import PROMPT_VERSION
from .prompts import prompt_metadata
from .service import AssistantService, AssistantSettings


def _service(mode: str) -> AssistantService:
    config = GroqConfig.from_env()
    settings = AssistantSettings.from_env()
    settings.mode = mode
    if mode == "live" and not config.configured:
        print("ERROR: --live requires GROQ_API_KEY in the environment.", file=sys.stderr)
        print("       Fixture mode works without a key: drop --live.", file=sys.stderr)
        raise SystemExit(2)
    return AssistantService(config=config, settings=settings)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Grounded Campus Copilot demo")
    parser.add_argument("--ask", dest="question", default=None, help="ask one question")
    parser.add_argument("--context", default="aarav", choices=["aarav", "noor", "empty"], help="fixture context")
    parser.add_argument("--live", action="store_true", help="call Groq (requires GROQ_API_KEY)")
    parser.add_argument("--self-check", action="store_true", help="run the offline evaluation suite")
    parser.add_argument("--eval", action="store_true", help="run the evaluation suite (alias of --self-check)")
    parser.add_argument("--json", action="store_true", help="print the raw API payload only")
    args = parser.parse_args(argv)

    if args.self_check or args.eval:
        from .evals.run_evals import main as run_evals_main

        return run_evals_main(["--live"] if args.live else [])

    question = args.question or "What should I focus on this week?"
    rows = demo_rows(args.context)
    bundle = build_context(rows)
    service = _service("live" if args.live else "demo")
    result = service.ask(bundle.profile.user_id, question, bundle)
    payload = result.to_api()

    if args.json:
        print(json.dumps(payload, indent=2))
        return 0

    print("=" * 72)
    print(f"prompt: {prompt_metadata(PROMPT_VERSION)}")
    print(f"provider: {service.config.safe_summary()}")
    print(f"switches: mode={service.settings.mode} force_fallback={service.settings.force_fallback}")
    print("=" * 72)
    print(f"Q: {question}")
    print(f"A [{result.label}] {result.answer_text}")
    print("-" * 72)
    print(f"mode={result.mode} reason={result.fallback_reason} latency={result.latency_ms}ms "
          f"tokens={result.tokens} cached={result.cached}")
    print("citations:")
    for citation in result.citations:
        print(f"  - {citation.type}:{citation.id} | {citation.name} | {citation.date}")
    print("cards:")
    for card in result.cards:
        print(f"  - {card.type}:{card.id} | {card.title} | {card.subtitle} | score={card.score}")
    print(f"why_you: {result.why_you}")
    print(f"metrics: {service.metrics}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
