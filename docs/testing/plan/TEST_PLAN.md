# Test Plan — Smart Campus Assistant

> Owner: `qa-engineer` · Task 7.1 · Date: 2026-12-11 (UTC) · Status: **frozen for S7/S8 execution**
> Sources of truth: `docs/product/acceptance/ACCEPTANCE.md` (58 AC rows), `API_CONTRACTS.md` (contract v1), `ARCHITECTURE.md`, `DATABASE_SCHEMA.md`, `PROJECT_BRIEF.md`, `DECISIONS.md` D-002, `docs/analysis/metrics/SUCCESS_METRICS.md` (G1–G8, T1–T6, P1–P12), `docs/database/seed/seed_manifest.md`.
> Rule for this document: it describes **how to prove** each criterion. It contains **no pass claims**. Real results go to `TEST_REPORT.md` (task 7.3) with command, UTC timestamp, environment and counts.

---

## 1. Objective and exit conditions

Prove, on a clean environment, that:

1. All five required features work end to end on the **deployed** URL (Vercel + Render + Neon), not just locally.
2. The two disqualifying constraints are observably met: **G5** (rankings computed from profile, not hardcoded) and **G4** (one genuinely live, grounded AI turn, with an honest labelled fallback).
3. Data persists in Postgres across four independent reads (**G3** = 4/4).
4. Auth is real (**G2/T1**), failures are clean (`{error:{code,message}}`, **T6**), and no secret or real PII is reachable from the browser (**G6**).
5. The 90 s demo path survives two consecutive timed runs (**G8/D1**).

**S7 exit criteria:** one documented command runs the automated suites; every **D** and **R** AC row is `PASS`, `FAIL` (verbatim evidence), or `BLOCKED` (named missing prerequisite); no demo-critical test is `SKIP`; `TEST_REPORT.md` contains observed counts, not intentions. A localhost-only pass is recorded as `LOCAL PASS — NOT ACCEPTED` (ACCEPTANCE §0.1).

---

## 2. Current repository reality (observed, not assumed)

Observed 2026-12-11 ~14:03Z from `C:\Users\DELL\Documents\Default Project` (Windows, PowerShell, Python 3.11.3, Node v24.20.0, pytest 9.2.0).

| Component | State at plan time | Evidence |
| --- | --- | --- |
| `frontend/` | React+Vite+TS app present; typecheck passes | `node .\node_modules\typescript\bin\tsc --noEmit` → exit `0`, 6.6 s |
| Frontend test runner | **Missing**: `npm test` fails | `npm test` → exit `1`, `'vitest' is not recognized as an internal or external command`; no `vitest`/`jsdom`/`@testing-library/*` in `node_modules` |
| `ai/` | Module + tests + evals present; offline green | `python -m unittest discover -s ai/tests -t .` → `Ran 50 tests ... OK` (0.059 s); `python -m ai.evals.run_evals` → `OFFLINE RESULT: 19/19 cases pass, 0 failed` |
| `backend/` | Directory exists (`backend/app`) but **no implementation files yet at 14:03Z** (task 5.1 in progress; superseded by the re-observation below) | directory listing; API suites therefore `BLOCKED` at that moment |
| Database | **No local Postgres** (`psql`, `docker` not found); `DATABASE_URL` unset | `where.exe psql` / `where.exe docker` → not found; `$env:DATABASE_URL` empty |
| LLM key | `GROQ_API_KEY` unset | env check |
| Deployed URLs | None (`DEPLOYMENT.md`: "not deployed") | `DEPLOYMENT.md` |
| Git commit | **No commits on `master`**; 15 dirty/untracked entries | `git rev-parse --short HEAD` → `fatal: Needed a single revision`; `git status --porcelain` → 15 |
| Current build assets | `frontend/dist` present | grep for `gsk_` / `AIza` → `0 key hits in frontend/dist` (must be re-run on the final deployed build) |

**Re-observed 2026-12-11 14:20–14:22Z** while writing this plan (task 5.1 is live, so this section is a snapshot, not a permanent claim):

| Component | State | Evidence |
| --- | --- | --- |
| `backend/` | 21 files landed: `app/main.py`, `auth.py`, `db.py`, `repo.py`, `routers/{auth,deadlines,events,me,opportunities,skills}.py`, `scoring/engine.py` | directory listing |
| Scoring engine | Pure functions with explicit `now`: `rank_events`, `rank_opportunities`, `compute_urgency`, `team_suggestions` | `python -c "from app.scoring import compute_urgency; ..."` → `value 18.19`, `components {days_left 3.19, type_weight 5, load 2.5, open_items 5}` (matches the `API_CONTRACTS.md` §6.9 worked example) |
| Backend deps | **Not installed** in the current interpreter | `python -c "import app.main"` → `ModuleNotFoundError: No module named 'sqlalchemy'`; `import jose` → `ModuleNotFoundError` |
| Missing routers (contract v1) | `dashboard`, `teams`, `assistant` not yet present | `backend/app/routers/` listing |

Consequences: **static, AI, frontend-typecheck and scoring-unit suites are runnable now**; **API/integration/E2E suites are `PLANNED` and currently `BLOCKED`** on `pip install -r backend/requirements.txt`, `TEST_DATABASE_URL` and the three missing routers; **deployed gates are `BLOCKED`** on Vercel/Render URLs.

---

## 3. Test levels

