# Database Notes — Smart Campus Assistant

Owner: `database-engineer` (Task 4.2). This folder supports `DATABASE_SCHEMA.md`.

## Contents
- `migrations/001_initial_schema.sql` — forward-only Postgres DDL (tables, constraints, indexes).
- `seed/seed_manifest.md` — deterministic synthetic seed manifest and P1 rerank assertions.

## Intended runtime (when app scaffold exists)
- Engine: Neon Postgres 16 (`sslmode=require`) in production; any Postgres 14+ locally.
- Migrations: apply `migrations/001_initial_schema.sql` directly (no Alembic in the MVP).
- Seed: `python -m app.seed` from `backend/` (idempotent; hashes demo passwords from env).

## Local dev database (isolated, no admin password needed)
PostgreSQL 18 is installed at `C:\Program Files\PostgreSQL\18\bin`. To avoid touching the machine-wide
service, create a throwaway cluster inside the repo (already done in `.hackforge/pgdata`):

```powershell
$pg="C:\Program Files\PostgreSQL\18\bin"
& "$pg\initdb.exe" -D ".hackforge\pgdata" -U postgres --auth=trust -E UTF8 --locale=C
& "$pg\pg_ctl.exe" -D ".hackforge\pgdata" -l ".hackforge\pg.log" -o "-p 55432" start
& "$pg\createdb.exe" -h localhost -p 55432 -U postgres campus
& "$pg\psql.exe" -h localhost -p 55432 -U postgres -d campus -v ON_ERROR_STOP=1 -f "docs\database\migrations\001_initial_schema.sql"

cd backend
$env:DATABASE_URL="postgresql+psycopg://postgres@localhost:55432/campus"
$env:JWT_SECRET="0123456789abcdef0123456789abcdef0123456789abcdef"
$env:SEED_DEMO_PASSWORD="DemoPass!123"
python -m app.seed
```

Demo login: `aarav.demo@campus.example.edu` / `DemoPass!123` (matches the frontend prefill).

## Quick commands (PowerShell)
```powershell
# apply SQL migration (psql)
$env:PG_URL="postgresql://<user>:<password>@<neon-host>/<db>?sslmode=require"
psql $env:PG_URL -f docs/database/migrations/001_initial_schema.sql

# seed (after backend scaffold)
cd backend
$env:DATABASE_URL="postgresql+psycopg://<user>:<password>@<neon-host>/<db>?sslmode=require"
$env:JWT_SECRET="<32+ char secret>"
$env:SEED_DEMO_PASSWORD="DemoPass!123"
python -m app.seed
```

## Invariants
- No real PII; demo users use `@campus.example.edu`.
- No stored urgency (computed on read).
- No cron/scheduler state.
- Registration/deadline source rows are idempotent via unique constraints.
- Applied migrations are immutable; add new migrations for changes.