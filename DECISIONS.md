# Decision Log — smart-campus-assistant

> Append-only. Every entry names the decision owner and the evidence behind it.

## D-001 — Workspace initialized

- **Date:** 2026-12-10
- **Status:** accepted
- **Context:** Hackathon problem: College students struggle with scattered academic schedules, opportunities, collaboration and campus updates across WhatsApp/email/websites/notice boards. Build an AI-powered Smart Campus Assistant (web or mobile) as a single intelligent platform. MVP must include: (1) AI Student Assistant for natural-language Q&A about academics/events/deadlines/opportunities with personalized responses based on student info; (2) Smart Event Discovery with recommendations based on interests/skills and event registration; (3) Team Formation AI that recommends teammates by complementary skills and identifies missing skills; (4) Smart Deadline Manager tracking assignments/exams/applications/registrations with reminders and urgency prioritization; (5) Opportunity Matching for internships/competitions/scholarships/projects matched to skills/interests. Tech: React/React Native, FastAPI/Node.js, PostgreSQL, LLM API, JWT, Vercel+Render. Constraints: 24h hackathon, working MVP (not just UI), no hardcoded recommendations, at least one AI feature genuinely works, data persists in DB, users can register and use app, must deploy. Deliverables: working app, GitHub repo, 3-min demo.
- **Decision:** Use HACKFORGE's 11-stage, dependency-aware workflow with specialist agents.
- **Alternatives considered:** Ad-hoc single-agent build; manual team planning.
- **Consequences:** Shared project memory and verification gates are mandatory; speed comes from parallel lanes, not skipped checks.
- **Owner:** hackforge

---

## D-002 — Selected solution: one computed profile-scoring spine + one grounded AI slice + a conditional team-gap differentiator

- **Date:** 2026-12-11
- **Status:** accepted
- **Context:** The brief requires five capabilities (assistant, events, team formation, deadlines, opportunities) in a 24h window, with two constraints that can disqualify the submission: "no hardcoded recommendations" (gate G5, `SUCCESS_METRICS.md:107`) and "at least one AI feature genuinely works" (gate G4, `SUCCESS_METRICS.md:106`). No official rubric exists, so all weights are an ASSUMPTION (`SUCCESS_METRICS.md:10-19`). `judge-simulator` scored 10 ideas and 3 combined concepts and recommended A (84.0) as the organizing spine, B-minimal (74.0) as a mandatory gate-driven companion, and C (78.0) only after the A+B demo path is green (`IDEA_EVALUATION.md:51-55`, `:99-119`). Remaining wall-clock time is `UNVERIFIED` (`PROBLEM_BRIEF.md:75`); `.hackforge/state.json` history shows stage S02 in progress and only 5/34 tasks complete at the time of this decision.
- **Decision:** Build **A — #2 Profile-Graph Re-ranker + #6 Explainable Match Cards** as the single scoring spine, inside the **#1 Thursday Command Center** shell with **#7 Cross-Type Urgency** as a computed-on-read rule. Ship **B-minimal — #4 Grounded Campus Copilot (RAG-over-rows)** as a *release-gating* slice (one endpoint, one LLM call per turn, deterministic labelled fallback). Build **C — #5 Missing-Skill Team Builder + #3 Opportunity-to-Plan Loop** only if probes P1/P3/P6 already pass on the deployed app by **T−6h**.
  - **Five MVP capabilities (all five required by the brief, all on one spine):**
    1. **AI Student Assistant** — grounded answer citing the student's own DB rows, with structured "why you" block, not prose only.
    2. **Smart Event Discovery** — ranked by computed skill/interest/time score, with registration that persists.
    3. **Team Formation** — greedy skill-coverage over seeded profiles, returning both complementary teammates and a named **missing-skill** list.
    4. **Deadline Manager** — assignments/exams/applications/registrations in one view, urgency computed on read from `days_left × type_weight × load`, with visible components.
    5. **Opportunity Matching** — internships/competitions/scholarships/projects ranked by the same scoring service, each with "Track this" → real deadline/registration row.
  - **One spine, no per-surface literals:** every ranked list is a score computed at request time from Postgres rows against the caller's profile; the API returns the numeric sub-scores so the order can be recomputed by hand. Rankings live in exactly one module; no per-user literal lists anywhere (`SUCCESS_METRICS.md:163`, `:214-216`).
  - **Scope reading (recorded here deliberately, per `PROBLEM_BRIEF.md:26`):** the seeded event/opportunity catalogue is **data, not a recommendation**. Only the ranking and the explanation must be computed and must change when the profile changes. Seeds are synthetic personas labelled as sample content in UI and README; no real identities (`SUCCESS_METRICS.md:108`, `RESEARCH.md:82`).
  - **Stack:** React web + FastAPI + Neon Postgres + Groq (OpenAI-compatible) + JWT, deployed Vercel (frontend) + Render (API). Neon, not Render Postgres, which expires at 30 days (`RESEARCH.md:69-70`). No cron: urgency and next-reminder are derived on read (`RESEARCH.md:97`).
  - **AI budget discipline:** one LLM call per user turn, cached repeats, `retry-after` handling on 429, and a deterministic fallback that is visually labelled and never presented as a live model call (`SUCCESS_METRICS.md:165`, `:219`).

