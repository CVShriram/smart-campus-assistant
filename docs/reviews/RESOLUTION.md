# Resolution record — task 9.3

Every finding from `docs/security/SECURITY_REPORT.md` (SEC-01…SEC-11) and
`docs/reviews/CODE_REVIEW.md` (CR-01…CR-14), with its resolution, the guard that now
protects it, and the residual risk accepted by the owner. Evidence is from this machine
on 2026-12-13 after the changes; commands are copy/pasteable.

## 1. Stack changes (dependency findings)

| Before | After | Why |
| --- | --- | --- |
| `python-jose[cryptography]==3.3.0` | `PyJWT==2.15.0` | python-jose 3.3.0 → 6 advisories; even 3.5.0 kept 1 open, and its `ecdsa` dependency had no fix. HS256 + required claims map directly to PyJWT. |
| `fastapi==0.115.6` (starlette 0.41.3) | `fastapi==0.168.0` (starlette 1.10.0) | 14 starlette advisories (request parsing/DoS classes). |
| `python-multipart==0.0.20` | removed | 12 advisory entries and no route uses forms/uploads. |
| `python-dotenv==1.0.1` | `python-dotenv==1.2.2` | PYSEC-2026-2270. |
| `react-router-dom@^6.28.0` | `react-router-dom@7.18.7` | 4 advisories incl. open redirect, ReDoS and SSR constructor injection. |

Notes:
- The PyJWT migration touched `backend/app/auth.py` (decode now takes `leeway=` directly and
  `InvalidTokenError`) and the auth unit tests. Behaviour is unchanged: fixed HS256, required
  `sub/exp/iat/typ/iss`, issuer check, 30 s skew. The BUG-004 regression test still passes.
- FastAPI 0.168 stores included routers as lazy `_IncludedRouter` wrappers, so
  `integration/audit_routes.py` now flattens `original_router.routes`. Without that the audit
  saw only the 4 app-level routes; with it the audit is back to `MISMATCHES (0)`.

## 2. SEC findings

