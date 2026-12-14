# Test report — Smart Campus Assistant

Task 7.3. This report contains **observed results only**. Every number below comes from the
command shown next to it; nothing is copied from a plan or a previous conversation.

## 0. Run identity

```text
UTC timestamp:   2026-12-12T18:23:39Z (commands run 18:23–18:31Z)
Commit:          NO_COMMIT - `git rev-parse --short HEAD` -> "fatal: Needed a single revision"
Working tree:    20 porcelain entries, all files untracked (the repository has no commits yet)
OS:              Microsoft Windows 11 Pro 10.0.26200
Python:          3.11.3
Node:            v24.20.0
pytest:          9.2.0
Database:        PostgreSQL 18 on 127.0.0.1:55432 (isolated cluster, trust auth)
                 demo DB `campus`; test DB `campus_test`
Backend:         uvicorn on http://127.0.0.1:8000 (local)
Frontend:        vite dev server on http://localhost:5173 (local)
Deployment:      NONE - no Vercel, Render or Neon environment exists yet
```

Because the app is **not deployed**, every gate that needs a public URL is recorded as
`BLOCKED`, not `PASS`. Per `docs/testing/plan/TEST_PLAN.md` §1, a localhost-only result is
recorded as `LOCAL PASS - NOT ACCEPTED` for release.

## 1. Verdict at a glance

| Suite | Command | Observed result | Verdict |
| --- | --- | --- | --- |
| Backend/API tests | `python -m pytest tests -q` | `57 passed in 12.59s` (0 failed, 0 skipped) | **PASS (local)** |
| — unit only | `python -m pytest tests -m unit -q` | `17 passed, 40 deselected in 2.06s` | **PASS** |
| — DB/API only | `python -m pytest tests -m db -q` | `40 passed, 17 deselected in 11.82s` | **PASS (local DB)** |
| AI pipeline unit tests | `python -m unittest discover -s ai/tests -t .` | `Ran 88 tests in 0.079s` → `OK` | **PASS** |
| AI offline evaluation | `python -m ai.evals.run_evals` | `19/19 cases pass, 0 failed` | **PASS (pipeline, not model quality)** |
| End-to-end demo path | `integration/run_e2e.ps1` | `steps: 13 passed=13 failed=0 blocked=0 skipped=0 http_calls=43` | **PASS (local)** |
| Frontend↔API contract | `python integration/audit_routes.py` | `MISMATCHES (0)` | **PASS** |
| Static audits | `python tests/scripts/static_audit.py` | `RESULT: PASS (5/5 static checks)` | **PASS** |
| P1 "not hardcoded" proof | `python tests/scripts/p1_rerank.py` | both surfaces re-ranked, `+30.0`, ranks `4->2` and `5->3` | **PASS** |
| Frontend typecheck | `tsc --noEmit` | exit `0` | **PASS** |
| Frontend build | `vite build` | `✓ built in 1.35s`, exit `0` | **PASS** |
| Browser demo path | manual, in-app Chromium | login, profile save, re-rank, mark done; 0 console errors | **MANUAL PASS (single run)** |
| Live LLM answer | needs `GROQ_API_KEY` | no key available; every turn is labelled fallback | **BLOCKED** |
| Deployed smoke (G1–G8) | needs public URLs | no deployment exists | **BLOCKED** |
| Committed public repo (G7) | needs a commit + remote | `NO_COMMIT` | **BLOCKED** |

**Release verdict: NOT RELEASABLE YET.** The local product works end to end, but the deployment,
live-AI and repository gates required by the brief are unproven.

## 2. Verbatim command output

### 2.1 Backend/API suite (57 tests)

```text
$ env:TEST_DATABASE_URL="postgresql+psycopg://postgres@localhost:55432/campus_test"
$ python -m pytest tests -q
.........................................................                [100%]
57 passed in 12.59s
```

### 2.2 AI suite (88 tests) and offline evals (19 cases)

```text
$ python -m unittest discover -s ai/tests -t .
Ran 88 tests in 0.079s
OK

$ python -m ai.evals.run_evals
------------------------------------------------------------------------------
OFFLINE RESULT: 19/19 cases pass, 0 failed
Scope note: these cases validate the pipeline, not model quality.
```

### 2.3 End-to-end demo path (real HTTP against the real DB)

