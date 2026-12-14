# CI/CD and deployment configuration

Task 10.1. CI lives in `.github/workflows/ci.yml`. It runs on every push, every pull request
and on manual dispatch. Deployment targets are Vercel (frontend), Render (API) and Neon
(Postgres), per `DECISIONS.md` D-002; the actual production deploy is task 10.3 and requires
explicit approval.

## 1. What CI verifies

| Job | Steps | Fails when |
| --- | --- | --- |
| **backend** | install `backend/requirements.txt`; apply `docs/database/migrations/001_initial_schema.sql` to a `postgres:18` service; `pytest tests -q`; AI unittest; AI evals; `static_audit.py`; `pyflakes`; `pip-audit` | any test fails, a secret is found, an unused import/local exists, or a Python dependency has a known CVE |
| **frontend** | `npm ci`; `npm run check` (`tsc --noEmit`); `npm run build`; `npm audit --omit=dev` | type error, build error, or a production npm advisory |
| **e2e** | seed a fresh `campus` DB with `python -m app.seed`; start uvicorn; `integration/e2e_smoke.py` | the 13-step demo path fails or the API does not become healthy |

The e2e job runs against a **real Postgres 18 service**, not SQLite, and with
`AI_FORCE_FALLBACK=1`, so it never depends on a provider key. That is the same contract the
demo uses when `GROQ_API_KEY` is absent.

CI needs **no repository secrets**. `JWT_SECRET` in the workflow is a throwaway test value;
`GROQ_API_KEY` is deliberately not referenced.

## 2. Reproduce CI locally (Windows)

```powershell
# backend job
$env:TEST_DATABASE_URL="postgresql+psycopg://postgres@localhost:55432/campus_test"
$env:JWT_SECRET="0123456789abcdef0123456789abcdef0123456789abcdef"
python -m pytest tests -q
python -m unittest discover -s ai/tests -t .
python -m ai.evals.run_evals
python tests\scripts\static_audit.py
python -m pyflakes backend\app ai integration tests
python -m pip_audit -r backend\requirements.txt

# frontend job
cd frontend
npm ci
npm run check
npm run build
npm audit --omit=dev
```

## 3. Deployment topology (executed in 10.3)

| Component | Host | Notes |
| --- | --- | --- |
| Web app | Vercel | build `npm run build`, output `dist`; env `VITE_API_BASE_URL`, `VITE_DEMO_MODE=true` for the judged demo |
| API | Render Web Service | start `uvicorn app.main:app --host 0.0.0.0 --port $PORT` from `backend/`; health check `/health`; env below |
| Database | Neon Postgres | `DATABASE_URL` with `sslmode=require`; run the migration once and the seed once |

### API environment (Render)

```text
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST/DB?sslmode=require
JWT_SECRET=<random 32+ bytes, generated per environment>
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440
CORS_ORIGINS=https://<vercel-app>.vercel.app
APP_ENV=production
APP_VERSION=<git sha or release>
APP_COMMIT=<git sha>
SEED_DEMO_PASSWORD=<explicit demo password; required because APP_ENV=production>
GROQ_API_KEY=<provider key; optional, fallback is labelled>
GROQ_MODEL=openai/gpt-oss-20b
AI_MODE=auto
```

Notes:

- With `APP_ENV=production`, `/docs` and `/openapi.json` are disabled and HSTS is sent.
- `backend/app/seed.py` refuses to create demo users in production unless
  `SEED_DEMO_PASSWORD` is set explicitly (SEC-11).
- Never commit `.env`; `.gitignore` already covers it and `static_audit.py` enforces it.

### Frontend environment (Vercel)

```text
VITE_API_BASE_URL=https://<render-service>.onrender.com
VITE_DEMO_MODE=true
```

`VITE_DEMO_MODE=true` shows the demo login prefill. Omit it (or set `false`) for a real
production build, which then shows an empty form (CR-11).

## 4. First-deploy procedure (10.3)

1. Create the Neon database, copy the pooled `DATABASE_URL` (append `?sslmode=require`).
2. Apply `docs/database/migrations/001_initial_schema.sql` to Neon.
3. Create the Render service with the env above; set `SEED_DEMO_PASSWORD`.
4. From a trusted shell with Neon `DATABASE_URL`:
   `cd backend && python -m app.seed` (idempotent).
5. Create the Vercel project from `frontend/`, set the two env vars, deploy.
6. Set `CORS_ORIGINS` on Render to the final Vercel origin, then redeploy the API.
7. Verify with `docs/deployment/VERIFICATION.md` (task 10.4).

## 5. Rollback

| Layer | Action |
| --- | --- |
| Frontend | Vercel → Deployments → promote the previous successful deployment (instant) |
| API | Render → Deploys → “Rollback” to the last healthy deploy, or redeploy the previous commit |
| Database | migrations are additive for v1; if a bad seed runs, delete only demo rows by id or restore the Neon branch/snapshot taken before the seed |

A red CI run blocks a deploy: fix or revert, never “merge and hope”. Tag the deployed commit
(`APP_COMMIT`) so `/health` and `docs/deployment/VERIFICATION.md` can name the exact build.

## 6. Known limits

- CI does not run a browser suite; UI coverage is one manual run plus the API E2E path.
- CI does not load-test; no performance claims are made.
- The e2e job leaves one `fresh.qa+...` user in its disposable database; production data is
  cleaned with `python integration/cleanup_qa.py --apply` before the demo.
