# Project State — smart-campus-assistant

> Single source of truth for delivery progress. The orchestrator updates this file
> after every milestone. Machine-readable state lives in `.hackforge/state.json`.

- Problem: College students struggle with scattered academic schedules, opportunities, collaboration and campus updates across WhatsApp/email/websites/notice boards. Build an AI-powered Smart Campus Assistant (web or mobile) as a single intelligent platform. MVP must include: (1) AI Student Assistant for natural-language Q&A about academics/events/deadlines/opportunities with personalized responses based on student info; (2) Smart Event Discovery with recommendations based on interests/skills and event registration; (3) Team Formation AI that recommends teammates by complementary skills and identifies missing skills; (4) Smart Deadline Manager tracking assignments/exams/applications/registrations with reminders and urgency prioritization; (5) Opportunity Matching for internships/competitions/scholarships/projects matched to skills/interests. Tech: React/React Native, FastAPI/Node.js, PostgreSQL, LLM API, JWT, Vercel+Render. Constraints: 24h hackathon, working MVP (not just UI), no hardcoded recommendations, at least one AI feature genuinely works, data persists in DB, users can register and use app, must deploy. Deliverables: working app, GitHub repo, 3-min demo.
- Created: 2026-12-10
- Current stage: **S9 — Security and code review (complete); S10 deployment is next**
- Status: `in_progress`
- Blockers: `GROQ_API_KEY` still missing (deterministic labelled fallback covers the demo); explicit approval before GitHub push / production deploy. Real DB unblocked by an isolated local PostgreSQL 18 instance on port 55432 (migration + seed verified); Neon credentials still needed for the deployed environment.
- Next action: 10.1/10.2 CI, container and deployment config; then ask for approval + Neon `DATABASE_URL` + `GROQ_API_KEY` before 10.3 deploy; 10.4 verify; 11.x pitch/demo/README.

## Stage board

| Stage | Name | Status | Exit gate |
| --- | --- | --- | --- |
| 1 | Problem Intelligence | completed | Problem brief, research dossier and success metrics exist and are evidence-backed. |
| 2 | Research and Idea Selection | completed | At least 10 ideas, weighted evaluation, and a signed-off decision record. |
| 3 | Product Planning and MVP | completed | Project brief, roadmap and acceptance criteria are frozen for the build. |
| 4 | Architecture and Database Design | completed | Architecture, schema, API, UI and frontend documents agree with each other. |
| 5 | Frontend and Backend Implementation | completed | Frontend and backend run locally and implement every MVP acceptance criterion. |
| 6 | AI and API Integration | completed | Integrations work with real credentials, safe fallbacks and documented limits. Live LLM remains env-blocked (no key). |
| 7 | Automated Testing | completed | Test suite executes, failures are recorded verbatim, and coverage of demo paths is explicit. |
| 8 | Debugging and Repair | completed | No unresolved P0/P1 defect, or escalation is recorded with evidence. |
| 9 | Security and Code Review | completed | Security and review reports exist; blocking findings are fixed and re-tested. |
| 10 | Deployment and Verification | pending | Deployment verification records HTTP status, health check and demo smoke test. |
| 11 | Pitch and Demo Preparation | pending | Pitch deck, demo script, README and backup plan are complete. |

## Active work

| Task | Owner | Scope | Lease expires |
| --- | --- | --- | --- |
| 9.3 Resolve review and security findings | debugging-engineer | backend/, frontend/, ai/, integration/ | completing now |
| 10.x (next) | devops/deployment | .github/, Dockerfile, docs/deployment/ | awaits approval for deploy |

## Completed milestones

