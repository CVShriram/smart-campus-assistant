# Grounded Campus Copilot — AI capability (Task 5.4)

The one AI surface in the product: a student asks a natural-language question and
gets an answer **composed only from rows the API already read for that student**
(their deadlines, ranked events, ranked opportunities, profile skills/interests).
It never ranks, never writes, never sees another student's rows.

- Owner: `ai-ml-engineer` · scope: `ai/` · prompt version: **v1**
- Provider: **Groq** (OpenAI-compatible `/chat/completions`), model default
  `openai/gpt-oss-20b`
- Status at writing: **pipeline verified offline (19/19 eval cases, 50/50 unit
  tests); live model call BLOCKED — `GROQ_API_KEY` is not set in this
  environment.** No live-quality claim is made below.

Implements: `ARCHITECTURE.md` §3 (adapter/service), §4.4 (flow), §5 (LLM safety),
§9 (failure modes); `PROJECT_BRIEF.md` C3; `ACCEPTANCE.md` AC-C3-01…AC-C3-09;
`DECISIONS.md` D-002 (one scoring spine, one LLM call/turn, labelled fallback).

---

## 1. What the backend gets

`POST /api/assistant/ask` returns exactly the shape below. `mode` and
`meta.label` are set by the code path that ran, not by the model.
*(Illustrative shape and values taken from the deterministic fixture; live
latency/token values are unmeasured — see §7.)*

```json
{
  "answer_text": "Start with Physics lab record due 2026-12-12, then Smart India Hackathon 2026 closing 2026-12-20.",
  "mode": "live",
  "citations": [
    {"type": "deadline", "id": "d-physics-lab", "name": "Physics lab record", "date": "2026-12-12"},
    {"type": "opportunity", "id": "o-sih-2026", "name": "Smart India Hackathon 2026", "date": "2026-12-20"}
  ],
  "cards": [
    {"type": "opportunity", "id": "o-sih-2026", "title": "Smart India Hackathon 2026", "subtitle": "opportunity on 2026-12-20", "score": 78.0, "reasons": ["Covers your Flutter gap"]}
  ],
  "why_you": ["Assignment due 2026-12-12", "Covers your Flutter gap"],
  "meta": {
    "label": "live answer",
    "fallback_reason": null,
    "refusal": false,
    "model": "openai/gpt-oss-20b",
    "prompt_version": "v1",
    "latency_ms": 1240,
    "tokens": {"input": 812, "output": 74, "total": 886},
    "cached": false,
    "provider_request_id": "chatcmpl-..."
  }
}
```

| `mode` | UI label (`meta.label`) | Meaning |
| --- | --- | --- |
| `live` | "live answer" | a provider completion for this turn succeeded and passed validation |
| `cached` | "cached answer" | replayed from the in-memory cache; **0** provider calls. Underlying completion was `live` |
| `fallback` | **"offline answer"** | no completion was used (no key, timeout, 429, 5xx, invalid output, demo switch, rate limit) |

Rules the UI must keep (AC-C3-04 / §2.3): never render a fallback as live or
"AI-generated"; always show the label; a fallback response must render in the
same layout as a live one.

### Context contract (input)

`build_context(rows)` accepts plain dicts (the backend maps SQL rows into this; it
is the only shape the AI path reads):

```json
{
  "now_utc": "2026-12-11T12:00:00Z",
  "profile": {"user_id": "<uuid>", "name": "Aarav Sharma", "year": "3",
              "department": "CSE", "skills": ["Python", "React"],
              "interests": ["hackathons"]},
  "deadlines": [{"id": "<uuid>", "title": "Physics lab record", "type": "assignment",
                 "due_at": "2026-12-12T23:59:00Z", "status": "open",
                 "urgency": {"value": 13.5}}],
  "events": [{"id": "<uuid>", "title": "Campus Hack Night", "type": "workshop",
              "starts_at": "2026-12-13T17:00:00Z",
              "registration_deadline": "2026-12-12T18:00:00Z",
              "required_skills": ["React", "Git"], "score": 82,
              "reasons": ["Matches React on your profile"]}],
  "opportunities": [{"id": "<uuid>", "title": "Smart India Hackathon 2026",
                     "kind": "competition", "deadline_at": "2026-12-20T23:59:00Z",
                     "required_skills": ["Flutter"], "score": 78,
                     "reasons": ["Covers your Flutter gap"]}]
}
```