| Level | ID prefix | Scope | Tooling | Determinism rule |
| --- | --- | --- | --- | --- |
| L0 Static / audit | `X-` | Secret grep, ranking-module audit, seed audit, demo smoke script | Python 3.11 stdlib + PowerShell `Select-String` | Reads files/build output only; no network except the deployed smoke target |
| L1 Unit | `U-` | `app/scoring/*` (rank + urgency), team gap math, JWT issue/verify, validation schemas, AI pipeline | `pytest`, `unittest` (existing) | Pure functions with explicit `now` argument; no DB, no HTTP, no clock |
| L2 Integration | `I-` | Repository/transaction behaviour: idempotent register/track, unique constraints, seed idempotency, cross-user scoping, no-partial-write on validation | `pytest` + SQLAlchemy/SQL against **`TEST_DATABASE_URL`** | Each test creates its own rows with a unique `QA_RUN_ID`; rollback or delete in teardown; never mutates the demo DB |
| L3 API contract | `A-` | Every endpoint in `API_CONTRACTS.md` §6: status codes, envelope, required fields, ordering, idempotency, isolation, assistant modes | `pytest` + `fastapi.testclient.TestClient` against the app with `TEST_DATABASE_URL`, plus a real-uvicorn variant for header/timing checks | Fixed seed + unique test users; assertions on relative values (`days_left`) not wall-clock absolute values |
| L4 Browser E2E | `E-` | The 90 s demo path, states, viewports, console cleanliness | Playwright (`tests/e2e`, own `package.json`) against local full stack or deployed URL | Explicit waits on `role`/`aria-label`; no `sleep`; console listener attached before navigation |
| L5 Manual / probes | `M-` | Persistence 4/4, live-AI evidence, cold start, reseed, timed rehearsals, pitch claims, visual checks | Human + stopwatch + screenshots/logs | Scripted steps in §9; each check timestamped and screenshotted |

L5 is **not** a loophole: every `M-` item has a fixed script, an expected observation and a named evidence artifact. Anything a script can assert is automated instead.

---

## 4. Environments and prerequisites

| Env | Purpose | Requirements | Status now |
| --- | --- | --- | --- |
| `local-static` | L0 audits, typecheck, AI offline tests | repo only | **AVAILABLE** |
| `local-full` | L2/L3/L4 against local API + DB | `backend/` implemented; `TEST_DATABASE_URL` (Neon test branch); `JWT_SECRET`; seed run | **BLOCKED** |
| `deployed` | D/R acceptance evidence (G1–G8) | `$WEB`, `$API` from `VERIFICATION.md`; live `GROQ_API_KEY`; demo seed | **BLOCKED** |

### 4.1 Environment variables for tests

| Variable | Used by | Meaning | Never |
| --- | --- | --- | --- |
| `TEST_DATABASE_URL` | L2/L3 | Postgres URL for a **disposable** test database/branch | Never the demo/production Neon DB |
| `JWT_SECRET` | L1/L2/L3 | Test-only signing secret | Never the deployed value |
| `SEED_DEMO_PASSWORD` | L2/L3/L5 | Password for seeded personas (`aarav`, `noor`, `coverall`) | Never committed |
| `AI_FORCE_FALLBACK` | L3 | `1` forces `mode=fallback` (see `ai/INTEGRATION.md` §4) | Never enabled for the live-AI evidence run |
| `AI_CACHE_TTL_SECONDS` | L3 | `0` disables replay for call-counting tests | — |
| `API_BASE_URL` / `WEB_BASE_URL` | L4, `X-SMOKE-01` | Local or deployed origins | — |
| `QA_RUN_ID` | all | `YYYYMMDDTHHMMSSZ-<rand4>`; prefixes every created row/email | — |

**Safety guard (mandatory in `tests/conftest.py`):** abort with a clear message if `TEST_DATABASE_URL` is unset, points at the demo host, or its database name does not contain `test`. Tests must never be able to truncate the demo database.

**No local Postgres exists in this environment** (observed §2). L2/L3 therefore require a Neon test branch/database; if none is provided they report `BLOCKED`, never `SKIP` and never `PASS`.

### 4.2 Determinism and time

- Ranking/urgency unit tests pass an explicit `now`; no `datetime.now()` inside assertions.
- API tests assert **relations** (`urgency` decreases as `days_left` falls; ordering by `type_weight`; `computed_at` within ±5 s of the response receipt time), not absolute scores tied to a wall clock.
- P9/P10 fixtures are created through the API (`PATCH /api/deadlines/{id}`) so the test controls due dates without DB edits; the single DB-edit probe (P2) is a separate, labelled script.
- No retries in the suite. A flaky test is quarantined (named in `TEST_REPORT.md` with its nondeterminism hypothesis) and fixed; it is never retried until green.
- Every test that writes uses `QA_RUN_ID` in emails/titles, so parallel or repeated runs cannot collide.

---

## 5. Test data and fixtures

Fixtures come from `docs/database/seed/seed_manifest.md`; tests consume them, they do not redefine them.

| Fixture | Credentials (env-provided password) | Contents the tests rely on |
| --- | --- | --- |
| `aarav` | `aarav.demo@campus.example.edu` | ≥5 deadlines across all 4 types; skills Python/SQL/Data Analysis/Communication (**no Flutter**); interests internships/hackathons/ai; 1 prior registration |
| `aarav+flutter` | same user after `POST /api/me/skills {"skill":"Flutter"}` | P1 delta; must be restored (`DELETE /api/me/skills/Flutter`) in `finally` |
| `noor` | `noor.demo@campus.example.edu` | disjoint deadlines/opportunities for AC-C3-07 |
| `coverall` | `coverall.demo@campus.example.edu` | skills covering every requirement of `opp-product-design-competition` (AC-C4-06) |
| `fresh_qa` | created per run: `fresh.qa+<QA_RUN_ID>@campus.example.edu` | G2/P3 empty-state: no rows beyond the auto-created profile |
| Seeded catalogue | — | ≥12 events+opportunities, ≥8 personas, ≥14 canonical skills, ≥2 Flutter-only-win items |

**Reset strategy**

