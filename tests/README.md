# Automated tests (`tests/`)

Task 7.2. PyTest suite for the Smart Campus Assistant backend, driven through FastAPI's
`TestClient` against a **real Postgres** database. No mocking of the product code, no SQLite.

- 57 tests: **17 unit** (pure scoring/JWT logic, no DB) + **40 DB/API** tests.
- Last real run: `57 passed in 12.66s` (see `LAST_RUN.txt` for the captured output).

## Why Postgres and not SQLite

`backend/app/models.py` uses `UUID`, `ARRAY` and `JSONB`; the DDL in
`docs/database/migrations/001_initial_schema.sql` uses partial unique indexes and CHECK
constraints. SQLite cannot represent them, so the suite never pretends to.

## Provisioning

Any disposable Postgres works (local cluster, Docker, CI service). This workspace uses the
isolated cluster documented in `docs/database/README.md` (port `55432`):

```powershell
$pg = "C:\Program Files\PostgreSQL\18\bin"
& "$pg\createdb.exe" -h localhost -p 55432 -U postgres campus_test
& "$pg\psql.exe" -h localhost -p 55432 -U postgres -d campus_test `
    -v ON_ERROR_STOP=1 -f "docs\database\migrations\001_initial_schema.sql"
```

The schema file is idempotent (`IF NOT EXISTS` + `DO $$` guards), so re-running it is safe.
Seeding is **not** required: the fixtures create the catalogue rows they need under the QA run id
and delete them afterwards.

## Running

```powershell
$env:TEST_DATABASE_URL="postgresql+psycopg://postgres@localhost:55432/campus_test"
$env:JWT_SECRET="0123456789abcdef0123456789abcdef0123456789abcdef"   # any >= 32 chars
python -m pytest tests -q            # everything
python -m pytest tests -m unit -q    # 17 tests, no DB needed
python -m pytest tests -m db -q      # 40 tests, needs the DB above
```

`pytest.ini` sets `testpaths=tests` and registers the `unit` / `db` markers.

### Safety guard

`tests/conftest.py` refuses to run DB tests unless the database URL contains `test` in the
database name. Without a URL, the DB tests are **skipped with a loud reason** instead of
silently passing; the unit tests still run. This prevents an accidental `DELETE` against the
demo database.

## Coverage map

| File | Marker | What it proves |
| --- | --- | --- |
| `test_unit_scoring.py` | unit | Skill/interest/proximity components are bounded and monotonic; the same catalogue re-ranks for different profiles; ties are deterministic; urgency grows as the deadline approaches and with open-item load; team suggestions report real gaps, never exceed the limit, never duplicate peers. |
| `test_unit_auth.py` | unit | JWT claims (`sub`, `typ`, `iss`, `exp`), TTL, tampered/expired/foreign-secret tokens rejected, bcrypt roundtrip, corrupt hash returns `False` instead of raising (BUG-004 regression guard). |
| `test_api_auth_me.py` | db | Register 201 → login 200 → `/api/me` 200; duplicate email 409; validation 422 with field list; generic 401 for wrong password and unknown email; `WWW-Authenticate: Bearer`; profile update replaces skills/interests (interests normalized to lowercase); unknown skill 422 `UNKNOWN_SKILL`; one-click add is idempotent; skill catalogue sorted + cache header. |
| `test_api_rerank.py` | db | The P1 proof: after `POST /api/me/skills` (and after `PUT /api/me/profile`) the same event/opportunity gains skill-match points, changes position and cites the new skill in `reasons`. Two different profiles produce different orders. |
| `test_api_deadlines.py` | db | Urgency ordering is descending and computed on read; extra open items raise the load term; `PATCH` moves a deadline between `open` and `done`; ownership isolation (404, not another user's row); unknown id 404, bad UUID 422, bad status 422, empty patch 422. |
| `test_api_events_opps.py` | db | Ranked list shape and descending scores; register creates a `registration` deadline with source info and is idempotent (no duplicate deadline); closed event 409; unknown event 404; opportunities span all four kinds; track creates an `application` deadline, idempotent; tracking a deadline-less opportunity 409 `NO_DEADLINE_TO_TRACK`. |
| `test_api_teams.py` | db | Team suggestions list `initial_missing_skills`, use gap-filling peers, and the remaining `missing_skills` equals required minus covered and is named in `message`; opportunity targets use the opportunity's skills; a fully-skilled user gets `Team coverage complete.`; missing param 422, unknown target 404 `TEAM_TARGET_NOT_FOUND`, bad `target_type` 422, anonymous 401. |
| `test_api_assistant_dashboard.py` | db | With `AI_FORCE_FALLBACK=1` the assistant returns 200, `mode:"fallback"`, a labelled answer, citations, and never leaks prompt/key material; injection text is not obeyed; empty/blank/oversized questions 422; anonymous 401; the dashboard aggregate returns user/deadlines/events/opportunities/team_asks/counts/meta with urgency-sorted deadlines. |
| `test_api_errors.py` | db | Error envelope on 404/405/415/413/400/422; `details.allowed` for 405; `X-Request-ID` echoed when safe and regenerated when not; `X-API-Version: 1`; field-scoped validation details; no traceback/SQL leakage. |

## What this suite does not cover (and does not claim)

- **Live LLM quality.** No `GROQ_API_KEY` is available in this workspace, so the suite asserts the
  labelled fallback path only. `ai/evals/` (19/19 offline cases) and `ai/tests/` (88 tests) cover the
  pipeline, not model output quality.
- **Browser automation.** The UI was verified manually through the in-app browser (login, profile
  save, re-rank, deadline completion, zero console errors); it is not part of `pytest`.
- **Load/performance.** No benchmark numbers are asserted anywhere.
- **Deployed environment.** Results here are for the local Postgres + local uvicorn stack.

## Troubleshooting

| Symptom | Cause |
| --- | --- |
| `DB BLOCKED: database name must contain "test"` | Point `TEST_DATABASE_URL` at `campus_test`, not `campus`. |
| `psycopg.OperationalError` | Postgres is not running on `55432`; see `docs/database/README.md`. |
| `UNKNOWN_SKILL` in a fixture | Use canonical names from `GET /api/skills` (`UI Design`, not `UI/UX design`). |
| Deadlines/events appear from earlier runs | Fixtures delete their own rows; a crash mid-test can leave rows tagged `QA-<run id>`. Drop and re-create `campus_test`. |