| Date | Milestone | Evidence |
| --- | --- | --- |
| 2026-12-10 | Workspace initialized | `.hackforge/state.json` created (34 tasks) |
| 2026-12-11 | S1.1 Problem analysis delivered | `docs/analysis/problem/PROBLEM_BRIEF.md` (14651B) verified: users/pain, constraints, judging criteria (rubric marked UNVERIFIED), 90s demo surface, risks/unknowns, facts/assumptions separated. `hackforge complete 1.1` recorded. |
| 2026-12-11 | S1.2 Research dossier delivered | `docs/analysis/research/RESEARCH.md` (36828B) verified: 8 comparables + 5 prior-art rows, 7 building blocks w/ quotas, 31 dated sources (2026-12-11), UNVERIFIED gaps flagged. `hackforge complete 1.2` recorded. |
| 2026-12-11 | S1.3 Success metrics defined | `docs/analysis/metrics/SUCCESS_METRICS.md` (34350B) verified: 8 hard gates G1-G8, 5 weighted criteria C1-C5 (100 pts) w/ numeric thresholds+cut lines, adversarial probes, memory-moment tests, evidence table. `hackforge complete 1.3` recorded. |
| 2026-12-11 | S2.1 Ideas generated | `docs/analysis/ideas/IDEAS.md` (18326B) verified: 10 ideas across 4 angles, novelty/feasibility/demo/risk per idea, 5 detailed cards, top-3 recommendation, rejections. `hackforge complete 2.1` recorded. |
| 2026-12-11 | S2.2 Ideas evaluated/red-teamed | `docs/analysis/evaluation/IDEA_EVALUATION.md` (18480B) verified: weighted scoring for 10 ideas + combos, adversarial red-team, ranked top 3 w/ rationale (A spine + B-min AI gate + C conditional). `hackforge complete 2.2` recorded. |
| 2026-12-11 | S2.3 Solution selected | `DECISIONS.md` D-002 appended (D-001 preserved): selected solution, alternatives, tradeoffs, risks, revisit triggers, evidence refs. `hackforge complete 2.3` recorded. |
| 2026-12-11 | S3.1 MVP brief & roadmap defined | `PROJECT_BRIEF.md` (9796B) + `ROADMAP.md` (6340B) verified: pitch, target user, C0-C4 capabilities covering 5 required features, non-goals, 90s demo path, timebox/cut lines/DoD. `hackforge complete 3.1` recorded (re-claimed after lease expiry). |
| 2026-12-11 | S3.2 Acceptance criteria written | `docs/product/acceptance/ACCEPTANCE.md` (33902B, 58 AC rows) verified: Given/When/Then for C0-C4 covering all 5 required features; demo-critical/release/conditional separated; mapped to G1-G8/P1. `hackforge complete 3.2` recorded. |
| 2026-12-11 | S4.1 Architecture designed | `ARCHITECTURE.md` (27099B) + `docs/architecture/ADR-001-system-architecture.md` (3410B) verified: context/components/data flows/trust boundaries/failure modes/deployment/tech choices. `hackforge complete 4.1` recorded. |
| 2026-12-11 | S4.3 UI/UX designed | `docs/design/UI_UX.md` (38611B) verified: journeys, wireframes, component inventory, tokens, accessibility, loading/empty/error/success states. `hackforge complete 4.3` recorded. |
| 2026-12-11 | S4.5 Frontend architecture defined | `docs/architecture/frontend/FRONTEND_ARCH.md` (24178B) verified: routes/state/data-fetching/component boundaries/commands. `hackforge complete 4.5` recorded. |
| 2026-12-11 | S4.2 DB schema designed | `DATABASE_SCHEMA.md` (36948B) + `docs/database/*` (migration SQL + seed manifest) verified: entities/relationships/indexes/migrations/seed/retention/privacy; P1 rerank fixtures specified. `hackforge complete 4.2` recorded (after retry/reclaim). |
| 2026-12-11 | S5.2 Frontend core implemented | `frontend/` verified: React+Vite+TS app (login/register/protected dashboard, profile/deadlines/events/opportunities/assistant/team, loading/empty/error/success states, VITE_API_BASE_URL API client, offline-answer label). Real builds: `node .\node_modules\typescript\bin\tsc --noEmit` exit 0; `node .\node_modules\vite\bin\vite.js build` exit 0. Not browser-E2E'd against live backend yet. `hackforge complete 5.2` recorded. |
| 2026-12-11 | S4.4 API contracts defined | `API_CONTRACTS.md` (46891B) verified: endpoints/schemas/auth/error envelope/idempotency/versioning for MVP flows. `hackforge complete 4.4` recorded (subagent hit provider limit after artifact). |
| 2026-12-11 | S5.4 AI capability built | `ai/` verified: prompts, guardrails, Groq adapter, cache, deterministic fallback/demo, evals/tests. Real runs: `python -m unittest discover -s ai/tests -t .` => 50 OK; `python -m ai.evals.run_evals` => 19/19 pass. Live blocked (no GROQ_API_KEY). Known defect: timeout budget clock mismatch can exceed 10s worst-case. `hackforge complete 5.4` recorded. |
| 2026-12-11 | S7.1 Test strategy written | `docs/testing/plan/TEST_PLAN.md` (39734B) verified: unit/integration/API/E2E/manual coverage mapped to 58 ACs + gates; commands/env/seed/evidence; runnable-now vs blocked. `hackforge complete 7.1` recorded. |
| 2026-12-11 | S5.1 Backend core implemented | `backend/` (49 files) verified: FastAPI app, config/db/auth/errors/models/schemas/repo, scoring engine, all MVP routers, seed, requirements. Real: compileall exit 0; TestClient GET /health => 200 db:true; /api/me => 401 envelope; invalid register => 422 envelope. Full Postgres migration/seed blocked (no DATABASE_URL). `hackforge complete 5.1` recorded (after retry/reclaim). |
| 2026-12-11 | Real Postgres migration + seed verified | Isolated PostgreSQL 18 cluster at `.hackforge/pgdata` on port 55432 (trust auth, no admin password, does not touch the machine-wide service). Applied `docs/database/migrations/001_initial_schema.sql` (COMMIT, all tables/indexes). `python -m app.seed` => users 3, skills 14, personas 8, events 6, opportunities 6, deadlines 8, registrations 1; rerun idempotent. Fixed BUG-001 (seed `deadlines_source_pair_chk`) and BUG-002 (demo login prefill); log in `docs/testing/bugs/BUG_LOG.md`. Installed backend deps `psycopg[binary]`, `python-jose`. |
| 2026-12-12 | S5.3 + S6.x integration complete | `integration/e2e_smoke.py` 13/13 steps, 43 HTTP calls, 0 blocked/skipped; `audit_routes.py` 0 mismatches; AI grounded context wired to the assistant endpoint with labelled fallback; `integration/README.md`, `EXTERNAL_APIS.md`. Live Groq still env-blocked. |
| 2026-12-12 | S7.2/S7.3 test suite + real report | `pytest` 57 passed (17 unit + 40 db); AI 88 OK; evals 19/19; static audit 5/5; P1 rerank +30.0 (4->2, 5->3). `TEST_REPORT.md` records real outputs, G1-G8 gates, 58 AC status, defects, BLOCKED deploys/live-AI. |
| 2026-12-12 | S8.1/S8.2 defects closed + regression | BUG-001…BUG-009 closed with repro/root-cause/fix/guard (`DEFECT_CLOSEOUT.md`); BUG-008 bad `target_type` 404->422, BUG-009 E2E account residue + `cleanup_qa.py`. `docs/testing/reports/REGRESSION.md`: pytest 57 passed, AI 88 OK, evals 19/19, E2E 13/13, route audit 0, static 5/5, no new P0/P1. |
| 2026-12-13 | S9.1/S9.2/S9.3 security + review + fixes | `SECURITY_REPORT.md` (SEC-01…11), `CODE_REVIEW.md` (CR-01…14), `RESOLUTION.md`. Fixed: react-router-dom 7.18.7, FastAPI 0.168/Starlette 1.10, python-jose->PyJWT 2.15.0, removed python-multipart, security headers, auth rate limiting (429+Retry-After), one deadline serializer, logging instead of silent excepts, dead code/imports removed, demo prefill gated. Final: pytest 62 passed, AI 88 OK, evals 19/19, E2E 13/13, route audit 0, static 5/5, pip-audit + npm audit clean, tsc/vite exit 0. |

