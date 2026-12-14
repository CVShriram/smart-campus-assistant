# External API integration — configuration, failures and fallbacks

Task 6.2. Verified inventory of every service this app calls over the network, how each is
configured, and what the user sees when it fails.

## Inventory

| Service | Used for | Protocol | Required in demo? | Verified? |
| --- | --- | --- | --- | --- |
| **Groq** (OpenAI-compatible chat completions) | Campus Copilot answers | HTTPS `POST /openai/v1/chat/completions` (`urllib`, no SDK) | No — labelled fallback | Fallback path verified end to end; **live path unverified — no `GROQ_API_KEY` in this workspace** |
| PostgreSQL | All product data | `psycopg` via SQLAlchemy | Yes | Verified: migration, seed, 57 pytest tests, 13/13 E2E |

No other third-party API is integrated: no email/push provider, no maps, no calendar, no
analytics, no payment, no OAuth. Campus updates are modelled as DB rows, not scraped feeds.
This is deliberate scope control for a 24 h build (`API_CONTRACTS.md` §3 "Not in v1").

## Groq configuration

All values are environment variables read once at startup (`ai/groq_client.py`,
`ai/service.py`); nothing is hardcoded and no key ever reaches the browser.

| Variable | Default | Meaning |
| --- | --- | --- |
| `GROQ_API_KEY` | *(unset)* | Enables the provider. Unset ⇒ `mode:"fallback"`, reason `no_api_key`. |
| `GROQ_BASE_URL` | `https://api.groq.com/openai/v1` | Override for a proxy or a local OpenAI-compatible stub. |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Model id sent in the request. |
| `GROQ_TIMEOUT_SECONDS` | `8` | Per-attempt socket timeout, clamped to the request budget. |
| `GROQ_MAX_RETRIES` | `1` | One bounded retry for timeout / 5xx / 429. |
| `GROQ_MAX_RETRY_AFTER_SECONDS` | `2` | Never sleeps longer than this; 429 `retry-after` is honoured up to the cap. |
| `AI_BUDGET_SECONDS` | `10` | Total wall clock for the whole turn (prompt build + attempts + retry). |
| `AI_MODE` | `auto` | `auto` \| `live` \| `offline`; tests inject `AI_FORCE_FALLBACK=1`. |
| `AI_RATE_LIMIT_PER_MIN` | `10` | Per-user in-process limiter; excess is a labelled fallback, not a 500. |
| `AI_PRICE_INPUT_PER_1M` / `AI_PRICE_OUTPUT_PER_1M` | `0.10` / `0.40` | Cost estimate only, documented as an assumption. |

Secrets: `.env` files are git-ignored; `.env.example` lists names only. Logs record mode,
model, token counts, latency and a sha256 user ref — never the question, answer, prompt,
headers or key (`ai/observability.py`, enforced by `test_observability.py`).

## Failure handling

| Failure | Detection | User-visible result |
| --- | --- | --- |
| No key / `AI_MODE=offline` | config at startup | `200`, grounded offline answer, `meta.label:"offline answer"`, `meta.fallback_reason:"no_api_key"` |
| Socket/read timeout | `socket.timeout` / `TimeoutError` | One retry inside the budget, then `fallback_reason:"timeout"` |
| HTTP 429 | status + `retry-after` | Retry only if the header fits the remaining budget, else `rate_limited` |
| HTTP 5xx | status | One bounded retry, then `server_error` |
| HTTP 400/401/403 | status | No retry; `bad_request` / `auth_error` (a bad key must not stall the demo) |
| Malformed JSON / empty choice | parse error | `invalid_response` fallback |
| Poisoned or oversized input | input guard | `422 VALIDATION_ERROR` before any provider call |
| Per-user flood | rate limiter | Labelled fallback / `429` at the HTTP layer; never a hang |
| Budget exhausted mid-turn | monotonic `RequestBudget` | Immediate labelled fallback, no further waits |

The fallback is a **real answer**, not an error page: it answers from the same ranked
deadlines/events/opportunities the live prompt is grounded on, and carries citations. The
response shape is identical in both modes, so the UI has one code path
(`docs/ai/AI_DESIGN.md`, `ai/INTEGRATION.md`).

## Verification evidence (real commands, real output)

```text
python -m unittest discover -s ai/tests -t .   -> Ran 88 tests ... OK
python -m ai.evals.run_evals                   -> OFFLINE RESULT: 19/19 cases pass, 0 failed
python -m pytest tests -q                      -> 57 passed
integration/run_e2e.ps1                        -> steps: 13 passed=13 failed=0 blocked=0 skipped=0 http_calls=43
POST /api/assistant/ask (no key)               -> 200, mode:"fallback", meta.fallback_reason:"no_api_key"
```

## What remains unproven

- **Live Groq call.** No `GROQ_API_KEY` was available, so no request has ever reached
  `api.groq.com` from this workspace. The client, error classification and fallback are covered
  by unit tests with a stub transport, but provider latency, model quality and real 429/5xx
  behaviour are **not** measured. Do not claim otherwise in the demo.
- **Cost figures.** Derived from env-configured list prices, not from a provider invoice.

## Adding another API later

1. Read config from env with a safe default; never commit a key.
2. Set an explicit timeout shorter than the request budget, and retry at most once.
3. Classify failures and return a degraded-but-useful result, not a 500.
4. Log status/latency/request id only — no payloads, no secrets.
5. Add a stub-transport test for the failure path, plus one documented env example.
