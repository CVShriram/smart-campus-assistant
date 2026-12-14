# Bug Log — Smart Campus Assistant

Real defects found while running the stack, with reproduction and evidence.

## BUG-001 — Seed fails on Postgres: `deadlines_source_pair_chk` violation

Status: **fixed**.

- Found: 2026-12-11, first real migration + seed run against isolated PostgreSQL 18 (port 55432).
- Severity: P0 (blocks DB seeding, so blocks every DB-backed demo path and test).
- Area: `backend/app/seed.py` (data), `docs/database/migrations/001_initial_schema.sql` (constraint).
- Reproduction: from `backend/` with `DATABASE_URL=postgresql+psycopg://postgres@localhost:55432/campus`,
  `JWT_SECRET=<32+ chars>`, `SEED_DEMO_PASSWORD=DemoPass!123`, run `python -m app.seed`.
- Observed: `sqlalchemy.exc.IntegrityError ... violates check constraint "deadlines_source_pair_chk"`,
  `DETAIL: Failing row contains (..., source_type=seed, source_id=NULL, ...)`, `SEED FAILED`.
- Root cause: the migration enforces `(source_type IS NULL AND source_id IS NULL) OR (both NOT NULL)`, but seven
  seeded standalone deadlines used `source_type="seed"` with `source_id=None`.
- Fix: standalone seeded deadlines now use `source_type=None` (`is_sample=true` marks them); the event-linked
  deadline keeps `source_type="event"` + `source_id`.
- Verification: `python -m app.seed` -> `Seed complete.` users 3, skills 14, personas 8, events 6,
  opportunities 6, deadlines 8, registrations 1; a second run gives identical counts (idempotent).

## BUG-002 — Demo login prefill does not match seeded users

Status: **fixed**.

- Found: 2026-12-11, frontend vs seed-manifest audit.
- Severity: P0 for the demo (one-click demo login fails with "invalid credentials").
- Observed: frontend prefilled `aarav@demo.campus.test` / `password123`; seed uses
  `aarav.demo@campus.example.edu` with `SEED_DEMO_PASSWORD` (default `DemoPass!123`).
- Fix: `frontend/src/pages/LoginPage.tsx` prefill now the canonical seeded pair.
- Verification: seeded user row exists (`users` = 3); login exercised by `integration/e2e_smoke.py` (5.3) and
  API tests (7.2).

## BUG-003 — AI timeout budget can exceed the 10s product budget

Status: fixed (task 6.1).

- Found: 2026-12-11 during S5.4 review.
- Severity: P1 (latency/UX; fallback still answers).
- Observed: each layer applied its own timeout, worst case ~16s vs the 10s request budget.
- Fix: one monotonic deadline created per request (`ai/budget.py`), remaining budget clamped, timeout
  escalates to labelled fallback with reason `timeout`. Regression tests in `ai/tests/test_budget.py`
  and `ai/tests/test_degradation.py`; `python -m unittest discover -s ai/tests -t .` -> 88 tests OK.

## BUG-004 — Every authenticated endpoint returned 401

Status: fixed, found by the first real E2E run.

- Severity: P0 (login worked but the whole app was unusable: `/api/me`, dashboard, assistant, events…).
- Area: `backend/app/auth.py:51`.
- Observed: `GET /api/me` -> 401 right after `POST /api/auth/login` -> 200. Reproduced the decode:
  `TypeError: decode() got an unexpected keyword argument 'leeway'` — `python-jose` takes leeway inside
  `options`, not as a keyword. The `TypeError` was caught by `except (JWTError, ValueError, TypeError)`
  and turned into 401.
- Fix: `options={"require": [...], "leeway": 30}`.
- Verification: login 200 -> `/api/me` 200; full E2E 13/13.

## BUG-005 — Profile save used routes that do not exist

Status: fixed.

- Severity: P1 (profile edit is the P1 rerank proof; saving in the UI always failed).
- Area: `frontend/src/features/profile/useProfileMutation.ts`.
- Observed: `PUT /api/me/skills` (backend: `POST /api/me/skills`, no PUT) and fallback `PUT /api/me`
  (backend: `GET /api/me` only). Route audit reported 2 METHOD_MISMATCH rows.
- Fix: single call to the contract route `PUT /api/me/profile` with `{skills, interests}`.
- Verification: route audit 0 mismatches; browser test added Flutter, saved, and the dashboard re-ranked
  (`Campus Flutter Buildathon` moved up, `▲+30`), no console errors.

## BUG-006 — 415/413 responses skipped X-Request-ID

Status: fixed.

- Severity: P3 (observability contract), found by E2E step 13.
- Observed: the request-context middleware returned early for oversized/non-JSON bodies, before adding
  `X-Request-ID`/`X-API-Version`, while the envelope body had its own request id.
- Fix: `decorate()` applied to early returns in `backend/app/main.py`.

## BUG-007 — 405 `details.allowed` was always empty

Status: fixed.

- Severity: P3, found by E2E step 13.
- Observed: handler read `exc.headers.get("allow")`; Starlette sends `Allow`, so the list was lost.
- Fix: case-insensitive header lookup in `backend/app/errors.py`; E2E now asserts `allowed` contains GET.

## BUG-008 — Invalid `target_type` returned 404 instead of a field-scoped 422

Status: fixed.

- Severity: P3 (contract consistency), found while writing `tests/test_api_teams.py`.
- Observed: `GET /api/teams/suggest?target_id=<valid>&target_type=bogus` fell through to the
  target lookup and returned `404 TEAM_TARGET_NOT_FOUND` with only `target_id` in `details`.
- Impact: a client typo looked like a missing record; `API_CONTRACTS.md` lists `422` for this route.
- Fix: validate the enum before the lookup in `backend/app/routers/teams.py` →
  `422 VALIDATION_ERROR` with `details.fields=[{field:"target_type", issue:"invalid_enum"}]`.
- Verification: `tests/test_api_teams.py::test_team_validation_and_auth` (57-test suite green);
  E2E step 12 still passes (valid target 200, unknown id 404, missing param 422).

## BUG-009 — E2E runs left throw-away accounts in the demo database

Status: fixed.

- Severity: P3 (data hygiene; not user-visible during a single demo).
- Observed after repeated E2E runs: `users=11 deadlines=20 registrations=13` in `campus`
  instead of the seeded `users=3 deadlines=8 registrations=1`. The harness registers
  `fresh.qa+<run>@campus.example.edu` and account deletion is out of v1.
- Fix: `integration/cleanup_qa.py` (dry-run by default, `--apply` to delete) matches only the
  harness pattern, refuses `*_test` databases, and never matches the three seeded demo accounts.
  Rows cascade via `ON DELETE CASCADE`.
- Verification: dry run listed 8 accounts; `--apply` deleted 8; counts returned to
  `users=3 deadlines=8 registrations=1`.