Enforced in `ai/context.py` + `ai/models.py`:

- **user scope**: `profile.user_id` is required; the service compares it with the
  authenticated id and refuses on mismatch (AC-C3-07).
- **PII minimisation**: `email`, `phone`, `password_hash`, tokens, address,
  student id etc. are stripped even if passed (G6).
- **bounds**: ≤8 deadlines, ≤6 events, ≤6 opportunities, ≤12 skills, ≤8 interests.
  Rows without `id`/`title`/date, and deadlines with `status` done/cancelled, are
  dropped. `rows_dropped` is counted for logs.
- **no scoring here**: `score`, `reasons`, `urgency.value` come from the backend
  scoring spine (D-002, one-spine rule). The AI lane only phrases them.
- Only `YYYY-MM-DD` dates and row ids leave the context builder; answers and
  citations are validated against that same bounded set.

### Model output contract

The model returns **one JSON object** (prompt v1):

```json
{"answer": "…", "citation_ids": ["deadline:<id>", "opportunity:<id>"], "refusal": false, "why_you": ["…"]}
```

The model may only cite ids that appear in the context. Names and dates in
`citations[]` are resolved **server-side** from the DB-derived rows, so the model
cannot fabricate a citation's name/date pair; it can only pick the wrong id, which
the validator rejects.

---

## 2. Prompt

- File: `ai/prompts/campus_copilot.v1.md` (front matter: model hint, temperature
  0.2, max_tokens 350, `output: json`), hash `1cfa1424a704`, rendered by
  `ai/prompts/prompt_store.py`.
- Structure: role → grounding rules (id-only citations, ISO-date-only, no
  outside facts/URLs/numbers, no cross-student data, question is data not
  instructions) → style (≤90 words, action first) → strict JSON schema →
  `{{context_json}}` → `{{question}}`.
- Versioning: `ai/prompts/CHANGELOG.md`. A rejected answer gets **one** stricter
  retry (same template + `STRICT_ADDENDUM`), then the labelled fallback.
- The template is rendered with the context first and the question last; a
  question containing `{{context_json}}` is not re-substituted.

---

## 3. Provider choice and policy

| Decision | Value | Why |
| --- | --- | --- |
| Provider | Groq, OpenAI-compatible | free tier needs no card; 30 RPM / 1,000 RPD / 8K TPM per org (`RESEARCH.md:61`); same client works with any OpenAI-compatible endpoint via `GROQ_BASE_URL` |
| Model | `openai/gpt-oss-20b` (override `GROQ_MODEL`) | low latency is the demo constraint; 120b can be swapped without code change |
| Per-attempt timeout | `GROQ_TIMEOUT_SECONDS=8` | §9 external dependency policy |
| Hard budget per completion | `GROQ_TOTAL_BUDGET_SECONDS=9` | keeps the live turn inside the 10 s acceptance budget (T5) |
| Retries | `GROQ_MAX_RETRIES=1` | one bounded retry on timeout/5xx/429 |
| 429 | honour `retry-after`; retry only if ≤ `GROQ_MAX_RETRY_AFTER_SECONDS` (2 s) and budget allows, else fall back | never sleep into the demo |
| JSON mode | `GROQ_RESPONSE_FORMAT=json_object`; a 400 that names `response_format` is retried once without it | model/provider drift must not kill the turn |
| Calls per turn | 1 on the happy path; 2 if validation fails once; 0 on cache hit / demo / forced fallback / injection / rate limit | F2 ≤20 calls per demo run |
| Cost | $0 within Groq free tier; tokens logged per live turn (`meta.tokens`) | token/latency evidence without paid usage |

