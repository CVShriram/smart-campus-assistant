# Integration harness — Smart Campus Assistant

Task 5.3. Proves the React app and the FastAPI backend speak the same contract, and that the
demo path works with a real Postgres database (no manual data edits).

## Files

| File | What it does |
| --- | --- |
| `e2e_smoke.py` | The end-to-end demo-path test (stdlib only `urllib`; no extra deps). |
| `run_e2e.ps1` | PowerShell wrapper: sets `PYTHONPATH`, default base URL, exit code. |
| `audit_routes.py` | Static audit: frontend calls vs backend routes; `--probe` also hits a running API. |
| `EXTERNAL_APIS.md` | External-service inventory: env config, timeout/retry policy, fallbacks, what is unproven. |
| `cleanup_qa.py` | Removes the throw-away `fresh.qa+...` accounts the E2E creates (dry run by default). |
| `LAST_RUN.txt` | Captured output of the last real E2E run. |
| `ROUTE_AUDIT.txt` | Captured output of the last route audit. |

## Prerequisites

- Python 3.11 with backend requirements installed (`pip install -r backend/requirements.txt`).
- A **Postgres** database. The E2E does not run on SQLite: the models use `UUID`, `ARRAY`,
  `JSONB` and the schema uses partial unique indexes.
- Migrated + seeded database (see `docs/database/README.md` for the isolated local cluster).

```powershell
# 1. database (isolated cluster on port 55432, already provisioned in this workspace)
$pg = "C:\Program Files\PostgreSQL\18\bin"
& "$pg\psql.exe" -h localhost -p 55432 -U postgres -d campus -v ON_ERROR_STOP=1 -f "docs\database\migrations\001_initial_schema.sql"

# 2. seed (idempotent; demo login aarav.demo@campus.example.edu / DemoPass!123)
cd backend
$env:DATABASE_URL="postgresql+psycopg://postgres@localhost:55432/campus"
$env:JWT_SECRET="0123456789abcdef0123456789abcdef0123456789abcdef"
$env:SEED_DEMO_PASSWORD="DemoPass!123"
python -m app.seed

# 3. API (separate terminal)
$env:PYTHONPATH="C:\Users\DELL\Documents\Default Project"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 4. E2E (repo root)
.\integration\run_e2e.ps1
```

The frontend is not needed for `e2e_smoke.py`, but to run it:

```powershell
cd frontend
$env:VITE_API_BASE_URL="http://127.0.0.1:8000"
npm run dev   # or: npm run build && npm run preview
```

## What the E2E asserts (13 steps, 43 HTTP calls)

1. `GET /health` — liveness, `db:true`, API version.
2. Register (201), validation (422), duplicate (409).
3. Login (200) and invalid credentials (401, no token).
4. `GET /api/me` shape + 401 guards (`WWW-Authenticate: Bearer`, tampered token).
5. Baseline ranked events/opportunities/deadlines payloads.
6. Profile edit through `PUT /api/me/profile` (+ one-click `POST /api/me/skills`).
7. **P1 rerank proof**: same user, dashboard order changes after the skill edit.
8. Assistant ask returns a live or clearly labelled fallback answer (never a 500).
9. Event register creates a deadline and is idempotent; unknown id = 404.
10. Deadline lifecycle: list, `PATCH` to done, unknown id 404, bad UUID 422.
11. Opportunity track creates a deadline and is idempotent; unknown id = 404.
12. Team suggestions with honest `missing_skills`; unknown target 404; missing param 422.
13. Error envelopes for 404/405/415/422 + request-id echo; 14-skill catalogue.

Exit codes: `0` pass, `1` real failure, `2` blocked (environment prerequisite missing).

## Last verified run (2026-12-12, real output)

```
steps: 13  passed=13 failed=0 blocked=0 skipped=0  http_calls=43
RESULT: PASS - demo path works end to end against this backend.
```

Per-call latency was 1–52 ms against `127.0.0.1` (the harness disables system proxies, which on
Windows can otherwise add ~2 s per request during WPAD discovery).

## Route audit (last run)

```
MISMATCHES (0)
none - every frontend call maps to a registered backend route
```

Backend routes intentionally not called by the UI: `POST /api/me/skills`,
`DELETE /api/me/skills/{skill}`, `GET /api/skills` (the profile panel saves the whole skill list
through `PUT /api/me/profile`).

## Cleaning up after runs

Each E2E run registers one `fresh.qa+<run>@campus.example.edu` account and leaves it behind
(account deletion is not in v1). Remove them from the demo database before a demo:

```powershell
python integration/cleanup_qa.py            # dry run - lists matched accounts
python integration/cleanup_qa.py --apply    # deletes them; profile/registrations/deadlines cascade
```

The script refuses to run against a `*_test` database and never matches the seeded
`aarav.demo@`, `noor.demo@` or `coverall.demo@` accounts.

## Troubleshooting

- **Every step is slow (~2 s)** — you are hitting `localhost`, which resolves to `::1` first and
  waits for the IPv4 fallback. Use `127.0.0.1` or bind uvicorn on `::`.
- **`/api/me` is 401 right after a 200 login** — check the JWT decode call. `python-jose` rejects
  `leeway=` as a keyword; pass `options={"leeway": 30}` (BUG-004).
- **Seed dies on `deadlines_source_pair_chk`** — standalone deadlines must use
  `source_type=None`; a source type without an id violates the schema (BUG-001).
- **CORS errors in the browser** — set `CORS_ORIGINS` to the exact dev origin
  (default `http://localhost:5173`), and prefer `http://127.0.0.1:5173` consistently.
- **Assistant is always `mode:"fallback"`** — expected without `GROQ_API_KEY`; the response is
  labelled (`meta.fallback_reason`) and the demo path still works.
