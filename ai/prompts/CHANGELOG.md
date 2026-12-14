# Prompt changelog — campus_copilot

Every prompt change gets an entry: version, date, what changed, why, and the
evaluation result that justified it (`python -m ai.evals.run_evals`).

| Version | Date (UTC) | Change | Reason | Eval |
| --- | --- | --- | --- | --- |
| v1 | 2026-12-11 | First version: role, grounding rules, id-only citations, ISO-date-only rule, refusal contract, injection rule, strict JSON output, `why_you` block. | Implements `ARCHITECTURE.md` §4.4 / §5 (retrieval-only, no tool execution) and `ACCEPTANCE.md` §2.2 (citation shape, 0 fabricated dates/titles) + AC-C3-02 (structured element), AC-C3-03 (grounded refusal), AC-C3-07 (user scope). | 19/19 offline pipeline cases pass (scripted provider, prompt v1, 2026-12-11) and 50/50 unit tests; live model quality NOT YET RUN (no `GROQ_API_KEY`) — see `ai/README.md` §7. |

## Rules for changing the prompt

1. Copy to the next version file (`campus_copilot.v2.md`) and bump
   `PROMPT_VERSION`; never edit a version that has been demoed.
2. Keep `{{context_json}}` and `{{question}}` placeholders intact.
3. Re-run the evaluation and record the real numbers here and in `README.md`.
4. Prompt changes never change the response schema without updating
   `models.AskResult.to_api()` and `API_CONTRACTS.md` (owned by backend).
