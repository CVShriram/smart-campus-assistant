# Frontend (Smart Campus Assistant)

React + Vite + TypeScript SPA for the Smart Campus Assistant MVP.

## Setup

```powershell
cd frontend
npm install
Copy-Item .env.example .env
```

Set `VITE_API_BASE_URL` in `.env` to your FastAPI backend URL (default: `http://localhost:8000`).

## Run

```powershell
npm run dev -- --port 5173
```

## Build / checks

```powershell
npm run typecheck
npm run build
npm run preview -- --port 4173
```

## Demo notes

- Login is pre-filled with the seeded demo account (`aarav@demo.campus.test` / `password123`) for the demo path.
- The dashboard shows deadlines, recommended events/opportunities, assistant Q&A, and a team-suggestion drawer.
- Profile edits (e.g. add the suggested `Flutter` skill) trigger a refetch; score deltas are shown when the API returns changed scores.
- Assistant responses display a `Live` or `Offline answer` badge based on the API `mode` field.
- No secrets are stored in frontend code. Only `VITE_API_BASE_URL` is required.
