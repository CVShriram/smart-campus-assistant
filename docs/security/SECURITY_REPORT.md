# Security audit — Smart Campus Assistant

Task 9.1. Performed on the local codebase and the running stack on 2026-12-12/13. Every
finding below is reproducible with the command shown; nothing is assumed. Severity uses
`Critical / High / Medium / Low / Info` and reflects **this app's** exposure (a JWT-bearing SPA
+ JSON API), not a generic library score.

## 0. Scope and method

| Area | What was checked | How |
| --- | --- | --- |
| Secrets | source, docs, built bundle, git index | `tests/scripts/static_audit.py`, `git ls-files`, manual grep |
| AuthN/AuthZ | JWT creation/validation, password hashing, object ownership | code review of `backend/app/auth.py`, routers; 57-test suite |
| Input handling | validation, body limits, SQL construction, prompt injection | `schemas.py`, `repo.py`, `ai/guardrails.py`, tests |
| Dependencies | Python + npm advisories | `pip-audit -r backend/requirements.txt`, `npm audit --omit=dev` |
| Transport/headers | live response headers, CORS preflight | `curl.exe -i`, `OPTIONS` from allowed + disallowed origins |
| Data exposure | PII/logging, token storage, error bodies | `ai/observability.py`, `frontend/src/lib/storage.ts`, error handler |
| AI-specific | key handling, cache isolation, refusal path | `ai/*`, `ai/tests/test_guardrails.py` |

Environment: Windows 11, Python 3.11.3, Node v24.20.0, uvicorn `127.0.0.1:8000`, PostgreSQL 18.
Not tested: the deployed environment (does not exist yet), TLS termination, WAF/CDN, Render/Vercel
platform settings.

## 1. Findings (severity ordered)

| ID | Severity | Finding | Where | Fix |
| --- | --- | --- | --- | --- |
| SEC-01 | **High** (library) / Low (this app) | `react-router-dom@6.x` has 4 advisories: open redirect via backslash/tab in `Link`/`useNavigate`, SSR hydration constructor injection, ReDoS in `matchPath` | `frontend/package.json` (`^6.28.0`) | upgrade to `react-router-dom@7.18.7`; rebuild + browser smoke |
| SEC-02 | **Medium** | `starlette 0.41.3` (via `fastapi 0.115.6`) reports 14 advisory entries; several are request-parsing/DoS classes relevant to a public API | `backend/requirements.txt:1` | upgrade FastAPI to a release on Starlette ≥ 0.49; re-run 57 tests + E2E |
| SEC-03 | **Medium** | No security headers on any response: no `X-Content-Type-Options`, `X-Frame-Options`/`frame-ancestors`, `Referrer-Policy`, `Permissions-Policy`, CSP or HSTS | `backend/app/main.py:44-52` (`decorate`) | add headers in the same middleware; HSTS only when `APP_ENV=production` |
| SEC-04 | **Medium** | Auth endpoints have no rate limit; unlimited password attempts per IP/email | `backend/app/routers/auth.py:44-62` | add an in-process sliding-window limiter (like `ai/cache.py`) keyed by IP+email, 429/`Retry-After` |
| SEC-05 | **Medium** | `python-jose 3.3.0` has 6 advisory entries (algorithm confusion, JWT bomb). Fixed algorithms + required claims reduce exploitability, but the version is unsupported | `backend/requirements.txt:5` | upgrade to `python-jose 3.4.0` (or migrate to PyJWT) |
| SEC-06 | Low | `ecdsa 0.19.2` reports 1 advisory (2 entries) with no fixed version; pulled transitively by `python-jose[cryptography]`; the app only signs HS256, so ECDSA code is never exercised | transitive | accept with rationale, or drop by moving to PyJWT |
| SEC-07 | Low | JWT lifetime is 24 h, stored in `localStorage`, no server-side revocation/logout | `backend/app/config.py:32`, `frontend/src/lib/storage.ts:1-11` | accepted for the demo; document. For production: short-lived token + refresh, or httpOnly cookie |
| SEC-08 | Low | `/docs` and `/openapi.json` are publicly served | `backend/app/main.py:16` | set `docs_url=None` when `APP_ENV=production` |
| SEC-09 | Low | Assistant catches every exception and returns a 200 fallback **without logging the error**, hiding outages | `backend/app/routers/assistant.py:126-133` | log `error_class` + request id (no question/answer), keep the safe fallback |
| SEC-10 | Info | `python-multipart` is declared but no route uses forms/uploads | `backend/requirements.txt:9` | remove the dependency (also drops 12 advisory entries) |
| SEC-11 | Low | Demo password has a default (`DemoPass!123`) when `SEED_DEMO_PASSWORD` is unset; running the seed in production would create known credentials | `backend/app/config.py:20`, `backend/app/seed.py:145` | refuse to seed demo users when `APP_ENV=production` and no explicit password |