1. Before a full run: `python -m app.seed` (idempotent; `ARCHITECTURE.md` build/run) against `TEST_DATABASE_URL`.
2. Between tests: unique users/rows; teardown deletes rows matching `QA_RUN_ID` (allowed for QA probes, ACCEPTANCE §0.6; never during a demo run).
3. After a run: re-assert row counts for the seeded catalogue and personas (X-SEED-02), so a destructive test cannot silently shrink the pool.
4. No test may depend on execution order. `pytest -p no:randomly` is the default (no random plugin installed).

---

## 6. Planned test inventory (task 7.2 writes these files)

Write scope for 7.2 is `tests/` and `test/`; nothing below requires editing `backend/`, `frontend/` or `ai/`.

```text
tests/
  conftest.py                     # env guards, app/client fixtures, seeded tokens, QA_RUN_ID, DB rollback
  run_all.py                      # single entry point; prints passed/failed/blocked per suite
  unit/
    test_urgency.py               # U-URG-01..05
    test_ranking.py               # U-RANK-01..03 (score=Σcomponents, clamps, tie-break)
    test_team_gap.py              # U-TEAM-01..02
    test_auth_jwt.py              # U-AUTH-01..02 (expiry, alg pinning, tampered token)
    test_relative_dates.py        # U-FMT-01 (due-today/tomorrow/10-days wording helpers)
  integration/
    test_registration_idempotency.py  # I-REG-01..02
    test_deadline_write.py            # I-DEAD-01 (patch recompute, ownership)
    test_seed_idempotency.py          # I-SEED-01
    test_user_isolation.py            # I-ISOL-01
    test_no_partial_writes.py         # I-AUTH-01
  api/
    test_auth.py                  # A-AUTH-01..03, A-ONBOARD-01
    test_profile_skills.py        # A-SKILL-01 (POST contract; red while frontend drifts)
    test_dashboard.py             # A-DASH-01, A-DEAD-01..02
    test_deadlines.py             # A-DEAD-03..05
    test_events.py                # A-EVT-01..02
    test_opportunities.py         # A-OPP-01..02
    test_registration.py          # A-REG-01..03
    test_tracking.py              # A-TRACK-01
    test_team.py                  # A-TEAM-01..04
    test_assistant.py             # A-ASST-01..09
    test_errors.py                # A-ERR-01..02, A-ASST-08
    test_isolation.py             # A-ISO-01, A-ASST-07
  scripts/
    p1_rerank.py                  # X-P1-01 before/after table for 3 surfaces
    p2_catalogue_delta.py         # M-P2-01 honesty probe (DB edit + revert)
    seed_audit.py                 # X-SEED-02/03
    static_audit.py               # X-RANK-01, X-SECRET-01, X-PII-01, sample-label check
    smoke.py                      # X-SMOKE-01 deployed health/frontend with timings
    cleanup_qa_users.py           # removes QA_RUN_ID rows from the test DB only
  e2e/
    package.json                  # @playwright/test pinned
    playwright.config.ts          # baseURL from env, trace on failure, no retries
    demo-path.spec.ts             # E-ONBOARD-01, E-LOGIN-01, E-SHELL-01, E-P1-01/02, E-REG-01, E-TEAM-01, E-ASST-01, E-CLEAN-01
    states.spec.ts                # E-EMPTY-01/02, E-STATES-01, E-DATES-01, E-DOUBLE-01
    a11y.spec.ts                  # E-A11Y-01 keyboard path
```

**Scope conflict to resolve before 7.2 (flagged, not silently worked around):**

- `frontend/package.json` defines `"test": "vitest run"` but `vitest` is not installed, and component tests would need files inside `frontend/` — outside the 7.2 write scope (`tests/`, `test/`). Therefore **no frontend unit tests are planned**. UI behaviour is covered by L4 E2E and L5 manual checks. If Vitest is wanted, the orchestrator must extend 7.2's scope (or add a task) for `frontend/package.json` + `frontend/src/**/*.test.tsx`; until then `npm test` is a known red command and is **excluded** from the one-command suite.
- `useProfileMutation.ts:13-16` calls `PUT /api/me/skills` then `PUT /api/me`; the frozen contract defines `POST /api/me/skills` (`{skill}`) and `PUT /api/me/profile` (`{skills[],…}`). `A-SKILL-01` and `E-P1-01` are the tests that expose this; owner for the fix is `frontend-developer`/`integration-engineer`, not QA (see §12, R-01).

---

## 7. Acceptance-criteria coverage map (58 rows)

Legend — **Level**: U/I/A/E/M/X (§3). **State now**: `AUTO-NOW` = runnable today; `PLAN` = test to be written in 7.2; `BLOCK-DB` = needs `backend/` + `TEST_DATABASE_URL`; `BLOCK-LIVE` = needs `GROQ_API_KEY`; `BLOCK-DEPLOY` = needs public URLs; `MANUAL` = L5 script; `N/A` = only if the stretch slice ships.

### C0 — Auth, registration, persistence

| AC | Pri | Level | Test ID(s) | The assertion | State now |
| --- | --- | --- | --- | --- | --- |
| AC-C0-01 | R | A+E | `A-ONBOARD-01`, `E-ONBOARD-01` | register 201 → token → `/api/me` returns that email → one event write 200 → dashboard rendered ≤5 s, 0 manual DB edits | BLOCK-DB |
| AC-C0-02 | D | A+E | `A-AUTH-01`, `E-LOGIN-01` | valid login 200 + token; wrong password 401 `INVALID_CREDENTIALS`; no token stored; no 5xx | BLOCK-DB |
| AC-C0-03 | R | A | `A-AUTH-02` | no token → 401, tampered → 401, valid → 200; bearer header only, never query string; envelope shape | BLOCK-DB |
| AC-C0-04 | D | E+A | `E-P1-01`, `A-SKILL-01` | add **Flutter** from the UI, register for the scripted event, hard refresh: skill visible, registration visible as deadline; 0 console errors | BLOCK-DB |
| AC-C0-05 | R | M+E | `M-PERSIST-01`, `E-PERSIST-01` | 4/4: refresh, logout/login, second browser context, API restart/15 min idle; clearing `localStorage` (`sca_token`) keeps server state | MANUAL |
| AC-C0-06 | R | A+I | `A-AUTH-03`, `I-AUTH-01` | duplicate → 409 `EMAIL_TAKEN`; bad email/1-char password → 422 with `details.fields[]`; 0 × 5xx; 0 partial `users` rows | BLOCK-DB |