```text
$ integration/run_e2e.ps1
  target      : http://127.0.0.1:8000
  run id      : 20261212t182408z-2fd3
  test user   : fresh.qa+20261212t182408z-2fd3@campus.example.edu

[01] GET /health (liveness + DB + API version)
  PASS - db=true version=0.1.0 llm.configured=False mode=auto

[02] POST /api/auth/register (201 + validation + duplicate)
  PASS - 201 created user ... (duplicate=409 EMAIL_TAKEN, weak password=422)

[03] POST /api/auth/login (200 + invalid credentials)
  PASS - 200 token; wrong password = 401 INVALID_CREDENTIALS (no account oracle)

[04] GET /api/me (profile shape + 401 guards)
  PASS - flat UserProfile shape OK; no token = 401 + WWW-Authenticate; tampered = 401

[05] Baseline ranked payloads (events/opportunities/deadlines)
  PASS - 6 events, 6 opportunities ranked; weights identical across 3 endpoints

[06] Profile edit: skills + interests (contract routes)
  PASS - POST /api/me/skills + PUT /api/me/profile accepted

[07] P1 re-rank proof after the profile edit
  PASS - same user, dashboard order changed after the skill edit

[08] POST /api/assistant/ask (fallback labelled, never 500)
  PASS - mode=fallback, meta.fallback_reason=no_api_key

[09] Event registration creates a deadline (idempotent)
  PASS - second register returns already_registered, same deadline id

[10] Deadline lifecycle (PATCH to done, 404, 422)
  PASS - moved open -> done, unknown id 404, bad UUID 422

[11] Opportunity track creates a deadline (idempotent)
  PASS - application deadline, second call same id, unknown 404

[12] GET /api/teams/suggest (missing-skill team)
  PASS - peers by complementary skills, honest missing_skills

[13] Error envelope + header spot checks
  PASS - 404/405/415/422 envelopes, X-Request-ID echo, 14-skill catalogue
------------------------------------------------------------------------------
  steps: 13  passed=13 failed=0 blocked=0 skipped=0  http_calls=43

RESULT: PASS - demo path works end to end against this backend.
e2e_smoke exit code: 0  (0=pass, 1=fail, 2=blocked)
```

### 2.4 Contract audit

```text
$ python integration/audit_routes.py
BACKEND ROUTES NOT CALLED BY THE FRONTEND (3)
  POST   /api/me/skills
  DELETE /api/me/skills/{skill}
  GET    /api/skills

MISMATCHES (0)
  none - every frontend call maps to a registered backend route
```

### 2.5 Static audits

```text
$ python tests/scripts/static_audit.py
PASS  no secrets in source/build: clean
PASS  .env ignored: ignored=True, tracked=none
PASS  scoring has no seeded titles: clean
PASS  sample content labelled: 9 files, e.g. ['backend\\app\\seed.py', ...]
PASS  no TODO/FIXME in product code: clean

RESULT: PASS (5/5 static checks)
```

### 2.6 P1 proof with real scores (demo account, API only, no DB edits)

The script temporarily removes `Flutter`, snapshots, re-adds it, snapshots, then restores the
profile. Same catalogue, same user, one skill changed:

```text
$ python tests/scripts/p1_rerank.py
user: Aarav Mehta <aarav.demo@campus.example.edu>
skills before: Communication, Data Analysis, Python, SQL
added skill: Flutter

events (added Flutter)
  title                                      score before score after       rank   delta
  Data Careers Seminar                               83.5        83.5    1->1      +0.0
  Campus Flutter Buildathon                          27.1        57.1    4->2     +30.0  <-- changed
  AI/ML Workshop                                     54.2        54.2    2->3      +0.0
  Campus HackNight                                   49.9        49.9    3->4      +0.0
  UI Design Jam                                      20.4        20.4    5->5      +0.0
  React Frontend Sprint                              16.1        16.1    6->6      +0.0

opportunities (added Flutter)
  title                                      score before score after       rank   delta
  Data Analytics Intern                              73.5        73.5    1->1      +0.0
  Backend Python Intern                              61.1        61.1    2->2      +0.0
  Flutter Mobile Intern                              19.9        49.9    5->3     +30.0  <-- changed
  Product Design Challenge                           44.7        44.7    3->4      +0.0
  AI Research Scholarship                            42.8        42.8    4->5      +0.0
  Campus App Project                                 10.4        10.4    6->6      +0.0

reverted: removed Flutter (demo profile restored)

RESULT: PASS - both surfaces re-ranked from the same catalogue after one skill change
```

The +30.0 delta is the published weights doing the work: `skill_match` +25.0 (50 max × 1 of 2
required skills) and `profile_fit` +5.0 (the "any matching skill" bonus). The API returns both
components, so any judge can re-add them by hand. The demo profile was left exactly as seeded
(Flutter was already present and was kept; the script restores whatever state it found).

### 2.7 Frontend

```text
$ tsc --noEmit
tsc exit: 0

$ vite build
dist/assets/index-9GYyY4w4.js   241.25 kB │ gzip: 75.72 kB
✓ built in 1.35s
vite exit: 0
```

### 2.8 Browser (manual, in-app Chromium)

Observed, single run, against the local backend:

