# Smart Campus Assistant API (FastAPI)

## Prereqs
- Python 3.11+
- Postgres (Neon recommended). The schema uses Postgres features (UUID, arrays, partial unique indexes).

## Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env: set DATABASE_URL and JWT_SECRET (>=32 chars)
```

## Run migrations / seed
This app expects the schema from `docs/database/migrations/001_initial_schema.sql`.
```powershell
# apply schema (psql) then seed demo data
$env:PG_URL="postgresql://USER:PASSWORD@HOST/DB?sslmode=require"
psql $env:PG_URL -f ..\docs\database\migrations\001_initial_schema.sql
python -m app.seed
```

## Start API
```powershell
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Quick checks
```powershell
curl http://localhost:8000/health
```

## Notes
- JWT_SECRET and DATABASE_URL are required. The server fails fast with a clear error if missing.
- No secrets are logged or returned. Error responses use the contract envelope.
- AI assistant uses the `ai/` module; without GROQ_API_KEY it returns a labelled offline fallback (mode=fallback).