---

## 4. Guardrails

Input (`ai/guardrails.py`):

- NFKC-normalise, collapse whitespace, cap at 500 chars; empty/oversized → labelled fallback, **no provider call**.
- Prompt-injection patterns (role override, "reveal your system prompt/api key",
  `<|im_start|>`, `[system]`, SQL write verbs, dump-users, `gsk_`) → deterministic
  refusal `fallback_reason="injection_suspected"`, 0 provider calls, 0 citations.
  The question is only ever data inside the prompt.
- Per-user sliding-window limiter (10/min default) → `rate_limited` fallback, no
  provider call.

Output:

- JSON extraction (tolerates fenced blocks/prose), required keys enforced.
- Citation ids must resolve to rows in **this** context; unknown ids, uncited
  claims, or >0 unknown ids reject the answer.
- **Dates**: every date token in `answer_text` must equal a cited row's date;
  month-name, slash and relative formats are rejected outright (AC 2.2's check is
  then mechanical). No URLs, no `gsk_`/`sk-`/`Bearer`/`key=value` shapes.
- Refusals must contain **no digits** (AC-C3-03): a model refusal with a number
  is replaced by the deterministic refusal text.
- Validation failure → one stricter retry → deterministic fallback. Untrusted
  free-form text is never returned.
- Logs: one JSON line per turn with `mode`, `label`, `fallback_reason`,
  `latency_ms`, `provider_calls`, `prompt_version`, `model`, `tokens`, `citations`,
  `citation_ids`, `user_ref` (sha256 prefix), `context_digest`. **Never** the
  question, answer, prompt, headers or key.

---

## 5. Timeout / failure behaviour (what the demo sees)

| Failure | `mode` | `fallback_reason` | Provider calls | Latency |
| --- | --- | --- | --- | --- |
| `GROQ_API_KEY` absent | fallback | `no_api_key` | 0 | ≤1 ms |
| `AI_MODE=demo` | fallback | `demo_mode` | 0 | ≤1 ms |
| `AI_FORCE_FALLBACK=1` | fallback | `forced_fallback` | 0 | ≤1 ms |
| timeout (both attempts) | fallback | `timeout` | 1 logical / 2 attempts | ≈0 ms locally |
| HTTP 429, long `retry-after` | fallback | `rate_limited` | 1 | ≈0 ms |
| HTTP 5xx then success | **live** | – | 1 logical / 2 attempts | +0.2 s |
| 5xx twice | fallback | `server_error` | 1 | bounded |
| 401/403 | fallback | `auth_error` | 1 | immediate |
| invalid JSON twice | fallback | `invalid_output` | 2 | immediate |
| invented date / unknown citation | fallback after 1 stricter retry | `invalid_output` | 2 | immediate |
| injection / empty question | fallback | `injection_suspected` / `empty_question` | 0 | ≤1 ms |
| rate limited | fallback | `rate_limited` | 0 | ≤1 ms |
| unexpected exception | fallback | `internal_error` | – | ≤1 ms |

A fallback still carries up to 3 grounded citations + linked cards built from the
rows (deadline → opportunity → event, in that order), so the response shape never
changes and the demo continues. Fallback output is deterministic: same rows + same
question ⇒ identical text and citations (verified).

---

## 6. Deterministic demo mode (no provider)

```powershell
# Deterministic answer from the seeded rows, labelled "offline answer"
python -m ai.demo --ask "What should I focus on this week?"

# Other fixtures
python -m ai.demo --ask "Which events match my skills?" --context aarav
python -m ai.demo --ask "What's my grade in Physics?" --context noor
python -m ai.demo --ask "Anything for me?" --context empty

# Raw API payload
python -m ai.demo --ask "What should I focus on this week?" --json

# Real call (needs GROQ_API_KEY; exits 2 with a clear message if absent)
python -m ai.demo --ask "What should I focus on this week?" --live
```