**Alternatives considered**

| Alternative | Score / source | Why not selected |
| --- | --- | --- |
| **B (Grounded Copilot) as the spine** | 74.0 (`IDEA_EVALUATION.md:52`) | Satisfies G4 but is the crowded pattern (207 similar repos, `RESEARCH.md:48`), and puts the riskiest surface (latency/429/hallucination) at the center of the demo. Kept as the mandatory component. |
| **C (Team Builder + Plan Loop) as the spine** | 78.0 (`IDEA_EVALUATION.md:53`) | Best differentiator and the brief's most specific ask, but depends on seed-persona quality and UI time, and does not satisfy G4 on its own. Kept as the conditional second "wow". |
| **#1 Command Center + #7 Urgency only** (deterministic, no AI) | 68.0 (`IDEA_EVALUATION.md:32`, `:38`) | Lowest risk and would demo safely, but fails the brief's AI constraint as a product claim and scores C2 = 2 ("generic todo dashboard"). Used as the shell, not the product. |
| **#8 Live Audit Mode** | 58.0 (`IDEA_EVALUATION.md:39`) | High judge impact, but exposes internals, risks secret/PII leakage and eats UI time. Deferred until the core loop is stable; not in MVP. |
| **#9 Opportunity Radar standalone** | 62.0 (`IDEA_EVALUATION.md:40`) | Commodity feed without the profile-edit proof; would provide surface 5 only. |
| **Five separate AI prompts/services, one per feature** | rejected in `IDEAS.md:114` | Contradicts "single platform", duplicates failure modes, cannot be tested within the timebox. |
| **Real WhatsApp/email/notice-board ingestion, push reminders, mobile-native build** | rejected in `IDEAS.md:103-113` | Needs credentials, OAuth or cron the team does not have in 24h; brittle on stage. Explicit non-goals. |

- **Consequences (positive):**
  - The hardest judge probe ("is it hardcoded?") becomes a 10-second positive demo beat: edit profile → three ranked surfaces re-order with score deltas (G5, P1).
  - One scoring/profile service makes "single intelligent platform" true by construction rather than by narrative — cheapest path to all five surfaces.
  - Deterministic core keeps the demo alive if the LLM is slow; the AI slice is isolated to one endpoint so an outage is contained and labelled.
  - Every ranking is inspectable by hand, which is what makes T4 achievable at 24h.
- **Consequences (negative / accepted tradeoffs):**
  - **All differentiation rests on seed quality.** If the catalogue and personas are thin, the live re-rank is invisible and the proof backfires. Accepted because it is fixable with data, not architecture.
  - **Weights are a transparent heuristic, not ML.** Judges may call the 40/30/20/10-style weights arbitrary. Mitigation: publish them in UI/API and be honest on stage ("transparent, reproducible score"), never claim learned intelligence (`IDEA_EVALUATION.md:64`).
  - **Four of five surfaces are algorithmic.** Only the assistant is a live model call. Accepted: the brief requires one working AI feature, and a second LLM surface multiplies stage risk for little added credit.
  - **Scope skew toward A means C may never ship.** Accepted; C is a bonus moment, not a requirement, and the brief's team-formation requirement is still met by the deterministic gap algorithm in MVP capability 3.

**Risks and controls**