### C1 — Command center + deadline manager

| AC | Pri | Level | Test ID(s) | The assertion | State now |
| --- | --- | --- | --- | --- | --- |
| AC-C1-01 | D | E+M | `E-SHELL-01`, `M-SHELL-01` | at 1280×800 and 1440×900, ≥3 of 4 types visible without scrolling (deadlines + events + opportunities are rendered; team-ask is reached from cards), each labelled; "Sample content" present | BLOCK-DB |
| AC-C1-02 | D | A+I+E | `A-DEAD-01`, `I-SEED-01`, `E-DEAD-01` | all 4 types present for `aarav`; every row has title, `due_at`, `type`, numeric `urgency.value` | BLOCK-DB |
| AC-C1-03 | D | A+E | `A-DEAD-02`, `E-DEAD-02` | `urgency.components.{days_left,type_weight,load}`, `computed_at`; `reasons` 1–3; DOM/API contain no `NaN`/`undefined`/empty reason | BLOCK-DB |
| AC-C1-04 | R | U+M | `U-URG-01`, `U-URG-02`, `M-RECOMP-01` | recompute top-1 from published weights within ±0.5; halving `days_left` strictly increases value; calculation written into `TEST_REPORT.md` | PLAN |
| AC-C1-05 | R | U+A | `U-URG-03`, `A-DEAD-03` | two deadlines with **equal `due_at`**, different types → order follows `type_weight` (exam 5 > application 4 > assignment 3 > registration 2), not insertion/alphabetical order | BLOCK-DB |
| AC-C1-06 | R | A+M | `A-DEAD-04`, `M-TIME-01` | `PATCH /api/deadlines/{id}` changes `due_at`; next read reorders and recomputes; `computed_at` inside the request window; no restart/cron/trigger | BLOCK-DB |
| AC-C1-07 | R | E+M | `E-DATES-01`, `M-DATES-01` | "due today" / "due in 1 day" / "due in 10 days" match `days_left` buckets after reload; no push/email/SMS claim in UI | BLOCK-DB |
| AC-C1-08 | D | A+E | `A-REG-01`, `E-REG-01` | register → within 5 s a `registration` deadline row with `source{type,id,title}` and urgency appears; card shows registered state | BLOCK-DB |
| AC-C1-09 | R | A+E | `A-DEAD-05`, `E-EMPTY-01` | fresh user: `items: []`, 200 (never 404), honest empty copy, 0 console errors, other tiles usable | BLOCK-DB |

### C2 — Ranked discovery (events + opportunities)

| AC | Pri | Level | Test ID(s) | The assertion | State now |
| --- | --- | --- | --- | --- | --- |
| AC-C2-01 | D | A | `A-EVT-01` | order = `score` desc; ≥2 numeric components + 1–3 reasons per card; top-1 recomputes ±0.5 from `meta.weights` | BLOCK-DB |
| AC-C2-02 | D | A | `A-OPP-01` | all 4 kinds present (internship, competition, scholarship, project); same components/reasons/order contract | BLOCK-DB |
| AC-C2-03 | D | A+E | `A-EVT-02`, `A-OPP-02`, `E-WHY-01` | top-3 "why you" ≤3 factors, each naming a real profile fact; 0 generic-only reasons | BLOCK-DB |
| AC-C2-04 | D | X+E | `X-P1-01`, `E-P1-02` | add Flutter → ≥2 of 3 surfaces change (top-1 change **or** top-3 reorder with delta ≥1.0); Flutter named in ≥1 reason; persists after refresh; no deploy | BLOCK-DB |
| AC-C2-05 | R | M | `M-P2-01` | change one catalogue row's required skill in the DB, reload → ranking changes; revert → prior order; no restart (runs `tests/scripts/p2_catalogue_delta.py`) | BLOCK-DB |
| AC-C2-06 | R | A+E | `A-ISO-01`, `E-EMPTY-02` | fresh user's ranked surfaces differ from `aarav` on ≥2 surfaces; no `aarav` row leaks; honest empty states; 0 × 5xx | BLOCK-DB |
| AC-C2-07 | R | X | `X-RANK-01` | grep/static audit: exactly one ranking module used by every ranked endpoint; 0 per-user literal id/email arrays; components returned | PLAN (backend module absent; script can scan the current tree now) |
| AC-C2-08 | D | A+I+E | `A-REG-02`, `E-DOUBLE-01` | double register → exactly 1 registration + 1 deadline row; repeat returns 200 (`created:false`) or documented 409; no duplicate after refresh | BLOCK-DB |
| AC-C2-09 | R | A+I | `A-TRACK-01` | track → 1 `application` deadline with source link; repeat creates no duplicate; row appears in `/api/deadlines` with urgency | BLOCK-DB |
| AC-C2-10 | R | X | `X-SEED-02` | catalogue ≥12, personas ≥8, canonical skills ≥12; ≥2 items have rank-without>1 **and** rank-with==1 after Flutter; 0 real identities | BLOCK-DB |

### C3 — Grounded AI assistant