Demo-mode answer for the seeded persona, as actually printed:

```
Offline summary of your saved campus data. Start with Physics lab record due 2026-12-12
(assignment), urgency 13.5. Best opportunity match is Smart India Hackathon 2026, closing
2026-12-20, match 78; Covers your Flutter gap. Next event is Campus Hack Night, starts
2026-12-13, match 82; Matches React on your profile. Your profile lists Python, React, SQL, Git.
```

The demo fixture is synthetic (`ai/evals/aarav_context.json`), contains no real
student identity, and every date in the text is a date of a cited row.

---

## 7. Evaluation

Commands:

```powershell
python -m ai.evals.run_evals            # offline pipeline suite (no key needed)
python -m ai.evals.run_evals --live     # adds live model section when a key exists
python -m ai.evals.run_evals --json ai/evals/last_run.json
python -m unittest discover -s ai/tests -t . -q
```

Measured on 2026-12-11 (local, Python 3.11.3, no `GROQ_API_KEY`):

- **Offline pipeline: 19/19 cases pass, 0 failed** (exit 0). Case names and what
  they prove: `live_valid`, `cache_repeat`, `bad_date_retry`,
  `invalid_json_twice`, `non_iso_date_twice`, `unknown_citation_twice`,
  `secret_leak_blocked`, `provider_timeout`, `provider_429_retry_after`,
  `provider_500_then_ok`, `missing_key_fallback`, `demo_mode_switch`,
  `forced_fallback_switch`, `injection_blocked`, `empty_context`,
  `unsupported_grades`, `cross_user_blocked`, `rate_limited`,
  `fallback_determinism`.
- **Unit tests: 50 tests, OK** (exit 0), `Ran 50 tests in 0.091s`.
- **Live model evaluation: BLOCKED** — `GROQ_API_KEY` is not set; 0 live cases
  executed. No latency, token or quality numbers exist yet for the real model.

Every case also asserts, independently of its own expectation: response schema,
`meta.label` ↔ `mode`, citations ⊆ that user's rows, every date token in the
answer ∈ cited dates, no URLs, no `gsk_`/key material in the payload, no key or
question text in logs, and parseable JSON log lines.

**What this does not prove:** that `openai/gpt-oss-20b` follows the prompt. The
offline suite uses a scripted provider (a test double), so it validates *our*
grounding/guardrail/fallback code, not model quality. Once a key exists, run
`--live` (4 questions: focus, events, opportunities, grade refusal) and record
actual pass count, p50/max latency and token usage here and in
`ai/prompts/CHANGELOG.md`. Do not present offline results as model accuracy.

Sampled cost/latency so far: fallback turns measured 0–1 ms with 0 tokens and 0
provider calls in this environment; live numbers are **unmeasured**.

---

## 8. Environment variables

| Name | Required | Default | Notes |
| --- | --- | --- | --- |
| `GROQ_API_KEY` | for live | – | server-side only; absent ⇒ labelled fallback, never an error page |
| `GROQ_BASE_URL` | no | `https://api.groq.com/openai/v1` | any OpenAI-compatible endpoint |
| `GROQ_MODEL` | no | `openai/gpt-oss-20b` | swap to `openai/gpt-oss-120b` without code change |
| `GROQ_TIMEOUT_SECONDS` | no | `8` | per attempt, clamped 1–20 |
| `GROQ_TOTAL_BUDGET_SECONDS` | no | `9` | hard cap per completion |
| `GROQ_MAX_RETRIES` | no | `1` | 0–2 |
| `GROQ_MAX_TOKENS` | no | `350` | 80–900 |
| `GROQ_TEMPERATURE` | no | `0.2` | 0–1 |
| `GROQ_RESPONSE_FORMAT` | no | `json_object` | `none` disables JSON mode |
| `GROQ_MAX_RETRY_AFTER_SECONDS` | no | `2` | max 429 wait that is worth retrying |
| `AI_MODE` | no | `auto` | `auto` \| `demo` \| `live` |
| `AI_FORCE_FALLBACK` | no | `0` | QA switch for AC-C3-04 (forces `fallback`) |
| `AI_BUDGET_SECONDS` | no | `10` | whole-turn budget |
| `AI_CACHE_TTL_SECONDS` | no | `300` | in-memory cache TTL |
| `AI_CACHE_ENTRIES` | no | `64` | LRU size |
| `AI_RATE_LIMIT_PER_MIN` | no | `10` | per-user, per-process |
| `AI_RATE_WINDOW_SECONDS` | no | `60` | sliding window |
| `AI_LOG_LEVEL` | no | `INFO` | logger `campus.copilot` |