No **Critical** finding. No secret, no SQL injection, no broken object-level authorization and no
prompt-injection bypass was found.

## 2. Evidence

### 2.1 Secrets and bundle scan

```text
PASS  no secrets in source/build: clean
PASS  .env ignored: ignored=True, tracked=none
```

`static_audit.py` excludes only the documented fake keys (`gsk_test…`) used by the redaction
tests. `.env` is ignored and no `.env` file is tracked. No key appears in `frontend/dist`.

### 2.2 Dependency audit

```text
$ python -m pip_audit -r backend/requirements.txt
Found 36 known vulnerabilities in 5 packages

python-jose     3.3.0   fix 3.4.0
python-multipart 0.0.20 fix 0.0.22 / 0.0.26 / 0.0.27 / 0.0.30 / 0.0.31
python-dotenv   1.0.1   fix 1.2.2
starlette       0.41.3  fix 0.47.2 / 0.49.1 / 1.0.1 / 1.1.0 / 1.3.0 / 1.3.1
ecdsa           0.19.2  no fix available
```

(The tool counts 36 advisory entries; the same ID appears more than once when multiple fix
ranges exist, e.g. `python-multipart`'s 12 entries are 6 unique IDs.)

```text
$ npm audit --omit=dev
2 vulnerabilities: 1 high (react-router), 1 moderate (react-router-dom)
fix: react-router-dom 7.18.7 (semver major)
```

### 2.3 CORS (live)

Allowed origin:

```text
$ curl -i -X OPTIONS http://127.0.0.1:8000/api/me \
    -H "Origin: http://localhost:5173" -H "Access-Control-Request-Method: GET"
HTTP/1.1 200 OK
access-control-allow-origin: http://localhost:5173
access-control-allow-credentials: true
access-control-allow-methods: DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT
```

Disallowed origin:

```text
$ curl -i -X OPTIONS http://127.0.0.1:8000/api/me \
    -H "Origin: https://evil.example" -H "Access-Control-Request-Method: GET"
HTTP/1.1 400 Bad Request
Disallowed CORS origin
```

Verdict: the allowlist works; wildcard reflection is **not** present. `allow_credentials=true`
with an explicit origin is correct. (Minor: the CORS 400 body is plain text, not the JSON
envelope; a browser cannot read it, so it is not exploitable.)

### 2.4 Response headers (live)

```text
$ curl -i http://127.0.0.1:8000/health
HTTP/1.1 200 OK
x-request-id: ...
x-api-version: 1
cache-control: no-store
content-type: application/json
server: uvicorn
```

Absent: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Content-Security-Policy`,
`Strict-Transport-Security`, `Permissions-Policy` → SEC-03.

### 2.5 AuthZ and input handling (code review)

- Every data route resolves `user` from the verified JWT `sub` and filters by `user.id`
  (`repo.list_deadlines_for_user`, `get_registration`, …). Tests prove cross-user access to a
  deadline returns 404, not 200 (`tests/test_api_deadlines.py`).
- Tokens are only accepted from the `Authorization: Bearer` header
  (`HTTPBearer(auto_error=False)`), never from query strings.
- JWT decode requires `sub/exp/iat/typ/iss`, fixes `algorithms=[HS256]`, checks `typ=="access"`
  and issuer, with 30 s leeway. Forged/expired/foreign-secret tokens are rejected
  (`tests/test_unit_auth.py`).
- Passwords are bcrypt-hashed (`passlib`), never returned; login errors are identical for
  unknown email and wrong password (no account oracle).
- All SQL goes through SQLAlchemy `select()` with bound parameters; no raw string interpolation
  with user input (`backend/app/repo.py`).
- JSON bodies are capped at 64 KiB and non-JSON bodies are rejected with 415; validation errors
  never echo stack traces or SQL (`tests/test_api_errors.py`).
- Pydantic models use `extra="forbid"`, bounded lengths and normalisation.

### 2.6 AI-specific

- No key is sent to the client; `/health` exposes only `llm.configured: true/false`.
- Prompt-injection patterns and secret/URL/date checks live in `ai/guardrails.py`; injection is
  refused before any provider call (`ai/tests/test_guardrails.py`, 88 tests green).
- Observability logs mode/model/tokens/latency/fallback reason and a sha256 user ref — never the
  question, answer, prompt, headers or key (`ai/observability.py`, `test_observability.py`).
- Response cache keys include the user id and a context digest, so one student's answer cannot
  be served to another (`ai/service.py:217`).
- The API returns a grounded fallback instead of a 500 when the provider fails.

### 2.7 Frontend

- No `dangerouslySetInnerHTML`, `innerHTML`, `eval` or `new Function` in `frontend/src`.
- Tokens are kept in `localStorage` (SEC-07); all rendering is React-escaped text.
- `navigate(from)` uses router `location.state.from.pathname`, not an attacker-controlled URL;
  open redirect requires same-origin script execution, which is already game over under SEC-07.
- The production origin must be set via `CORS_ORIGINS` and `VITE_API_BASE_URL`; both are env
  driven and documented.

## 3. Severity rationale

- **High** = exploitable now with meaningful impact in this architecture.
- **Medium** = needs a condition (public deployment, brute force, missing header on a browser
  surface) or is a known-vulnerable dependency reachable from the app.
- **Low** = accepted demo tradeoff or requires an already-compromised client.
- **Info** = hygiene; no exploitable path.

SEC-01 is rated High by `npm audit`, but the app never passes user-controlled URLs to
`navigate`/`Link` and has no SSR, so practical exploitability here is Low. It is still scheduled
for upgrade rather than dismissed.

## 4. What will be fixed in 9.3

1. Upgrade `react-router-dom` to 7.18.7 (SEC-01), rebuild, browser smoke.
2. Upgrade `fastapi`/`starlette` (SEC-02) and `python-jose` to 3.4.0 (SEC-05); remove
   `python-multipart` (SEC-10); bump `python-dotenv` (transitive of the same audit).
3. Add security headers (SEC-03) and disable `/docs` in production (SEC-08).
4. Add auth rate limiting (SEC-04).
5. Log assistant failures without PII (SEC-09).
6. Guard demo seeding in production (SEC-11).
7. Record SEC-06/SEC-07 as accepted with rationale in `docs/reviews/RESOLUTION.md`.

## 5. Residual risk after the planned fixes

| Risk | Level | Note |
| --- | --- | --- |
| No TLS/edge config yet | Medium | Vercel/Render terminate TLS; verify in 10.4 |
| Single-process in-memory rate limits | Low | Reset on restart; fine at demo scale, not a DDoS control |
| 24 h bearer token in localStorage | Low | Accepted for the demo; revisit before real users |
| `ecdsa` advisory with no fix | Low | HS256 only; ECDSA code path unused |
| No dependency pinning to hashes | Low | Versions are pinned exactly; add `pip-compile --generate-hashes` post-hackathon |
| Platform secrets/log access | Medium | Depends on Render/Vercel account settings; verify at deploy |