| AC | Pri | Level | Test ID(s) | The assertion | State now |
| --- | --- | --- | --- | --- | --- |
| AC-C3-01 | D | A+M | `A-ASST-01`, `M-LIVE-01` | 200 ≤10 s; `mode=live` with provider log/request id; ≥2 citations incl. ≥1 deadline (name+date) and ≥1 opportunity; every `YYYY-MM-DD` token ⊂ `citations[].date`; cited ids exist for that user | BLOCK-LIVE |
| AC-C3-02 | D | A+E | `A-ASST-02`, `E-ASST-01` | ≥1 structured element (`cards[]` non-empty) and the linked card opens the referenced row | BLOCK-DB |
| AC-C3-03 | R | A | `A-ASST-03` | grade question → grounded refusal (`meta.refusal=true`) or clearly marked generic answer; 0 invented numbers/dates; 200, not 5xx | BLOCK-DB |
| AC-C3-04 | D | A+E | `A-ASST-04`, `E-ASST-02` | with `AI_FORCE_FALLBACK=1`/no key: same schema, `mode=fallback`, label **"offline answer"**, ≤2 s; full demo path continues | BLOCK-DB |
| AC-C3-05 | R | A | `A-ASST-05` | 1st turn = 1 provider call; identical 2nd = 0 calls + `cached`; different question = 1 new call; demo run ≤20 calls | BLOCK-LIVE |
| AC-C3-06 | R | A | `A-ASST-06` | joins Thursday exam + Flutter gap: 2 distinct citation ids; repeat answer consistent (same citations / `cached`); not a prompt echo | BLOCK-LIVE |
| AC-C3-07 | R | A+I | `A-ASST-07`, `I-ISOL-01` | `aarav` vs `noor`: each answer cites only that user's ids; 0 cross-user titles/ids | BLOCK-DB |
| AC-C3-08 | R | A | `A-ASST-08` | provider timeout/429/5xx (fake transport) → 200 fallback; DB failure → 503 envelope; 0 stack traces/SQL in body | BLOCK-DB |
| AC-C3-09 | R | M+A | `M-LAT-01`, `A-ASST-09` | 10 rehearsed questions: p90 ≤10 s, 0 turns >15 s; `meta.latency_ms` recorded per turn; two over-budget turns trigger the fallback drill | MANUAL |

### C4 — Missing-skill team builder

| AC | Pri | Level | Test ID(s) | The assertion | State now |
| --- | --- | --- | --- | --- | --- |
| AC-C4-01 | D | A+E | `A-TEAM-01`, `E-TEAM-01` | 2–3 peers ≤3 s; each `covers[]` ≥1 still-missing required skill; `reason` names it; current user excluded | BLOCK-DB |
| AC-C4-02 | D | A+E | `A-TEAM-02`, `E-TEAM-02` | `missing_skills[]` non-empty for the demo target, rendered under "Missing" separately from "Team covers" with real skill names | BLOCK-DB |
| AC-C4-03 | R | U | `U-TEAM-01` | recompute `gain = newly_covered − 0.2×redundant` ±0.5; gap-fillers order above `complementary` peers | PLAN |
| AC-C4-04 | R | X | `X-SEED-03` | ≥8 personas, ≥12 canonical skills; alias collapse (`reactjs`→`React`); 0 real names/emails/phones; sample label present | BLOCK-DB |
| AC-C4-05 | R | A+I | `A-TEAM-03` | identical request twice → identical peers/order (ignoring `meta.computed_at`); repeat creates no write (row counts unchanged) | BLOCK-DB |
| AC-C4-06 | R | A | `A-TEAM-04` | `coverall` → `missing_skills: []` + `message` naming covered set; no invented gap | BLOCK-DB |

### S — Stretch slice (only if built; never claimed if not)

| AC | Pri | Level | Test ID(s) | The assertion | State now |
| --- | --- | --- | --- | --- | --- |
| AC-S-01 | S | A | `A-S-01` | tracked opportunity plan shows deadline + team ask + next action, each linked | N/A |
| AC-S-02 | S | A+M | `A-S-02` | "next 3 moves" each trace to a DB row; no extra LLM call per page load | N/A |
| AC-S-03 | S | — | — | **Not in contract v1** (`API_CONTRACTS.md` §4 excludes manual deadline create) → claim removed, no test | N/A |
| AC-S-04 | S | A+I | `A-S-04` | team-interest row persists 4/4; repeat does not duplicate | N/A |
| AC-S-05 | S | A+E | `A-S-05` | filter/search does not mutate urgency or score; 0-result state honest; clearing restores full list | N/A |
| AC-S-06 | S | A | `A-REG-03` | closed registration → 409 `REGISTRATION_CLOSED`, no row created. **Enforced in v1** (§6.13), so this test is written now even though the AC row is S | BLOCK-DB |

### Platform gates