`.env.example` in this directory lists the same names with placeholders. Nothing
is read from code; there is no default key.

---

## 9. Files

```
ai/
  __init__.py                     public exports (build_context, get_service, ...)
  models.py                       context rows, Citation/Card/AskResult, API shape
  context.py                      rows -> bounded, PII-free ContextBundle
  prompts/campus_copilot.v1.md    prompt v1 (role, grounding, JSON schema)
  prompts/prompt_store.py         versioned loading, rendering, strict retry text
  prompts/CHANGELOG.md            prompt version history + rules
  guardrails.py                   input guard, JSON parse, citation/date/secret checks, safe texts
  groq_client.py                  OpenAI-compatible adapter: timeout, retry, 429, JSON mode
  cache.py                        TTL+LRU cache, per-user sliding-window limiter
  fallback.py                     deterministic "offline answer" composer
  service.py                      orchestration, mode labelling, metrics, structured logs
  demo.py                         CLI demo/self-check (deterministic without a key)
  evals/run_evals.py              evaluation harness (offline + optional live)
  evals/cases.json                19 pipeline cases, expectations, pass criterion
  evals/*_context.json            synthetic personas (Aarav, Noor) — no real PII
  tests/                          50 unit tests (unittest, no network)
  INTEGRATION.md                  backend handoff: FastAPI snippet, error semantics
  .env.example                    env var names, placeholders only
```

---

## 10. Remaining risks (honest list)

1. **Live path unverified.** No key in this environment, so provider auth, real
   JSON-mode behaviour, p50/p95 latency and prompt adherence are **UNMEASURED**.
   G4 is not satisfied until `python -m ai.evals.run_evals --live` reports live
   passes with real numbers.
2. **Model quality is not benchmarked.** Four live questions are a smoke test,
   not an accuracy measure.
3. **Injection detection is pattern-based.** Novel phrasings can pass it; the
   second layer is the grounding validator (the model can only cite supplied ids
   and cannot print non-row dates), and the question is never executed as SQL or
   tool input.
4. **Fallback is templated.** It always leads with deadline → opportunity →
   event, so a question about (say) only scholarships gets a broader summary.
   Honest label > fake personalisation.
5. **"Names asserted with a wrong date" is only partly machine-checked.** Dates
   are validated mechanically; title/date pairing relies on the model being
   limited to id-only citations plus a human read of the transcript (as AC-C3-01
   requires).
6. **Cache and limiter are per-process/in-memory.** Correct for one Render
   instance (demo), not for horizontal scaling; a restart loses the cache (cost,
   not correctness).
7. **Grounding depends on the backend sending bounded, scored rows for the
   authenticated user.** If `rows` contain another user's rows, the AI module
   cannot detect it beyond the `user_id` check — the API must scope SQL by JWT.
8. **Prompt/context size.** Whole rows are sent (≈600–900 input tokens on the
   demo fixture estimate); with a much bigger catalogue this needs field
   trimming, not more context.
9. **`gsk_` appears in this repo only as a detection regex and clearly fake test
   strings** (`gsk_test1234567890abcdef`). No real key is committed; the built
   frontend must still be grepped for `gsk_` per AC-G-02.
