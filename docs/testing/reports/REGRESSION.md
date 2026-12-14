# Regression report — task 8.2

Re-run of the full suite after the 8.1 defect close-out (BUG-001…BUG-009). Same environment as
`TEST_REPORT.md`: Windows 11, Python 3.11.3, Node v24.20.0, pytest 9.2.0, PostgreSQL 18 on
`127.0.0.1:55432`, uvicorn on `127.0.0.1:8000`.

Run window: 2026-12-12T18:45Z–18:52Z.

## 1. Result

| Check | Command | Observed | Verdict |
| --- | --- | --- | --- |
| API/unit suite | `python -m pytest tests -q` | `57 passed in 12.69s` | **PASS** |
| AI unit suite | `python -m unittest discover -s ai/tests -t .` | `Ran 88 tests` → `OK` | **PASS** |
| AI evals | `python -m ai.evals.run_evals` | `19/19 cases pass, 0 failed` | **PASS** |
| E2E demo path | `integration/run_e2e.ps1` | `13/13 steps, 43 calls, blocked=0 skipped=0`, exit 0 | **PASS** |
| Route audit | `python integration/audit_routes.py` | `MISMATCHES (0)` | **PASS** |
| Static audit | `python tests/scripts/static_audit.py` | `RESULT: PASS (5/5)` | **PASS** |
| P1 proof | `python tests/scripts/p1_rerank.py` | `+30.0` both surfaces, ranks `4->2`, `5->3` | **PASS** |
| DB cleanliness | `cleanup_qa.py --apply` then counts | `users=3 deadlines=8 registrations=1` | **PASS** |

No test failed, none was skipped, and no check was retried until green. `pytest` reports zero
failures in both the unit and DB markers, so the fixes did not regress either layer.

**New P0/P1 regressions: none.**

## 2. Defect → guard matrix (all green on this run)

| Defect | Guarding test | This run |
| --- | --- | --- |
| BUG-001 seed constraint | `python -m app.seed` twice + DB counts | seed counts intact (`3/14/8/6/6/8/1`) |
| BUG-002 login prefill | manual browser + E2E step 3 | E2E login 200 |
| BUG-003 AI budget | `ai/tests/test_budget.py`, `test_degradation.py` | 88 tests OK |
| BUG-004 auth 401 | `tests/test_unit_auth.py`, E2E step 4, all 40 DB tests | 57 passed |
| BUG-005 profile routes | `integration/audit_routes.py`, `tests/test_api_rerank.py` | 0 mismatches, rerank +30 |
| BUG-006 early-return headers | `tests/test_api_errors.py`, E2E step 13 | passed |
| BUG-007 405 allowed list | `tests/test_api_errors.py`, E2E step 13 | passed |
| BUG-008 team target_type | `tests/test_api_teams.py` | passed |
| BUG-009 E2E residue | `integration/cleanup_qa.py` | 1 account removed, counts restored |

## 3. Changed files since the last full run

- `backend/app/routers/teams.py` — enum validation for `target_type` (BUG-008).
- `integration/cleanup_qa.py` — harness-account cleanup (BUG-009).
- `integration/EXTERNAL_APIS.md`, `integration/README.md` — docs only.
- `tests/scripts/p1_rerank.py`, `tests/scripts/static_audit.py` — verification tooling.
- `docs/testing/bugs/BUG_LOG.md`, `DEFECT_CLOSEOUT.md`, `TEST_REPORT.md` — docs.

Only `teams.py` changes runtime behaviour; it is covered by the new 422 assertion and by E2E
step 12 (valid target 200, unknown id 404, missing param 422).

## 4. Residual risk

| Risk | Status |
| --- | --- |
| Live Groq path | **UNVERIFIED** — no key; fallback is what the demo shows |
| Deployed environment | **UNVERIFIED** — no deployment exists |
| Browser automation | manual single run only |
| Load/performance | not measured |
| Cross-browser / API-restart persistence | not run |

These are the same blockers listed in `TEST_REPORT.md` §7 and
`docs/testing/bugs/DEFECT_CLOSEOUT.md` §3. They are prerequisites, not regressions.

## 5. Commands (copy/paste)

```powershell
$env:TEST_DATABASE_URL="postgresql+psycopg://postgres@localhost:55432/campus_test"
$env:JWT_SECRET="0123456789abcdef0123456789abcdef0123456789abcdef"
python -m pytest tests -q
python -m unittest discover -s ai/tests -t .
python -m ai.evals.run_evals
python tests\scripts\static_audit.py
.\integration\run_e2e.ps1
python integration\audit_routes.py
python integration\cleanup_qa.py --apply
```