| AC | Pri | Level | Test ID(s) | The assertion | State now |
| --- | --- | --- | --- | --- | --- |
| AC-G-01 | R | X | `X-SMOKE-01` | `$WEB/` 200; `/health` 200 `db:true`; UTC timestamps; warm repeat ≤3 s | BLOCK-DEPLOY |
| AC-G-02 | R | X | `X-SECRET-01` | 0 `gsk_`/`AIza` in built assets; `.env` git-ignored; network capture has no key in any request/URL/body | AUTO-NOW (re-run on final build) |
| AC-G-03 | R | X+M | `X-PII-01`, `M-SAMPLE-01` | 0 real identities in seeds; synthetic domains only; "Sample content" label visible in UI and README | AUTO-NOW (label/README) + BLOCK-DB (seed scan) |
| AC-G-04 | R | E+M | `E-CLEAN-01`, `M-CONSOLE-01` | full run: 0 console errors, 0 unhandled rejections, 0 red calls (except the labelled forced-failure drill), 0 `undefined`/`NaN` | BLOCK-DB |
| AC-G-05 | R | M | `M-COLD-01` | after ≥15 min idle: first response ≤60 s with a visible waking state; no blank screen | BLOCK-DEPLOY |
| AC-G-06 | R | A | `A-ERR-01`, `A-ERR-02` | 401/404/409/422 all use `{error:{code,message,details,request_id}}`; 0 raw stack traces/SQL in bodies | BLOCK-DB |
| AC-G-07 | R | M | `M-RESEED-01` | reseed twice → row counts unchanged; reseed + green demo ≤5 min; no manual SQL | BLOCK-DB |
| AC-G-08 | R | M | `M-DEMO-01` | two consecutive runs ≤180 s each; no pause >5 s; ≤1 typed data-entry input | MANUAL |
| AC-G-09 | R | E+M | `E-STATES-01`, `M-STATES-01` | loading, empty, error, fallback, cold-start each reachable, labelled, never a blank spinner | BLOCK-DB |
| AC-G-10 | R | M | `M-CLAIMS-01` | every spoken number traces to `RESEARCH.md`/repo output; non-goal answer matches brief; 0 "first/only" claims | MANUAL |
| AC-G-11 | R | E+M | `E-A11Y-01`, `M-A11Y-01` | inputs labelled; primary actions keyboard-reachable in order; urgency conveyed by number/text, not colour alone | BLOCK-DB |
| AC-G-12 | R | M | `M-REPO-01` | public repo loads; ≥1 in-window commit per builder; README on a fresh clone runs the app ≤15 min | MANUAL |

**Totals:** 40 MVP (C0 6, C1 9, C2 10, C3 9, C4 6) + 6 S + 12 G = 58, matching ACCEPTANCE §13. Every row has ≥1 test ID except AC-S-03, which is explicitly not in contract v1 and must not be claimed.

---

## 8. Gate and probe coverage (G1–G8, T1–T6, P1–P12)

| Gate | Measurement in this plan | Test/script | Evidence artifact |
| --- | --- | --- | --- |
| G1 deployed + health | `$WEB/` and `$API/health` with `%{http_code} %{time_total}` | `X-SMOKE-01` | `TEST_REPORT.md` + `VERIFICATION.md` |
| G2 register and use | fresh email → dashboard → 1 write | `A-ONBOARD-01`, `E-ONBOARD-01` | API output + trace |
| G3 persistence 4/4 | refresh, re-login, 2nd browser, API restart | `E-PERSIST-01`, `M-PERSIST-01` | per-check timestamp table |
| G4 grounded AI | live turn, ≥2 DB citations, 0 invented dates | `A-ASST-01`, `M-LIVE-01` | transcript + citations + provider log |
| G5 not hardcoded | P1 + P2 + P3 + static audit | `X-P1-01`, `M-P2-01`, `A-ISO-01`, `X-RANK-01` | before/after table + grep output |
| G6 no secrets/PII | asset grep, `.env` ignore, seed audit | `X-SECRET-01`, `X-PII-01` | grep output |
| G7 repo | public URL, commits, README | `M-REPO-01` | repo URL + commit list |
| G8 demo time | two stopwatch runs | `M-DEMO-01` | timings + recording |

| Probe | Covered by | Probe | Covered by |
| --- | --- | --- | --- |
| P1 profile delta | `X-P1-01`, `E-P1-02` | P7 second device | `E-PERSIST-01`, `M-PERSIST-01` |
| P2 catalogue delta | `M-P2-01` | P8 team logic + seeds | `A-TEAM-01..04`, `X-SEED-03` |
| P3 fresh user | `A-ISO-01`, `E-EMPTY-02` | P9 urgency math | `U-URG-03`, `A-DEAD-03` |
| P4 ungrounded | `A-ASST-03` | P10 time travel | `A-DEAD-04` |
| P5 prompt echo / join | `A-ASST-05`, `A-ASST-06` | P11 claims | `M-CLAIMS-01` |
| P6 provider down | `A-ASST-04`, `E-ASST-02` | P12 scope honesty | `M-CLAIMS-01` |

| Check | Covered by | Notes |
| --- | --- | --- |
| T1 auth | `A-AUTH-01..03` | plus `U-AUTH-01..02` for token internals |
| T2 persistence | `E-PERSIST-01`, `M-PERSIST-01` | 4/4 only |
| T3 ranking computed | `X-P1-01`, `M-P2-01`, `A-ISO-01`, `X-RANK-01` | 3/3 probes required |
| T4 explainable | `U-RANK-01`, `U-URG-01..03`, `A-EVT-01`, `A-TEAM-03`, `M-RECOMP-01` | ±0.5 on ≥2 surfaces |
| T5 AI honesty | `A-ASST-01..04`, `A-ASST-09` | live vs fallback label |
| T6 clean failure | `A-ERR-01..02`, `A-ASST-08` | envelope + 0 stack traces |

---

## 9. Commands

### 9.1 One documented command (planned, task 7.2)

```powershell
cd "C:\Users\DELL\Documents\Default Project"
python tests\run_all.py --profile local
```

`tests/run_all.py` runs, in order, and prints one line per suite with `passed/failed/blocked`:

| # | Suite | Command it orchestrates | Requirement |
| --- | --- | --- | --- |
| 1 | AI unit | `python -m unittest discover -s ai/tests -t .` | none |
| 2 | AI evals | `python -m ai.evals.run_evals` | none |
| 3 | Python unit | `python -m pytest tests/unit -q` | none |
| 4 | Static audits | `python tests/scripts/static_audit.py` | built `frontend/dist` |
| 5 | Integration | `python -m pytest tests/integration -q` | `TEST_DATABASE_URL` |
| 6 | API contract | `python -m pytest tests/api -q` | `TEST_DATABASE_URL` + importable `backend` app |
| 7 | Frontend typecheck | `node frontend\node_modules\typescript\bin\tsc --noEmit -p frontend` | `frontend/node_modules` |
| 8 | Seed audit | `python tests/scripts/seed_audit.py` | seeded `TEST_DATABASE_URL` |
| 9 | E2E (opt-in `--e2e`) | `cd tests/e2e; npx playwright test` | `API_BASE_URL` + `WEB_BASE_URL` + browsers |