- Pre-filled demo login succeeds; dashboard renders profile, deadlines, ranked events,
  opportunities, copilot, team drawer.
- Adding `Flutter` and saving the profile re-ranks the dashboard: the Flutter card jumped to
  rank 2 with `▲+30`; the change survives a reload (server persistence).
- "Mark done" on a deadline removed it from the open list and the count dropped.
- Console errors during the run: `[]`.

This is a manual spot-check, not an automated browser suite; it is not counted in the 57 tests.

## 3. Test inventory

| File | Tests | Marker | Scope |
| --- | --- | --- | --- |
| `tests/test_unit_scoring.py` | 12 | unit | ranking, urgency, team formulas, determinism |
| `tests/test_unit_auth.py` | 5 | unit | JWT claims/expiry/forgery, bcrypt |
| `tests/test_api_auth_me.py` | 9 | db | register/login/me, profile update, skills catalogue |
| `tests/test_api_rerank.py` | 4 | db | P1 proof on events and opportunities |
| `tests/test_api_deadlines.py` | 4 | db | urgency ordering/load, PATCH lifecycle, ownership |
| `tests/test_api_events_opps.py` | 6 | db | list shape, register/track + idempotency, errors |
| `tests/test_api_teams.py` | 4 | db | gaps, complementary peers, validation |
| `tests/test_api_assistant_dashboard.py` | 5 | db | labelled fallback, injection refusal, dashboard |
| `tests/test_api_errors.py` | 8 | db | envelope, headers, 405/413/415/400/422 |
| **Total** | **57** | | 17 unit + 40 db |

Database safety: `tests/conftest.py` refuses any URL whose database name lacks `test`, creates
all fixture rows under a per-run `QA_RUN_ID`, and deletes them afterwards. The demo database
was verified clean after the runs: `users=3 deadlines=8 registrations=1`.

## 4. Gate status (G1–G8)

| Gate | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| G1 deployed + health | public web + API `/health` | **BLOCKED** | no deployment |
| G2 register and use | fresh user → dashboard → write | **LOCAL PASS** | E2E steps 2–4, 9; pytest auth tests |
| G3 persistence 4/4 | refresh, re-login, 2nd browser, API restart | **PARTIAL** | browser reload + re-login observed; API-restart and second-browser not run |
| G4 grounded AI (live) | live turn, ≥2 citations, 0 invented dates | **BLOCKED** | no `GROQ_API_KEY`; fallback path verified only |
| G5 not hardcoded | P1 + static audit | **LOCAL PASS** | §2.5, §2.6, `tests/test_api_rerank.py` |
| G6 no secrets/PII | asset grep + `.env` ignore | **PASS** | static audit 5/5 |
| G7 public repo | URL + commits + README | **BLOCKED** | `NO_COMMIT`, no remote |
| G8 demo time | two stopwatch runs ≤3 min | **NOT RUN** | pitch/demo task pending |

## 5. Acceptance-criteria coverage (summary, 58 planned rows)

| Group | D | R | Status | Notes |
| --- | --- | --- | --- | --- |
| C0 auth, registration, persistence | 2 | 4 | **PASS (local)** for D; R partial | register/login/401/409/422 and profile persistence are automated; cross-browser, API-restart and logout/login persistence are manual/not run |
| C1 command center + deadlines | 4 | 5 | **PASS (local)** | urgency ordering, load term, PATCH lifecycle, ownership, auto-deadline from registration all automated; "due in N days" copy checked in browser only |
| C2 ranked discovery | 5 | 5 | **PASS (local)** | ranking, components, reasons, re-rank, registration/track, empty states (200 + `[]`) automated |
| C3 grounded AI assistant | 3 | 6 | **DEGRADED PASS / BLOCKED live** | fallback answers, citations, validation, injection refusal, latency budget automated; live answer, ≥2 DB citations from the model, and provider log are unproven without a key |
| C4 missing-skill team builder | 2 | 16 | **PASS (local)** | complementary peers, gap accounting, limit, validation, opportunity targets automated; UI drawer checked manually |
| Deployed gates (G1–G8) | | | **BLOCKED / PARTIAL** | §4 |

Rows that depend on a public URL, a live model, Playwright, or a committed repo are **not**
claimed as passing. The row-level plan remains `docs/testing/plan/TEST_PLAN.md`; this report
does not silently upgrade a `BLOCKED` row to `PASS`.

## 6. Defects found by execution

