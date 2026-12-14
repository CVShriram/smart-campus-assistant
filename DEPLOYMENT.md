# Deployment runbook — Smart Campus Assistant

Status: **NOT DEPLOYED**. This runbook is ready to execute; production deploy (task 10.3) waits
for explicit approval plus the Neon URL and host access. Nothing below has been run against a
real host yet, and this file does not claim otherwise.

Targets (locked in `DECISIONS.md` D-002):

| Piece | Host | Free-tier caveat |
| --- | --- | --- |
| Web app | Vercel | instant rollback via deployment promotion |
| API | Render (Docker or native Python) | free instance sleeps; first request may take 30–60 s |
| Database | Neon Postgres | free branch storage; cold start on first query |

## 0. What you must provide / approve

1. **Approval to deploy to production** (AGENTS.md requires it).
2. **Neon `DATABASE_URL`** (`postgresql+psycopg://...?...sslmode=require`).
3. **Render** account access (Blueprint or manual service) and **Vercel** account access.
4. Optional: **`GROQ_API_KEY`** for a live AI answer; without it every turn is the labelled
   grounded fallback (never claim a live model).

## 1. Database (Neon)

```bash
export DATABASE_URL='postgresql+psycopg://USER:PASSWORD@HOST/DB?sslmode=require'

# schema (once)
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f docs/database/migrations/001_initial_schema.sql

# seed demo data (idempotent)
cd backend
export PYTHONPATH="$(cd .. && pwd)"
python -m app.seed
```

Expected seed counts: `users=3 skills=14 personas=8 events=6 opportunities=6 deadlines=8
registrations=1`. `APP_ENV=production` makes the seed refuse to create demo users unless
`SEED_DEMO_PASSWORD` is set explicitly (SEC-11).

## 2. API (Render)

### Option A — Blueprint (recommended)

1. Push the repo to GitHub (approval required; `NO_COMMIT` today).
2. Copy `deployment/render.yaml` to the repository root as `render.yaml` (Render reads it
   from the repo root).
3. Render → New → Blueprint → select the repo → fill the `sync: false` values:
   `DATABASE_URL`, `CORS_ORIGINS`, `SEED_DEMO_PASSWORD`, optional `GROQ_API_KEY`.
4. Deploy; wait for `/health` to return `200` with `"db": true`.

### Option B — manual Web Service

- Runtime: Docker, `Dockerfile` at repo root (default target is the API).
- Health check path: `/health`.
- Start command is the Dockerfile `CMD`
  (`uvicorn app.main:app --host 0.0.0.0 --port 8000`).
- Environment: the table in `docs/deployment/ci.md` §3.

CORS note: set `CORS_ORIGINS` to the final Vercel origin (no trailing slash). If you deploy
Vercel after Render, update it and redeploy the API.

## 3. Web (Vercel)

1. Vercel → New Project → import the repo.
2. Root directory: `frontend`. Framework preset: Vite. Build `npm run build`, output `dist`.
3. Environment variables:
   - `VITE_API_BASE_URL=https://<render-service>.onrender.com`
   - `VITE_DEMO_MODE=true` (judged demo; omit for a real production build)
4. Deploy, then open the URL and run the demo path.

## 4. Verification (task 10.4)

```bash
# API
curl -i https://<render-service>.onrender.com/health
curl -i https://<render-service>.onrender.com/api/me          # 401 envelope
curl -i https://<render-service>.onrender.com/docs            # 404 in production

# demo path against the deployed API (creates one QA user; clean it after)
python integration/e2e_smoke.py --base-url https://<render-service>.onrender.com

# cleanup (needs the deployed DATABASE_URL locally)
python integration/cleanup_qa.py --apply
```

Record in `docs/deployment/VERIFICATION.md`: public URLs, HTTP status, `/health` JSON,
timestamp, build commit, E2E counts, observed limitations (cold start, no live LLM if no key).
Gates G1/G4 in `TEST_REPORT.md` stay **BLOCKED** until this evidence exists.

## 5. Rollback

| Layer | Action |
| --- | --- |
| Vercel | promote the previous successful deployment |
| Render | roll back to the previous deploy, or redeploy the previous commit |
| Neon | restore the pre-seed branch/snapshot; v1 migrations are additive |

## 6. Security at deploy time

- Never commit `.env`; set secrets only in the host panels.
- `APP_ENV=production` disables `/docs` and `/openapi.json` and enables HSTS.
- Rotate `JWT_SECRET` if it was ever pasted into a chat or commit.
- The demo password is public by design; do not reuse it for real accounts.
- Free-tier rate limiting is in-process per worker (`SEC-04`); add an edge limit for real use.