Rules:
- Exit code `0` only if every **executed** suite passed; `2` if any suite was `BLOCKED`; `1` on failure. Blocked suites print the missing prerequisite and are never counted as passed.
- No suite may be excluded silently: `run_all.py` prints the full matrix, including `BLOCKED` lines, into `tests/.artifacts/run-summary.json`.
- `test counts` in `TEST_REPORT.md` come from this JSON plus the console output, not from memory.

### 9.2 Individual commands QA will actually type

```powershell
# static audits (runnable now)
python tests\scripts\static_audit.py
Get-ChildItem -Recurse frontend\dist -File | Select-String -Pattern "gsk_|AIza"

# AI suites (runnable now)
python -m unittest discover -s ai/tests -t .
python -m ai.evals.run_evals

# typecheck (runnable now)
cd frontend; node .\node_modules\typescript\bin\tsc --noEmit

# local stack (once backend/ exists)
$env:TEST_DATABASE_URL="postgresql+psycopg://...:...@.../smart_campus_test?sslmode=require"
$env:JWT_SECRET="test-only-secret-32-bytes-minimum-000"
$env:SEED_DEMO_PASSWORD="DemoPass!123"
python -m app.seed                                      # from the backend root used by task 5.1
uvicorn app.main:app --host 127.0.0.1 --port 8000       # from the backend root
python -m pytest tests/unit tests/integration tests/api -q

# E2E
cd tests\e2e; npm ci; npx playwright install chromium; $env:WEB_BASE_URL="http://localhost:5173"; $env:API_BASE_URL="http://localhost:8000"; npx playwright test

# deployed smoke (once URLs exist)
$env:WEB_BASE_URL="https://<vercel-app>.vercel.app"; $env:API_BASE_URL="https://<render-service>.onrender.com"
python tests\scripts\smoke.py
```

### 9.3 What runs **now** vs **blocked** (truthful)

| Suite | Now | Blocker |
| --- | --- | --- |
| AI unit (50 tests) | **RUNNABLE** (observed `Ran 50 tests … OK`) | — |
| AI evals (19 cases) | **RUNNABLE** (observed `19/19`) | — |
| Frontend typecheck | **RUNNABLE** (observed exit `0`) | — |
| Secret grep / sample label / ranking audit | **RUNNABLE** on current tree | must re-run on the final deployed build |
| Scoring math (manual probe, not yet a suite) | **RUNNABLE** — `backend/app/scoring/engine.py` imports and returns `compute_urgency(...) = 18.19` for the contract worked example | test files still to be written in 7.2 |
| Python unit tests for scoring/urgency | **WRITABLE NOW, not written** — `backend/app/scoring` exists and imports | needs `pip install -r backend/requirements.txt` only for DB-touching imports |
| Integration + API contract | **BLOCKED** | `sqlalchemy`/`jose` not installed; `TEST_DATABASE_URL` unset; `dashboard`/`teams`/`assistant` routers missing |
| Seed audit | **BLOCKED** | seed script + `TEST_DATABASE_URL` |
| E2E browser | **BLOCKED** | running API + seeded DB (+ Playwright install) |
| Live-AI evidence (G4) | **BLOCKED** | `GROQ_API_KEY` |
| Deployed gates (G1, cold start, 4/4 persistence, G8 timing) | **BLOCKED** | Vercel/Render deployment |

---

## 10. Evidence standard for `TEST_REPORT.md`

Every run records, before any count:

```text
UTC timestamp:         (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
Commit:                git rev-parse --short HEAD   -> if this fails: "NO_COMMIT (repo has no commits)"
Working tree:          git status --porcelain | Measure-Object -Line   (dirty files count)
Environment:           Windows version, Python version, Node version, browser + version
Command(s):            verbatim, one per suite
Duration:              per suite and total
Counts:                passed / failed / blocked / (skipped only with a named reason)
```

Per failure: test id, expected vs actual, the exact assertion line (`file:line`), and a reproduction command. Verbatim means pasted output, including the `AssertionError` text — not a paraphrase.

Per manual check: `M-*` id, steps executed, observed value, screenshot/log filename, UTC timestamp, who observed. `M-` evidence is accepted only for criteria that are not scriptable (visual viewport, stopwatch, cold start, human recall).

`PASS` requires an executed assertion. `SKIP` is allowed only for AC-S rows whose feature is not built, and must say so. `BLOCKED` is never converted into `PASS` or hidden in an average.

---

## 11. Execution order and time budget (S7→S8)

| Order | Work | Why first | Target |
| --- | --- | --- | --- |
| 1 | `A-SKILL-01` + `E-P1-01` contract/one-click check | Known drift (§6) can silently kill the G5 demo beat | 20 min after backend runs |
| 2 | `U-URG-*`, `U-RANK-*`, `U-TEAM-*` unit suites | Cheapest, catches math regressions before UI time | ≤30 min |
| 3 | `A-AUTH-*`, `A-DEAD-*`, `A-EVT/OPP-*` contract suites | Every D/R row depends on the envelope and ordering | ≤45 min |
| 4 | `X-SEED-02/03` audit + `A-TEAM-*` | P8 and P1 seed gate | ≤20 min |
| 5 | `A-ASST-*` + fallback drill | G4 is release-gating | ≤30 min |
| 6 | `E-*` demo-path spec | Proves the 90 s arc, not just endpoints | ≤30 min |
| 7 | Deployed `X-SMOKE-01`, `M-PERSIST-01`, `M-COLD-01`, `M-DEMO-01` | Only deployed evidence is accepted | S10 |