| ID | Resolution | Guard / evidence |
| --- | --- | --- |
| SEC-01 react-router advisories | **Fixed**: 7.18.7, rebuilt | `npm audit --omit=dev` → `found 0 vulnerabilities`; `tsc --noEmit` 0; `vite build` 0 |
| SEC-02 starlette advisories | **Fixed**: FastAPI 0.168 / Starlette 1.10 | `pip-audit` clean; 62 tests + E2E green |
| SEC-03 missing security headers | **Fixed**: middleware adds `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, CSP; HSTS only when production | live `curl -D -` shows all five; `tests/test_security_hardening.py::test_security_headers_on_health_and_api_errors` (also covers the early 413 path) |
| SEC-04 no auth rate limit | **Fixed**: `backend/app/ratelimit.py` sliding window; login 10/min per IP+email, register 5/min per IP; 429 + `Retry-After` | live: 11th login → `429`, `retry-after: 60`, `RATE_LIMITED`; tests for both limiters |
| SEC-05 python-jose advisories | **Fixed**: replaced with PyJWT 2.15.0 | `pip-audit` clean; auth tests/E2E pass |
| SEC-06 ecdsa no-fix advisory | **Removed**: dependency dropped with python-jose | `pip-audit` clean |
| SEC-07 24 h token in localStorage | **Accepted (demo)** | owner: security-engineer. Production follow-up: short-lived access + refresh or httpOnly cookie. Documented in the security report. |
| SEC-08 public `/docs` and `/openapi.json` | **Fixed**: `docs_url`/`openapi_url` are `None` when `APP_ENV=production` | code path `_PROD` in `backend/app/main.py`; dev keeps docs |
| SEC-09 assistant failures unlogged | **Fixed**: warning with exception class + request id, never the question/answer | `backend/app/routers/assistant.py` (3 guarded paths) |
| SEC-10 unused python-multipart | **Fixed**: removed | `grep Form(/UploadFile` → none; tests pass |
| SEC-11 demo password default | **Fixed**: seed refuses to run in production without explicit `SEED_DEMO_PASSWORD` | `backend/app/seed.py` `SystemExit` guard |

## 3. CR findings

| ID | Resolution | Guard / evidence |
| --- | --- | --- |
| CR-01 duplicated deadline serialisation | **Fixed**: one `backend/app/serializers.py::serialize_deadline`; both deadline and dashboard routers import it | `test_deadline_shape_is_identical_on_list_and_dashboard` asserts byte-identical dicts |
| CR-02 dashboard swallowed `team_asks` errors | **Fixed**: `logger.warning(..., request_id)` then degraded list | code review; dashboard returns 200 with `team_asks` intact on the happy path (E2E step) |
| CR-03 assistant swallowed errors | **Fixed**: same logging discipline (SEC-09) | as above |
| CR-04 dead locals in scoring engine | **Fixed**: removed `user_covers`, dead `redundant`/`redundant_count` duplicate, `best_newly/best_gain/best_redundant`, `_redundant_count` | `pyflakes backend/app` clean; P1 rerank unchanged (`+30.0`, 4→2 / 5→3) |
| CR-05 `if False` scaffolding | **Fixed**: both fragments removed from `tests/conftest.py` | 62 tests green |
| CR-06 ~20 unused imports | **Fixed**: `pyflakes backend/app ai` now exits 0 (scoring `__all__` marks intentional re-exports) | command below |
| CR-07 `cors_origins: list[str] = None` | **Fixed**: `tuple[str, ...] = ()`, `Settings.is_production` helper | `test_production_flag_and_cors_tuple` |
| CR-08 duplicated CORS default | **Fixed**: only `config.get_settings()` builds origins; `main.py` reads them | `test_production_flag_and_cors_tuple` |
| CR-09 `catch (err: any)` | **Fixed**: `messageOf(err: unknown)` in `lib/errors.ts`, used in 3 call sites | `tsc --noEmit` 0 |
| CR-10 dead `test`/`lint` scripts | **Fixed**: removed uninstalled `vitest`/`eslint` scripts; `npm run check` = `tsc --noEmit` | `package.json` |
| CR-11 hardcoded demo prefill | **Fixed**: prefill only when `VITE_DEMO_MODE==='true'`, or in dev unless explicitly `false` | `LoginPage.tsx`; `.env.example` documents the flag; `vite build` 0 |
| CR-12 950-line E2E file | **Accepted (demo)** | owner: qa-engineer. Works deterministically; split after the hackathon. |
| CR-13 tolerant `urgency` union type | **Accepted (defensive)** | owner: frontend-architect. API returns `{value, components}`; the tolerance is a cheap safety net during the demo. |
| CR-14 `get_settings()` per request | **Fixed**: `@lru_cache(maxsize=1)` | auth tests + E2E pass |

## 4. Verification run (after all 9.3 changes)

```text
$ python -m pytest tests -q
62 passed, 1 warning in 15.52s

$ python -m unittest discover -s ai/tests -t .
Ran 88 tests ... OK

$ python -m ai.evals.run_evals
OFFLINE RESULT: 19/19 cases pass, 0 failed

$ integration/run_e2e.ps1
steps: 13  passed=13 failed=0 blocked=0 skipped=0  http_calls=43

$ python integration/audit_routes.py
MISMATCHES (0)

$ python tests/scripts/static_audit.py
RESULT: PASS (5/5 static checks)

$ python tests/scripts/p1_rerank.py
RESULT: PASS - both surfaces re-ranked ... (rank 4->2 and 5->3, +30.0)

$ python -m pyflakes backend/app ai
(no output, exit 0)

$ python -m pip_audit -r backend/requirements.txt
No known vulnerabilities found

$ npm audit --omit=dev   (frontend/)
found 0 vulnerabilities

$ tsc --noEmit     -> exit 0
$ vite build       -> built in 1.84s, exit 0
```

Live observations:

```text
GET /health -> 200 with
  x-content-type-options: nosniff
  x-frame-options: DENY
  referrer-policy: no-referrer
  permissions-policy: geolocation=(), microphone=(), camera=()
  content-security-policy: default-src 'none'; frame-ancestors 'none'; base-uri 'none'

11th failed login for one IP+email ->
  HTTP/1.1 429 Too Many Requests
  retry-after: 60
  {"error":{"code":"RATE_LIMITED", ...}}
```

## 5. Residual risk accepted

| Risk | Owner | Follow-up |
| --- | --- | --- |
| 24 h bearer token in `localStorage`, no revocation (SEC-07) | security-engineer | short-lived token + refresh / httpOnly cookie before real users |
| In-process rate limits reset on restart and are per worker (SEC-04) | devops-engineer | edge/platform rate limit at deploy (Render/Vercel) |
| E2E remains a single 950-line script (CR-12) | qa-engineer | split into lib/fixtures/steps after the hackathon |
| `urgency` union type stays tolerant (CR-13) | frontend-architect | tighten when a second consumer exists |
| No TLS/WAF verified yet | deployment-engineer | verify in 10.3/10.4 after deploying |