| ID | Severity | Status | Summary |
| --- | --- | --- | --- |
| BUG-001 | P1 | fixed | Seed violated `deadlines_source_pair_chk` (source type without id). |
| BUG-002 | P2 | fixed | Demo login did not pre-fill the canonical credentials. |
| BUG-004 | P0 | fixed | `python-jose` rejects `leeway=` kwarg → every authenticated request 401. |
| BUG-005 | P1 | fixed | Profile save called two routes that do not exist (`PUT /api/me/skills`, `PUT /api/me`). |
| BUG-006 | P3 | fixed | 415/413 responses lacked `X-Request-ID`/`X-API-Version`. |
| BUG-007 | P3 | fixed | 405 `details.allowed` always empty (case-sensitive header lookup). |
| BUG-008 | P3 | fixed | `GET /api/teams/suggest?target_type=bogus` returned 404 instead of a field-scoped 422; now validated (`backend/app/routers/teams.py`). |
| — | P3 | fixed | Repeated E2E runs left `fresh.qa+...` accounts in the demo DB; added `integration/cleanup_qa.py` (dry-run default) and cleaned the DB back to `users=3 deadlines=8 registrations=1`. |

Details and reproduction steps: `docs/testing/bugs/BUG_LOG.md`.

## 7. What is not proven (do not claim in the demo)

1. **Live LLM behaviour.** No request has reached the Groq API. Model quality, real latency,
   provider 429/5xx behaviour and cost are unmeasured. The AI answer shown in the demo is the
   grounded, labelled fallback.
2. **Deployed environment.** No Vercel/Render/Neon deploy, no cold-start timing, no public URL,
   no production database.
3. **Automated browser coverage.** No Playwright suite; the UI check is one manual run.
4. **Load/performance.** No benchmark numbers are asserted or reported.
5. **Cross-browser / API-restart persistence.** Only reload and re-login were observed.
6. **Email/push reminders.** Not built (out of v1); the app does not claim to send them.

## 8. How to reproduce this report

```powershell
# 0. isolated Postgres on 55432 (see docs/database/README.md), then:
$pg = "C:\Program Files\PostgreSQL\18\bin"
& "$pg\createdb.exe" -h localhost -p 55432 -U postgres campus_test
& "$pg\psql.exe" -h localhost -p 55432 -U postgres -d campus_test -v ON_ERROR_STOP=1 `
    -f "docs\database\migrations\001_initial_schema.sql"

# 1. tests
$env:TEST_DATABASE_URL="postgresql+psycopg://postgres@localhost:55432/campus_test"
$env:JWT_SECRET="0123456789abcdef0123456789abcdef0123456789abcdef"
python -m pytest tests -q
python -m unittest discover -s ai/tests -t .
python -m ai.evals.run_evals

# 2. backend (separate terminal, from backend/)
$env:DATABASE_URL="postgresql+psycopg://postgres@localhost:55432/campus"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 3. integration + audits
.\integration\run_e2e.ps1
python integration\audit_routes.py
python tests\scripts\static_audit.py
python tests\scripts\p1_rerank.py
python integration\cleanup_qa.py --apply   # optional: remove E2E accounts

# 4. frontend (from frontend/)
node .\node_modules\typescript\bin\tsc --noEmit
node .\node_modules\vite\bin\vite.js build
```

Captured console output from the last run: `tests/LAST_RUN.txt`, `integration/LAST_RUN.txt`,
`integration/ROUTE_AUDIT.txt`.

## 9. Addendum — post-hardening re-run (2026-12-13)

Task 9.3 changed dependencies and runtime code (PyJWT, FastAPI 0.168/Starlette 1.10, removed
python-multipart, security headers, auth rate limiting, shared deadline serializer, lint/dead
code cleanup). The full suite was re-run after those changes:

| Check | Observed | Verdict |
| --- | --- | --- |
| `python -m pytest tests -q` | `62 passed, 1 warning in 15.52s` | PASS |
| `python -m unittest discover -s ai/tests -t .` | `Ran 88 tests ... OK` | PASS |
| `python -m ai.evals.run_evals` | `19/19 cases pass, 0 failed` | PASS |
| `integration/run_e2e.ps1` | `13/13 steps, 43 calls, blocked=0 skipped=0` | PASS |
| `python integration/audit_routes.py` | `MISMATCHES (0)` | PASS |
| `python tests/scripts/static_audit.py` | `PASS (5/5)` | PASS |
| `python tests/scripts/p1_rerank.py` | `+30.0`, ranks `4->2` and `5->3` | PASS |
| `python -m pyflakes backend/app ai` | no output, exit 0 | PASS |
| `python -m pip_audit -r backend/requirements.txt` | `No known vulnerabilities found` | PASS |
| `npm audit --omit=dev` (frontend) | `found 0 vulnerabilities` | PASS |
| `tsc --noEmit` / `vite build` | exit 0 / built | PASS |

The 5 new tests are `tests/test_security_hardening.py` (SEC-03 headers, SEC-04 login+register
rate limits, CR-01 deadline parity, config production flag). The historical 7.3 table above is
left untouched; this addendum is the current count. Full resolution detail:
`docs/reviews/RESOLUTION.md`.