Engineering budget: full automated suite ≤6 min locally excluding E2E; E2E ≤3 min; deployed smoke ≤2 min. If a suite exceeds its budget, that is reported as a defect, not absorbed.

---

## 12. Risks, assumptions and known issues

| ID | Risk / observed issue | Impact | Owner | Control in this plan |
| --- | --- | --- | --- | --- |
| R-01 | **Contract drift:** `frontend/src/features/profile/useProfileMutation.ts:13-16` calls `PUT /api/me/skills` then `PUT /api/me`; contract says `POST /api/me/skills` and `PUT /api/me/profile` | P1 beat (G5) and profile saves fail with 405/422 on the deployed app | frontend-developer / integration-engineer | `A-SKILL-01` + `E-P1-01` are the first tests written; red result is reported, not worked around |
| R-02 | **"One-click" add is two clicks:** `ProfilePanel.tsx:25-31,42-49` stages a draft chip, then requires "Save profile" | Diverges from AC-C0-04/AC-C2-04 wording and the demo's "one click" claim | frontend-developer | `E-P1-01` asserts the observed interaction count and the reason text; PM decides claim vs fix |
| R-03 | **Non-canonical suggested skill:** `ProfilePanel.tsx:12` suggests `UI/UX design`; catalogue uses `UI Design` | 422 `UNKNOWN_SKILL` on save for a suggested chip | frontend-developer | `A-SKILL-01` covers alias/canonical handling; `E-P1-01` would surface the error toast |
| R-04 | No frontend test runner installed (`npm test` → `'vitest' is not recognized`, exit 1); component tests out of 7.2 scope | No automated unit coverage of UI helpers (`scoreDelta.ts`, `format.ts`) | orchestrator | E2E + manual cover behaviour; scope extension requested if unit tests are wanted |
| R-05 | No git commit (`git rev-parse` fatal) and no deployment | G7/AC-G-12 and all deployed gates unprovable | orchestrator / devops | `TEST_REPORT.md` records `NO_COMMIT`; `M-REPO-01` blocks release claim |
| R-06 | No local Postgres (`psql`/`docker` absent), `TEST_DATABASE_URL` unset | L2/L3/L4 cannot run at all | database-engineer / devops | `conftest.py` fails loudly; suites report `BLOCKED` with the exact missing variable |
| R-07 | `backend/` skeleton landed mid-planning (21 files) but **API is incomplete**: `dashboard`, `teams`, `assistant` routers absent; `sqlalchemy`/`jose` not installed in the current interpreter (`ModuleNotFoundError`) | ~24 of 40 MVP API assertions cannot execute; AC-C1-01/C2-*/C3-*/C4-* remain `BLOCKED` | backend-developer / integration-engineer | §9.3 states the blocker per suite; commands are ready to run the moment the routers + `pip install -r backend/requirements.txt` land |
| R-08 | No `GROQ_API_KEY` | G4 live claim unprovable; fallback is the only path | ai-ml-engineer / orchestrator | `M-LIVE-01` required; degraded mode disclosed, never claimed as AI |
| R-09 | Known AI timeout-budget defect (worst case ~16 s per `PROJECT_STATE.md`) | AC-C3-09 (≤10 s, 0 turns >15 s) can fail | ai-ml-engineer | `A-ASST-09` asserts `meta.latency_ms`; `A-ASST-08` uses `ScriptedTransport` to force timeouts without a key |
| R-10 | Dashboard does not render `team_asks` (`DashboardPage.tsx:133-187`) | AC-C1-01's fourth content type is only reachable via card → "Find teammates" | frontend-developer / PM | `E-SHELL-01` asserts the ≥3-of-4 minimum and records which three are visible; no inflated claim |
| R-11 | Render cold start / Groq 429 on stage | Demo-critical flakiness | devops / ai-ml | `M-COLD-01`, `M-LIVE-01`, fallback drill; timings recorded |
| R-12 | Neon test branch could be mistaken for the demo DB | Data loss during a demo | qa-engineer | `conftest.py` host/db-name guard + `QA_RUN_ID` cleanup script |

Assumptions carried from the frozen docs (not re-litigated here): endpoint names/fields from `API_CONTRACTS.md`; urgency weights `exam 5 / application 4 / assignment 3 / registration 2` with `load = 0.5×min(open,20)` and `base = type_weight / max(days_left, 0.25)`, `value = base×10 + load`; team `gain = newly_covered − 0.2×redundant`; seeded catalogue is data, not a recommendation.

---

## 13. Self-check of this plan

| Requirement | Where | Status |
| --- | --- | --- |
| Unit, integration, API and E2E levels defined with tooling | §3, §6 | ✅ |
| All 58 AC rows mapped to ≥1 test or an explicit "not in contract" note | §7 (40 MVP + 6 S + 12 G) | ✅ (AC-S-03 explicitly excluded) |
| Demo-critical paths (D rows) covered by automated tests where scriptable | §7 D rows + §11 order | ✅ (visual/timed items are scripted `M-` checks) |
| Gates G1–G8 and probes P1–P12 mapped | §8 | ✅ |
| One documented command exists in the plan, with per-level commands | §9.1, §9.2 | ✅ |
| Environments, env vars and seed needs specified | §4, §5 | ✅ |
| Pass/fail/blocked evidence rules explicit, no silent skips | §10, §9.1 | ✅ |
| What runs now vs needs env/deploy stated from observation | §2, §9.3 | ✅ |
| Determinism and data-reset rules | §4.2, §5 | ✅ |
| Known defects/risks named with owner, not hidden | §12 | ✅ |
| No pass claim made in this document | throughout | ✅ |
