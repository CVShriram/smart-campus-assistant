# Roadmap — smart-campus-assistant

> Progress 2026-12-13: stages 1–9 complete (26/34 tasks); local demo path green
> (pytest 62, AI 88, evals 19/19, E2E 13/13, audits clean). Remaining: 10.x deploy/verify
> (needs approval + Neon/Render/Vercel credentials) and 11.x pitch/demo/README.

> Owner: `product-manager` · Task 3.1 · 2026-12-11 (UTC) · Governs execution of `DECISIONS.md` D-002 / `PROJECT_BRIEF.md`.
> **Time anchor (ASSUMPTION):** window start `2026-12-10T20:40:44Z` (`.hackforge/state.json`), submission **T = 2026-12-11T20:40Z**. Remaining time is `UNVERIFIED` — run `hackforge status` before spending a planning hour and re-key this table to the real clock.

## Timebox (keyed to T−h)

| Window | Goal | Owner(s) | Demoable artifact / gate |
| --- | --- | --- | --- |
| **T−24h → T−16h** (S1–S3) | Problem, selection, MVP freeze | analyst/researcher/judge/PM | D-002 signed; this brief + acceptance criteria frozen; no feature work before freeze |
| **T−16h → T−13h** (S4) | Architecture + contracts + seed spec | system/db/ui/backend/frontend architects | One schema, one ranking module spec, API contract, UI flow for the 90 s path, seed list (≥8 personas/≥12 skills/≥2 Flutter-only wins) |
| **T−13h → T−8h** (S5 core, Lane A+B) | Skeleton + auth + persistence | backend + frontend | Register/login (JWT), profile CRUD, catalogue read, "Register/Track this" writes a deadline row; `/health` returns `db:true`; seed script idempotent |
| **T−8h → T−6h** (S5/S6, Lane A+C) | **AI gate + ranking proof** | backend + ai-ml + integration | Grounded Groq endpoint live (≥2 DB citations, `X-LLM-Mode: live`); deterministic labelled fallback drilled; scoring service returns numeric sub-scores; **P1 passes on deployed build** (Flutter edit re-ranks ≥2/3 surfaces) |
| **T−6h → T−4h** (S5 polish, Lane B+C) | End-to-end demo path green | frontend + integration | Full 90 s path runs on deployed URL: C0–C4 visible, hard-refresh persistence, cold-start "waking up" state. **C-slice (team builder polish / plan-loop extras) starts only now, and only if A+B demo path is green**; else cut C extras |
| **T−4h → T−2h** (S7–S9) | Test, fix, harden | QA + debug + security | P1–P8 executed on deployed URL; G1–G6 evidence in `TEST_REPORT.md`/`DEPLOYMENT_VERIFICATION.md`; asset grep shows 0 leaked keys; no unresolved P0/P1 |
| **T−2h → T−1h** (S10) | Deploy verify + freeze | devops + deployment | Public Vercel URL + Render `/health` 200 timestamped; API warmed; DB re-seed verified ≤5 min; **feature freeze** (gate fixes only) |
| **T−1h → T** (S11) | Rehearse + pitch pack | PM + pitch | Two timed rehearsals ≤180 s (target 150 s); fallback drill recorded; backup video/screenshots; README + 3-min script ready |

## Critical path (serial; do not reorder)

`schema + seed spec → auth/profile API → ranking service (one module) → catalogue + register/track writes → grounded assistant endpoint + fallback → frontend demo flow → deploy → P1/G4 verification → rehearsals`

**Release gates on the path (D-002):**
- **G4 (AI works):** no live grounded turn by **T−8h** → escalate key/quota immediately; if no key by T−8h, ship degraded but do **not** claim working AI.
- **G5 (not hardcoded):** P1 fails at **T−6h** → freeze all feature work, fix ranking only; still failing at **T−5h** → stop claiming personalisation (disqualifying risk).
- **C-slice gate:** team-builder extras / opportunity-to-plan polish only if A+B demo path is green by **T−6h**; otherwise drop C extras (C4 core remains: deterministic gap list over seeded personas).

## Parallel lanes (after S4 contracts freeze)

| Lane | Owns | Starts | Depends on | Hands off |
| --- | --- | --- | --- | --- |
| **A — Backend** | FastAPI, Neon schema/migrations, JWT, ranking service, urgency-on-read, seed script | T−13h | S4 schema + API contract | API + seed to B/C/D |
| **B — Frontend** | React/Vite shell, dashboard, profile edit, cards, assistant UI, offline/cold-start states | T−13h (mocked contract) | S4 UI flow + API contract | Demo path to QA/pitch |
| **C — AI** | Groq adapter, retrieval context builder, prompt, cache, `retry-after`, labelled fallback | T−10h | A auth + profile/deadline rows | `/assistant` to B + fallback drill to QA |
| **D — Quality/Ops** | Test plan, P1–P12 probes, deploy config, health check, secret scan, evidence capture | T−13h (plan) / T−6h (execute) | Deployable build | `TEST_REPORT.md`, `DEPLOYMENT_VERIFICATION.md` |

## Cut lines (execute in order when a trigger hits)

| Order | Cut | Trigger | Metric impact |
| --- | --- | --- | --- |
| 1 | C extras: plan-loop sugar, extra card polish, animations | Any gate red at T−8h or schedule slip | none on gates |
| 2 | Opportunity/Events to read-only ranked list (keep Track/Register on one) | T−6h, demo path incomplete | C1-I2 drops; still 5 surfaces reachable |
| 3 | Team builder to deterministic top-3 list + missing-skill text (no rich card) | T−5h | P8 still passable |
| 4 | Assistant to deterministic grounded summary (labelled "offline answer") **but do not claim AI works** | P6 fails / no live key at T−4h | G4 at risk — disclose honestly |
| 5 | Surfaces shown in script down to 3 (assistant + deadlines + one ranked surface) | T−3h, rehearsal >180 s | C1 stays at 3 |
| 6 | Deploy fallback: verified local run + recorded backup | T−2h, public URL 4xx/5xx | G1 missed — disclose |

**Never cut:** demo path, P1/G5 ranking proof, G4 honest disclosure, auth+persistence (G2/G3), fallback drill, secret/PII scan, deployment verification, backup recording, rehearsals.

## Definition of done (MVP)

- [ ] All five required features reachable on the deployed URL (C0–C4 / features 1–5 mapped).
- [ ] P1 passes: Flutter profile edit re-ranks ≥2 of 3 ranked surfaces with visible score deltas (no deploy).
- [ ] G4 passes or is honestly disclosed: live grounded answer cites ≥2 DB rows, 0 fabrications; fallback labelled.
- [ ] G3 passes: registration/deadline persists across refresh, re-login, second browser, API restart (4/4).
- [ ] G6 passes: 0 secret hits in built assets; seeds synthetic and labelled "sample content".
- [ ] `/health` returns 200 with `db:true`; Vercel frontend 200; timestamps recorded.
- [ ] `TEST_REPORT.md` has real pass/fail counts and verbatim failures; no unresolved P0/P1.
- [ ] Two rehearsals ≤180 s; backup recording exists; README runs the app.
- [ ] No per-user hardcoded recommendation lists; one ranking module; weights published.
