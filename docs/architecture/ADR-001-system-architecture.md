# ADR-001 — Single-API Profile-Scoring Spine with Grounded LLM Adapter

- **Date:** 2026-12-11 (UTC)
- **Status:** Proposed (supports accepted D-002; does not supersede it)
- **Owner:** system-architect
- **Related:** `DECISIONS.md` D-002, `ARCHITECTURE.md`, `docs/product/acceptance/ACCEPTANCE.md`

## Context

The Smart Campus Assistant must deliver 5 required MVP features in a 24h hackathon, with hard gates: working deployed MVP, no hardcoded recommendations (G5/P1-P3), at least one genuinely working AI feature (G4), DB persistence (G3), auth (G2), and no leaked secrets/real PII (G6). The team needs maximum parallelism (frontend/backend/AI/devops) with minimal integration risk.

## Decision

Adopt a **single deployable FastAPI service + React SPA + Neon Postgres** architecture with one deterministic scoring module (`app/scoring/`) as the spine for all ranked surfaces (events, opportunities, deadlines/urgency, team suggestions). Add a **grounded assistant** as one endpoint that:

1. reads the authenticated user's DB rows,
2. makes at most one Groq chat-completions call per turn (8s timeout, 1 retry, 429 retry-after),
3. validates citations against context rows,
4. falls back to a deterministic DB-summary response labelled `mode:"fallback"` on any provider failure.

No cron, no queue, no microservices, no embeddings/pgvector, no LLM-generated ranking.

## Alternatives considered

| Alternative | Why not |
| --- | --- |
| Two services (core API + AI service) | Extra deploy/CORS/secrets surface; no parallelism benefit for 1 endpoint. |
| LLM ranks items / LLM generates team matches | Non-deterministic, cannot prove "not hardcoded", hard to hand-recompute (T4). |
| Embeddings + pgvector recall | Useful at large scale, unnecessary for <=200 rows; adds failure/debug surface. |
| Cron/worker for reminders/urgency | Free tiers unreliable; D-002/AC require urgency computed on read. |
| Node/Express API | Viable; FastAPI chosen for Pydantic validation, typed contracts, quick scoring/seed scripts. Reversible by keeping API contract stable. |
| Render Postgres | Rejected by D-002 (expires in 30 days). Neon free is permanent. |

## Consequences

**Positive**
- G5 is structurally supported: one scoring module, numeric components returned, easy to unit test and hand-recompute.
- G4 is isolated: AI outage degrades to labelled fallback without breaking C1/C2/C4.
- Simple deploy topology (Vercel + Render + Neon) fits free tiers and 24h window.
- Parallel lanes are clear: DB/schema, scoring, frontend, assistant adapter, deploy.

**Negative / risks**
- Render cold start can look like failure; mitigated by `/health` warm-up and visible waking-up UI state.
- Single API process means LLM latency can occupy workers; acceptable at demo scale (<=5 users).
- JWT stateless auth has no server-side revocation; acceptable for 24h demo.
- Heuristic weights may look arbitrary; mitigated by publishing weights/components in API and UI.

## Verification

- [ ] `GET /health` returns `{"status":"ok","db":true}` on deployed API.
- [ ] P1: adding Flutter changes >=2/3 ranked surfaces with visible score deltas.
- [ ] G4: assistant response includes `mode:"live"` with >=2 cited DB rows on a real Groq call; `mode:"fallback"` when key disabled.
- [ ] `grep -r "gsk_\|AIza" dist/` returns no hits.
- [ ] Registration/deadline persists across refresh/re-login/second browser/API restart (4/4).