| Risk | Probability | Impact | Control |
| --- | --- | --- | --- |
| G4 gap — beautiful deterministic app, no live AI | Medium | Disqualifying | Build B's grounded endpoint in the AI lane immediately after backend core; prove it with a live call and `X-LLM-Mode` header before any UI polish. Fallback alone is never claimed as AI (`SUCCESS_METRICS.md:106`, `:165`). |
| Seed fragility — P1 shows no visible change | Medium | High (proof backfires) | Precompute the "add Flutter" scenario with at least 2 catalogue items that only rank top after the edit; run P1 on the deployed app, not localhost (`IDEA_EVALUATION.md:65`). |
| Over-explanation clutters the demo | Medium | Medium | Max 3 factors per card; numeric breakdown behind the existing card, not a separate screen (`IDEA_EVALUATION.md:113`). |
| LLM 429/latency/hallucination on stage | Medium | High | 1 call/turn, cache repeats, `retry-after`, strict retrieval-only context, grounded refusal when rows are absent, drilled fallback (`SUCCESS_METRICS.md:219`). |
| Render cold start (~60s) | High | Medium | Warm `/health` 2 min before judging; visible "waking up" state; frontend stays static on Vercel (`RESEARCH.md:72`). |
| Secret/PII leak via client or provider | Low–Medium | Disqualifying | LLM key server-side only; asset grep for `gsk_`/`AIza`; synthetic personas only; Groq (not Gemini free tier) for anything resembling student data (`SUCCESS_METRICS.md:108`, `RESEARCH.md:93`). |
| Demo overruns 180s | Medium | Medium | Script targets 150s; profile-edit beat before t=60s; cut shown surfaces, never rehearsal time (`SUCCESS_METRICS.md:180`). |
| C slice steals time from gates | Medium | High | Hard gate: C starts only if A+B demo path is green by T−6h; if not, C is dropped from both app and script (`IDEA_EVALUATION.md:134`). |

- **Trigger to revisit (observable, not a feeling):**
  1. **P1 fails at T−6h** (adding "Flutter" does not change the top-3 on ≥2 of 3 surfaces on the deployed app): freeze all feature work, fix only the ranking path. If still failing at **T−5h**, stop claiming personalisation, score novelty/technical execution no higher than 2, and present the product as an integrated dashboard — an unfixed G5 is disqualifying (`SUCCESS_METRICS.md:270`).
  2. **No live, grounded Groq turn by the start of stage S06 (AI integration)**: escalate to the orchestrator for a provider key/quota decision. If no working key exists by **T−8h**, G4 cannot be met as defined; the app ships in degraded mode and the pitch must not claim working AI (`SUCCESS_METRICS.md:106`). This also tests the "no credential we do not have" rule — Groq's free tier needs no card (`RESEARCH.md:61`), so a missing key is a process failure, not a constraint.
  3. **Seed audit fails** (<8 synthetic personas, <12 distinct canonical skills, or fewer than 2 items that only become top-ranked after the scripted profile edit): drop C's missing-skill badge to a plain teammate list and remove the "identifies missing skills" claim from the pitch (`PROBLEM_BRIEF.md:124`, `SUCCESS_METRICS.md:221`).
  4. **C not green by T−6h**: cut C entirely; the decision reverts to A spine + B-min, which still covers all five required surfaces.
  5. **Official rubric published and A is no longer the top-scoring shape under its weights**: re-open with `judge-simulator`. Only weights change; gates and probes stay (`SUCCESS_METRICS.md:17`).
  6. **Demo path not green by 85% of the window, or two rehearsals exceed 180s**: execute the ROADMAP cut order; never cut the demo path, fallback drill, deployment verification or security fixes (`ROADMAP.md:28-36`).
- **Evidence:**
  - Selection and ranking: `docs/analysis/evaluation/IDEA_EVALUATION.md:51-55` (combined scores), `:99-119` (recommendation and why-not-runner-up), `:124-136` (evidence thresholds and final call).
  - Concept design and explicit rejections: `docs/analysis/ideas/IDEAS.md:15-20` (constraints and spine), `:86-99` (top 3), `:101-115` (rejected ideas), `:117-124` (feasibility notes).
  - Yardstick: `docs/analysis/metrics/SUCCESS_METRICS.md:97-112` (gates G1–G8), `:155-170` (T1–T6), `:208-227` (probes P1–P12), `:263-276` (time-keyed cut lines), `:233-241` (judge-memory moment).
  - External constraints: `docs/analysis/research/RESEARCH.md:61` (Groq free tier), `:69-70` (Neon vs Render Postgres), `:72-73` (cold start, Vercel repo restriction), `:82` (seeded catalogue vs computed ranking), `:97` (no cron), `:120` (the wedge), `:48` (207-repo prior art).
  - Problem-side reading: `docs/analysis/problem/PROBLEM_BRIEF.md:26` (scope reading), `:77-87` (demo surface), `:124` (seed threshold), `:144-146` (decisions needed).
  - Live state at decision time: `hackforge status` → 5/34 tasks complete, stage S02 in progress, lease 2.3 held by `product-manager` on `DECISIONS.md` (observed 2026-12-11).
- **Owner:** product-manager

---

## Template

## D-XXX — Title

- **Date:**
- **Status:** proposed | accepted | superseded by D-XXX
- **Context:**
- **Decision:**
- **Alternatives considered:**
- **Consequences (positive / negative):**
- **Evidence:** _link to research, benchmark, or test output_
- **Owner:**
