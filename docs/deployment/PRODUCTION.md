# Production configuration — Smart Campus Assistant

This file describes how the app behaves when `APP_ENV=production`, what must be set in the
host panels, and what is deliberately out of scope for the hackathon. It is not a claim that a
production deployment exists yet; see `DEPLOYMENT.md` for current status.

## 1. Runtime behaviour in production

| Setting | Effect |
| --- | --- |
| `APP_ENV=production` | `/docs`, `/redoc` and `/openapi.json` are not served; `Strict-Transport-Security` is added to every response |
| `SEED_DEMO_PASSWORD` unset | `python -m app.seed` aborts instead of creating known demo credentials (SEC-11) |
| `CORS_ORIGINS` | exact allowlist; a foreign origin gets `400 Disallowed CORS origin` |
| `GROQ_API_KEY` unset | assistant answers in labelled "offline answer" mode using the student's own rows |
| `ACCESS_TOKEN_EXPIRE_MINUTES=1440` | bearer token lifetime; demo default, tighten for real users |

Security headers on every response: `X-Content-Type-Options: nosniff`,
`X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`,
`Content-Security-Policy: default-src 'none'; frame-ancestors 'none'; base-uri 'none'`,
plus HSTS in production. `Cache-Control: no-store` on `/api/*` and `/health`.

## 2. Required environment

```text
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST/DB?sslmode=require
JWT_SECRET=<32+ random bytes, unique per environment>
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440
CORS_ORIGINS=https://<vercel-origin>
APP_ENV=production
APP_VERSION=<release>
APP_COMMIT=<git sha>
SEED_DEMO_PASSWORD=<explicit demo password>
GROQ_API_KEY=<optional>
GROQ_MODEL=openai/gpt-oss-20b
AI_MODE=auto
```

Generate the JWT secret once per environment, e.g. `python -c "import secrets;
print(secrets.token_urlsafe(48))"`. Never reuse the local demo secret.

## 3. Health and observability

- `GET /health` → `200` and `{"status":"ok","db":true,...}` or `503` with
  `{"error":{"code":"DB_UNAVAILABLE",...}}`. It also reports `llm.configured` (boolean only,
  never the key).
- Every response carries `X-Request-ID` (echoed when a safe client id is supplied) and
  `X-API-Version: 1`.
- Assistant failures are logged as `error_class` + `request_id`; questions/answers and headers
  are never logged.
- Render/Vercel platform logs are the system of record. No external APM is configured.

## 4. Scaling and limits (honest)

| Limit | v1 behaviour | Production follow-up |
| --- | --- | --- |
| Auth brute force | in-process sliding window (10/min per IP+email, 5 registrations/min per IP) | edge rate limit (Vercel/Render or a WAF); the in-process limit resets on restart and is per worker |
| Assistant abuse | in-process per-user limiter in `ai/cache.py` | shared limiter if workers > 1 |
| Sessions | 24 h JWT in `localStorage`, no server revocation | short-lived token + refresh, or httpOnly cookie |
| Database connections | SQLAlchemy pool 5 + overflow 5 | Neon pooled connection string / PgBouncer |
| Cold start | Render free instance sleeps | paid instance or keep-warm ping during judging |
| Uploads | none | no file storage by design |

## 5. Data and privacy

- Seed content is synthetic and labelled "sample content" in API meta and UI.
- `integration/cleanup_qa.py` removes harness accounts created by E2E runs.
- The AI context contains only the signed-in student's profile, deadlines and ranked
  catalogue rows; the model gets no other student's data.
- Delete a user via the database cascade when a real account is removed (no admin UI in v1).
- Backups: Neon branch/snapshot before seeding; Render/Vercel keep deploy history.

## 6. Production checklist (before announcing a URL)

- [ ] CI green on the deployed commit (backend, frontend, docker, e2e jobs).
- [ ] `/health` 200 with `db:true`; `/docs` 404; `/api/me` 401 envelope.
- [ ] All five features reachable in the UI: assistant, events + register, team suggestions,
      deadlines + mark done, opportunity tracking.
- [ ] P1 proof on the deployed build: changing a skill re-ranks the cards with a visible delta.
- [ ] Fallback drill: no key or provider failure still yields a labelled answer citing the
      student's own deadlines.
- [ ] `cleanup_qa.py --apply` after the last E2E run.
- [ ] Evidence pasted into `docs/deployment/VERIFICATION.md`; `TEST_REPORT.md` gates updated.

## 7. Rollback

Vercel: promote the previous deployment. Render: roll back to the previous deploy or redeploy
the previous commit. Neon: restore the pre-seed branch/snapshot. Migrations are additive for
v1, so a code rollback does not require a schema rollback.
