# Defect close-out — task 8.1

Scope: every blocking or demo-critical defect found during the build, with reproduction, root
cause, fix and the check that now guards it. Details live in `BUG_LOG.md`; this file is the
close-out index QA can verify without reading the whole log.

## Status summary

| ID | Severity | Area | Status | Guard |
| --- | --- | --- | --- | --- |
| BUG-001 | P1 | seed / DB constraint | fixed | `python -m app.seed` twice, idempotent |
| BUG-002 | P2 | login UX | fixed | manual browser + E2E login |
| BUG-003 | P1 | AI latency budget | fixed | `ai/tests/test_budget.py`, `test_degradation.py` |
| BUG-004 | P0 | auth (all protected routes) | fixed | `tests/test_unit_auth.py`, E2E step 4, 57-test suite |
| BUG-005 | P1 | frontend→API contract | fixed | `integration/audit_routes.py` (0 mismatches), browser save |
| BUG-006 | P3 | observability headers | fixed | E2E step 13, `tests/test_api_errors.py` |
| BUG-007 | P3 | 405 body | fixed | E2E step 13, `tests/test_api_errors.py` |
| BUG-008 | P3 | team target validation | fixed | `tests/test_api_teams.py::test_team_validation_and_auth` |
| BUG-009 | P3 | demo data hygiene | fixed | `integration/cleanup_qa.py` dry run/apply |

No open code defect is known as of 2026-12-12. The remaining blockers are **environmental**,
not defects (§3).

## P0 — BUG-004: every authenticated request returned 401

- **Where:** `backend/app/auth.py` token decoder.
- **Repro:** `POST /api/auth/login` → 200, then `GET /api/me` with the returned bearer → 401.
- **Root cause:** `python-jose` `jwt.decode()` does not accept `leeway=` as a keyword. The
  resulting `TypeError` was caught by `except (JWTError, ValueError, TypeError)` and converted
  into `UNAUTHORIZED`, hiding the real cause. Every route with `Depends(get_current_user)`
  failed, so the app was unusable after login.
- **Fix:** pass leeway inside `options={"leeway": 30}`.
- **Verification:** login → `/api/me` 200; `tests/test_unit_auth.py` asserts expired-inside-skew
  is accepted and expired-beyond-skew is rejected; E2E step 4 passes.

## P1 — BUG-005: profile save called routes that do not exist

- **Where:** `frontend/src/features/profile/useProfileMutation.ts`.
- **Repro:** edit skills in the UI and save → 405/404; route audit reported 2 `METHOD_MISMATCH`.
- **Root cause:** the mutation called `PUT /api/me/skills` (backend: `POST`) and fell back to
  `PUT /api/me` (backend: `GET` only). The contract route is `PUT /api/me/profile`.
- **Fix:** single `PUT /api/me/profile` with `{skills, interests}`; canonical `UI Design`
  suggestion (BUG-005/UI/UX alias).
- **Verification:** route audit `MISMATCHES (0)`; browser test added Flutter, saved, and the
  dashboard re-ranked (`▲+30`, rank 4→2); `tests/test_api_rerank.py` guards the API side.

## P1 — BUG-001: seed violated `deadlines_source_pair_chk`

- **Repro:** `python -m app.seed` on a fresh schema → constraint violation, partial data.
- **Root cause:** standalone deadlines were inserted with a `source_type` but no `source_id`;
  the schema requires both or neither.
- **Fix:** `backend/app/seed.py` uses `source_type=None` for standalone rows.
- **Verification:** seed run twice; counts stable (`users=3 skills=14 personas=8 events=6
  opportunities=6 deadlines=8 registrations=1`), no error.

## P1 — BUG-003: AI timeout budget could reach ~16 s

- **Repro:** force slow provider responses in `ai/tests/test_degradation.py`; each layer applied
  its own timeout.
- **Root cause:** independent timeouts in transport, retry and service.
- **Fix:** one monotonic `RequestBudget` per turn; every wait is clamped to the remaining budget;
  exhaustion yields the labelled fallback instead of another attempt.
- **Verification:** `ai/tests/test_budget.py` + `test_degradation.py`; 88 tests OK.

## P3 — BUG-006 / BUG-007 / BUG-008 / BUG-009

- **BUG-006:** early 413/415 returns skipped the request-context decorator. Fixed with
  `decorate()` in `backend/app/main.py`; asserted by `test_api_errors.py` and E2E step 13.
- **BUG-007:** 405 handler read `allow` instead of `Allow`. Fixed with a case-insensitive header
  lookup; `details.allowed` now contains `GET`.
- **BUG-008:** `target_type=bogus` returned 404. Fixed with an enum validation before lookup →
  422 with `details.fields[0].field == "target_type"`.
- **BUG-009:** repeated E2E runs left `fresh.qa+...` accounts. Fixed with
  `integration/cleanup_qa.py`; the database was cleaned back to the seeded counts.

## 2. Regression evidence after all fixes

```text
pytest tests -q                     -> 57 passed in 12.59s
python -m unittest discover ai/tests -> Ran 88 tests ... OK
python -m ai.evals.run_evals        -> OFFLINE RESULT: 19/19 cases pass, 0 failed
integration/run_e2e.ps1             -> 13/13 steps, 43 calls, exit 0
python integration/audit_routes.py  -> MISMATCHES (0)
python tests/scripts/static_audit.py-> PASS (5/5)
tsc --noEmit / vite build           -> exit 0 / built
```

## 3. Open blockers (not code defects)

| Blocker | Impact | Needs |
| --- | --- | --- |
| No `GROQ_API_KEY` | live AI answer, citations from the model, provider latency/cost unproven | a key in the Render environment (never committed) |
| No deployment | G1/G4 deployed gates, cold start, public URL, persistence in production | approval + Vercel + Render + Neon `DATABASE_URL` |
| `NO_COMMIT` | G7 (public repo, commit history) | initial commit and remote (approval required) |
| No automated browser suite | UI ACs covered by one manual run only | Playwright task if time allows |
| No load/performance test | no benchmark claims | out of scope for the 24 h MVP |

## 4. Demo-day guardrails

1. Run `python integration/cleanup_qa.py --apply` before the demo (removes harness accounts).
2. Confirm `GET /health` shows `db:true`; if `llm.configured=false`, say "offline grounded mode"
   out loud — never claim a live model.
3. Keep the fallback drill ready: disconnect the network and re-ask; the answer must still cite
   the student's own deadlines.
4. Re-run `integration/run_e2e.ps1` after any last-minute code change; a red run means revert,
   not "it will probably work".