## Escalations

_None._

## Metric snapshot

- Tasks complete: 27 / 34
- AI offline tests: 88/88 pass (`python -m unittest discover -s ai/tests -t .`); offline eval 19/19 pass (`python -m ai.evals.run_evals`). Live AI not verified (no `GROQ_API_KEY`).
- Backend/API tests: 62 passed (`python -m pytest tests -q`, 0 failed/skipped).
- E2E: 13/13 steps, 43 HTTP calls, 0 blocked/skipped (`integration/run_e2e.ps1`).
- Frontend build: `tsc --noEmit` exit 0; `vite build` exit 0 (real output).
- Backend smoke: `compileall` exit 0; live `/health` 200 db:true with security headers; auth/validation error envelopes verified.
- Database: real PostgreSQL 18 on port 55432; migration applied; seed counts 3/14/8/6/6/8/1; second seed run unchanged (idempotent).
- Dependencies: `pip-audit` and `npm audit --omit=dev` report no known vulnerabilities after the 9.3 upgrades.
- Fixed bugs: BUG-001…BUG-009 closed (`docs/testing/bugs/DEFECT_CLOSEOUT.md`).
- Deployment verified: no (awaiting approval + host credentials)

## How to update

1. Run `hackforge status` before starting work.
2. Run `hackforge next` to see the dependency-safe parallel batch.
3. Claim with `hackforge claim <task> --agent <owner>`.
4. Complete only with real evidence: `hackforge complete <task> --agent <owner> --evidence "..."`.
5. Update this file and `ROADMAP.md` when a stage gate passes.
