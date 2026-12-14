# Backend handoff — grounded assistant

For `backend-developer` / `integration-engineer` (tasks 5.1, 5.3, 6.1).
The AI lane owns only `ai/`; the route lives in `backend/`.

## 1. Wire the endpoint

The adapter is synchronous (stdlib `urllib`). In FastAPI, declare the route as a
normal `def` handler so Starlette runs it in a threadpool; do **not** block the
event loop from an `async def` without `run_in_threadpool`.

```python
# backend/app/routers/assistant.py
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ai import build_context, get_service
from ai.models import ContextError

router = APIRouter()
_service = get_service()          # build once at import/startup; holds cache+limiter


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)


@router.post("/api/assistant/ask")
def ask(payload: AskRequest, user=Depends(get_current_user), db=Depends(get_db)):
    rows = load_assistant_rows(db, user.id)   # <=8 deadlines, <=6 events, <=6 opps
    try:
        context = build_context(rows)
    except ContextError:
        # No profile yet: still a 200 with a labelled offline answer, never a 500.
        return {
            "answer_text": "I don't have any campus data saved for you yet.",
            "mode": "fallback",
            "citations": [], "cards": [], "why_you": [],
            "meta": {"label": "offline answer", "fallback_reason": "empty_context",
                     "prompt_version": "v1", "latency_ms": 0, "tokens": {},
                     "cached": False, "model": None, "refusal": True,
                     "provider_request_id": None},
        }
    return _service.ask(user.id, payload.question, context).to_api()
```

`load_assistant_rows` is your SQL; it must scope every table by `user.id`
(the module re-checks `profile.user_id` and refuses mismatches, but the database
read is the real isolation boundary — AC-C3-07).

Shape of `rows` and the scoring passthrough (`score`, `reasons`, `urgency.value`)
are in `ai/README.md` §1. Do not compute weights in the AI lane.

## 2. Error semantics

| Situation | HTTP | Body |
| --- | --- | --- |
| Auth missing/invalid | 401 | existing error envelope (unchanged by AI) |
| Bad question (empty, >500 chars) | 200 | `mode:"fallback"`, `fallback_reason:"empty_question"` / `"question_too_long"`, label "offline answer" |
| Provider timeout/429/5xx/invalid output | **200** | `mode:"fallback"` with `fallback_reason`; same schema, ≤2 s |
| DB query fails before the AI module | 503 | `{error:{code:"DB_UNAVAILABLE",...}}` + UI retry |
| Anything unexpected inside AI | 200 | `mode:"fallback"`, `fallback_reason:"internal_error"` (the service never raises) |

Never translate `mode:"fallback"` into a 5xx or hide the label. AC-C3-08 only
permits a 503 when *both* context loading and fallback fail — i.e. a DB failure,
not an LLM failure.

## 3. Response handling in the UI

- Render `meta.label` next to the answer (`live answer` / `cached answer` /
  `offline answer`). `mode` is also fine as a data attribute.
- `citations[]` are the only rows the answer may reference; each has
  `{type,id,name,date}` resolvable to `/api/deadlines`, `/api/events`,
  `/api/opportunities`.
- `cards[]` are pre-linked, ordered, and safe to render as clickable cards
  (deadline → opportunity → event). Empty on refusal.
- `why_you[]` is the "why you" block (≤3 short strings) required by AC-C3-02.
- `answer_text` may be empty only in the impossible case of an empty fallback;
  show the empty state if so.

## 4. Ops switches QA will use

| Switch | Effect | Used for |
| --- | --- | --- |
| unset/short `GROQ_API_KEY` | every turn → `fallback` / `no_api_key` | AC-C3-04 without touching code |
| `AI_FORCE_FALLBACK=1` | forces `fallback` / `forced_fallback` | drill the offline path mid-demo |
| `AI_MODE=demo` | never calls the provider; deterministic fixture answers | rehearsal without quota burn |
| `AI_CACHE_TTL_SECONDS=0` | effectively disables replay | AC-C3-05 call counting |
| `AI_RATE_LIMIT_PER_MIN=1` | easy 429-free rate-limit demo | limiter check |

Log lines are JSON on logger `campus.copilot` with `event:"assistant_turn"`,
`mode`, `fallback_reason`, `latency_ms`, `provider_calls`, `prompt_version`,
`tokens`, `citation_ids`. Use them as the server-side evidence that `mode:"live"`
was real (AC 2.3).

## 5. Env vars to set on Render

`GROQ_API_KEY` (secret), `GROQ_MODEL`, `GROQ_TIMEOUT_SECONDS=8`,
`GROQ_TOTAL_BUDGET_SECONDS=9`, `AI_MODE=auto`, `AI_RATE_LIMIT_PER_MIN=10`.
Never expose any of these to the frontend; no `VITE_*` AI variables exist.

## 6. Dependencies and packaging

None beyond the Python standard library. Import options:

1. run the API from the repository root so `import ai` resolves; or
2. add the repository root to `PYTHONPATH`; or
3. copy/symlink `ai/` into the API package — but then keep `ai/` the single
   source of truth and do not fork the prompt.

If a future provider needs `httpx`, implement it as a `transport` callable and
pass it to `GroqClient(transport=...)`; the rest of the pipeline is unchanged.

## 7. Testing hooks

- `python -m ai.evals.run_evals` — pipeline suite (no key).
- `python -m unittest discover -s ai/tests -t .` — 50 unit tests, no network.
- `python -m ai.demo --ask "…"` — deterministic demo; `--json` for a payload to
  paste into an API contract test.
- `ScriptedTransport` in `ai/evals/run_evals.py` is a ready-made fake provider
  for backend integration tests of failure paths (timeout, 429, invalid JSON).
