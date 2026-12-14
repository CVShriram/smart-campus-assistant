# Code review — Smart Campus Assistant

Task 9.2. Reviewed the runtime paths that carry the demo: auth, dashboard, deadlines, events,
opportunities, teams, assistant, the React shell, and the test harness. Findings cite
`file:line`, severity, why it matters, and a concrete fix. Dead code and hidden coupling are
called out separately. This is a review of the code **as it is**, not of the plan.

Limits: no TypeScript lint run (`eslint` is declared but not installed — CR-10); Python static
signals come from `pyflakes` on `backend/app`, `ai`, `integration`, `tests`.

## Findings

| ID | Severity | Area | Finding | Fix |
| --- | --- | --- | --- | --- |
| CR-01 | **Medium** | Duplication / coupling | Deadline serialisation is implemented twice with slightly different code: `backend/app/routers/deadlines.py:17-42` and `backend/app/routers/dashboard.py:17-49` (source lookup, urgency, field order). A field added to one surface can silently diverge from the other. | extract one `serialize_deadline(db, d, *, now, open_items)` into `backend/app/serializers.py`; both routers import it. Guard with a test that compares keys for the same row. |
| CR-02 | **Medium** | Silent failure | `backend/app/routers/dashboard.py:127` wraps team-ask generation in `except Exception:` with no log. If ranking breaks, the dashboard silently loses `team_asks` and nobody can tell. | log `error_class` + `request_id`, keep the degraded list, and add a test that forces a failure and asserts the rest of the dashboard still returns 200. |
| CR-03 | **Medium** | Silent failure | `backend/app/routers/assistant.py:112-133` catches every exception and returns a 200 fallback without logging (the bound `e` is unused). Outages look like normal degraded answers. | log the exception class and `request_id` only (never question/answer), then return the safe fallback. Same fix as SEC-09. |
| CR-04 | Low | Dead code / lost intent | `backend/app/scoring/engine.py:174` computes `user_covers` and never uses it; `:181` computes `redundant` then immediately overwrites `redundant_count`; `:223-225` assigns `best_newly`, `best_gain`, `best_redundant` that are never read. | delete the unused locals and the shadowed assignment; if `user_covers` was meant for the response, add it deliberately with a test. |
| CR-05 | Low | Dead code | `tests/conftest.py:186` and `:506` contain `... if False else ...` scaffolding; `:506` would call `_purge_qa_users(engine)` on an undefined name if the branch were ever enabled. | remove both fragments; keep exactly one parametrised query. |
| CR-06 | Low | Hygiene | ~20 unused imports across `backend/app` and `ai` (`auth.py:2 os`, `main.py:12 ConfigError`, `assistant.py:2,16`, `scoring/engine.py:2-4`, `ai/service.py:29`, …). `pyflakes` reproduces them. | run `python -m pyflakes backend/app ai` in CI and fix the list. |
| CR-07 | Low | Types | `backend/app/config.py:17` declares `cors_origins: list[str] = None  # type: ignore`. A `None` list is a latent crash if the config path changes. | `cors_origins: tuple[str, ...] = ()` (or `field(default_factory=list)`), always populated by `get_settings()`. |
| CR-08 | Low | Duplication | `backend/app/main.py:27` re-implements the CORS default that already exists in `config.py:41`; changing one leaves the other stale. | build origins only in `get_settings()`; `main.py` reads `_settings.cors_origins`. |
| CR-09 | Low | Types | `frontend/src/features/deadlines/DeadlineList.tsx:36` catches `err: any` and reads `.message`. | catch `unknown`, narrow with a small `messageOf(err)` helper (already available in `lib/errors`). |
| CR-10 | Info | Tooling | `frontend/package.json` declares `"test": "vitest run"` and `"lint": "eslint ."`, but neither `vitest` nor `eslint` is installed. Both commands are red. | either add the dev deps and a minimal test/lint setup, or remove the scripts and point to the real checks (`tsc`, `vite build`, pytest, E2E). |
| CR-11 | Info | Demo coupling | `frontend/src/pages/LoginPage.tsx:16-17` hardcodes the demo email/password prefill in production code. Fine for the judged demo; wrong for a real deployment. | gate the prefill behind `import.meta.env.VITE_DEMO_MODE === 'true'`, default off outside the demo build. |
| CR-12 | Info | Maintainability | `integration/e2e_smoke.py` is ~950 lines in one file (HTTP client, fixtures, 13 steps, reporting). It works and is deterministic, but is hard to extend. | split into `integration/lib/http.py`, `fixtures.py` and one function per step; keep the CLI and exit codes. |
| CR-13 | Info | Hidden coupling | `frontend/src/features/dashboard/useDashboard.ts:50-59` accepts `urgency` as either number or `{value, components}`. This tolerance hid contract drift during integration but also hides future breaks. | type it as the contract shape only; if legacy data exists, normalise once at the API boundary. |
| CR-14 | Info | Performance | `backend/app/auth.py:52` calls `get_settings()` on every authenticated request, re-reading env and rebuilding the dataclass. | `@lru_cache` on `get_settings()` (tests already isolate env before import). |

## Dead code inventory (pyflakes, observed)

```text
$ python -m pyflakes backend/app ai
backend\app\auth.py:2:1: 'os' imported but unused
backend\app\errors.py:2:1: 'typing.Any' imported but unused
backend\app\main.py:12:1: '.config.ConfigError' imported but unused
backend\app\models.py:4:1: 'sqlalchemy.String' imported but unused
backend\app\repo.py:3:1: 'datetime.datetime' imported but unused
backend\app\routers\assistant.py:35:5: local variable 'rid' is assigned but never used
backend\app\routers\assistant.py:112:5: local variable 'e' is assigned but never used
backend\app\scoring\engine.py:174:5: local variable 'user_covers' is assigned but never used
backend\app\scoring\engine.py:181:9: local variable 'redundant' is assigned but never used
backend\app\scoring\engine.py:223:17: local variable 'best_newly' is assigned but never used
ai\service.py:29:1: 'dataclasses.replace' imported but unused
...
```

(Full list trimmed; every item is an unused import or an unused local, i.e. no behavioural
effect today. CR-04's locals are the only ones that suggest lost intent.)

## What is good (keep it)

- **One error envelope** for every non-2xx, produced in `backend/app/errors.py`, including
  `WWW-Authenticate` and case-insensitive `Allow` handling. Tests assert it.
- **Explicit, published weights** (`RANKED_WEIGHTS`, `URGENCY_WEIGHTS`, `TEAM_WEIGHTS`) returned
  in `meta.weights`; scores can be recomputed by hand. No seeded title appears in the scoring code.
- **Ownership is structural**: queries take `user_id` from the verified token, not from input.
- **Deterministic tests**: fixed `now`, per-run `QA_RUN_ID`, a database guard that refuses
  non-test DB names, and cleanup of created rows.
- **Frontend resilience**: `ErrorBoundary` at the shell, per-panel loading/empty/error states, one
  `apiClient` with timeout/abort and typed `ApiError`.
- **AI degradation is a first-class path**: budget, guardrails, labelled fallback and PII-free
  observability; the UI has a single render path for live and fallback answers.

## Priority for 9.3

Fix CR-01, CR-02, CR-03 (medium, they affect trust in what the demo shows), then CR-04/05/06/07/08
(cheap hygiene), and document CR-09…CR-14 as follow-ups or accept them with a rationale in
`docs/reviews/RESOLUTION.md`. CR-10 and CR-11 must be either fixed or explicitly accepted before
the repo goes public.
