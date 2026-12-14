# Idea Evaluation — Smart Campus Assistant

> Owner: `judge-simulator` · HACKFORGE Task 2.2 · Date: 2026-12-11  
> Inputs read: `docs/analysis/ideas/IDEAS.md`, `docs/analysis/metrics/SUCCESS_METRICS.md`, `docs/analysis/problem/PROBLEM_BRIEF.md`, `docs/analysis/research/RESEARCH.md`, `DECISIONS.md` (all 2026-12-11).  
> Purpose: score ideas against the measurable rubric, red-team the serious contenders, rank a top 3, and recommend one build direction with explicit risk.

## 0. Rubric and scoring method (ASSUMPTION)

No official organizer rubric exists in the repo (`PROBLEM_BRIEF.md:12`, `SUCCESS_METRICS.md §0`). This evaluation uses the default judge-simulator weights from `SUCCESS_METRICS.md §2`. **ASSUMPTION:** if the real rubric appears, only weights change; checks/gates remain valid.

**Scale (1–5):** 1 = absent, 2 = claimed only, 3 = demoable, 4 = demoable + explainable, 5 = undeniable + reproducible.  
**Total score** = `Σ (weight × score) / 5` → 0–100. Weights sum to 100. Default floor is 1 (not 0); only hard gates can veto.

| ID | Criterion | Weight | Measurement anchor (from SUCCESS_METRICS) | Pass threshold (score ≥3) |
|---|---|---:|---|---|
| C1 | Impact / problem relevance | 30 | I1–I5: student-first story, 5 surfaces reachable/≥4 scripted/≥3 live, one-screen delta, sourced claims | Student pain clear, ≥3 surfaces shown live, one-screen "instead of 4 apps" visible |
| C2 | Novelty / differentiation | 20 | N1–N4: cross-feature loop edges, sourced gap, structured answer, visible without explanation | ≥2 loop edges visible, no unsourced "first/only" claims |
| C3 | Technical execution | 20 | T1–T6 + gates G3–G5: real auth/persistence, computed ranking, grounded AI, clean failure | Auth+persistence real, ranking changes on profile edit (P1/P3), AI grounded or honestly fallback |
| C4 | Demo quality | 20 | D1–D6: ≤180s, no manual entry, cold-start handled, clean console, fallback drilled | Two clean timed runs, ≤1 typed input, cold start labelled |
| C5 | Feasibility / ops risk | 10 | F1–F4: time left, free-tier fit, secrets safe, no single-person dependency | Neon/Groq/Vercel constraints respected, demo path green with rehearsal time |

**Hard gates (veto, not weighted):** G1 deployed, G2 register/use, G3 persists in Postgres, G4 ≥1 AI feature genuinely works (live + grounded), G5 no hardcoded recommendations (P1–P3), G6 no secrets/real PII, G7 repo commits in window, G8 3-min demo runs twice. A concept that cannot plausibly pass G4 or G5 is disqualified as the *core* product claim.

**Evidence rule:** score evidence, not ambition. A claim without a demo path scores lower. No score is justified by fabricated evidence; research gaps remain `UNVERIFIED` where noted.

## 1. Idea-by-idea scoring (all 10 ideas)

Scores are for the idea as a **standalone center of gravity**. Several are components (not full products); that is reflected in C1/C2.

| # | Idea | C1 (30) | C2 (20) | C3 (20) | C4 (20) | C5 (10) | Total /100 | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 1 | Thursday Command Center | 3 — clear student moment, but "todo dashboard" is familiar | 2 — no visible AI/loop differentiation by itself | 4 — deterministic urgency + SQL, easy to make real | 4 — simple, low-failure demo | 5 — lowest infra risk, survives LLM outage | **68.0** | Strong base shell; too generic to win alone |
| 2 | Profile-Graph Re-ranker | 4 — directly answers personalization + fragmentation across surfaces | 4 — live re-rank is a concrete anti-hardcode proof | 4 — weighted DB scoring feasible; pgvector optional (`UNVERIFIED` need) | 4 — profile edit is a high-signal 10s beat | 4 — depends on good seed data / visible score delta | **80.0** | Best spine candidate |
| 3 | Opportunity-to-Plan Loop | 4 — makes "single platform" real via action propagation | 3 — cohesion is valuable but less flashy alone | 4 — CRUD/joins, low algorithm risk | 3 — click-heavy flow can eat 90s | 4 — simple writes, but needs careful state handling | **72.0** | Good glue; risky as centerpiece |
| 4 | Grounded Campus Copilot (RAG-over-rows) | 4 — answers "what should I focus on?" in student terms | 3 — chatbot space crowded (207 repos, research §2); grounding helps but must be shown | 4 — Groq OpenAI-compatible + SQL retrieval feasible [21] | 3 — latency/rate-limit/fallback failure mode on stage | 3 — external LLM dependency; PII routing constraint [23] | **70.0** | Mandatory AI-proof component; risky as sole hero |
| 5 | Missing-Skill Team Builder | 4 — maps exactly to brief's "complementary skills + missing skills" | 4 — gap analysis/missing-skill badge is memorable and rare in campus tools (research §1b) | 4 — greedy coverage over DB profiles is inspectable | 4 — visual, easy to understand in 10s | 3 — needs ≥8 diverse seeded profiles; thin seeds look fake | **78.0** | Best differentiator |
| 6 | Explainable Match Cards ("Why you") | 3 — trust/supporting proof, not a user moment by itself | 4 — makes "not hardcoded" visible without speech | 4 — server-side sub-scores straightforward | 4 — small UI artifact, high judge value | 4 — small scope, but can clutter UI | **74.0** | Best trust/proof layer; pair with #2 |
| 7 | Cross-Type Urgency Engine | 3 — useful, but users feel it indirectly | 2 — expected prioritization behavior | 5 — pure function on read, no cron; fits free-tier constraints [24] | 3 — needs visible "why urgent" label | 5 — deterministic, no external dependency | **68.0** | Use as rule inside #1, not a headline |
| 8 | Live Audit Mode ("Prove it's not hardcoded") | 3 — trust signal, but niche | 5 — bold and memorable if clean | 2 — exposes internals, secret/PII leak risk, extra UI work | 2 — can slow demo and look messy | 2 — high scope/risk for 24h | **58.0** | Ambitious; only after core loop is stable |
| 9 | Campus Opportunity Radar | 3 — solves discovery but generic feed | 2 — commodity recommendation list | 4 — standard CRUD + ranking query | 3 — demoable but forgettable | 4 — low infra risk | **62.0** | Commodity without profile-edit proof |
| 10 | Morning Briefing Action Plan | 4 — actionable "next 3 moves" is user-friendly | 3 — nice framing, but depends on LLM quality | 3 — needs grounding/prompt discipline | 3 — can become vague/generic on stage | 3 — LLM + data completeness dependency | **66.0** | Good UX layer later; not core proof |

**Arithmetic check (spot checks):** #1 = (30×3 + 20×2 + 20×4 + 20×4 + 10×5)/5 = (90+40+80+80+50)/5 = 340/5 = 68.0. #2 = (120+80+80+80+40)/5 = 400/5 = 80.0. #5 = (120+80+80+80+30)/5 = 390/5 = 78.0. #8 = (90+100+40+40+20)/5 = 290/5 = 58.0. Weights sum 30+20+20+20+10 = 100.

## 2. Combined concepts evaluated (as proposed by IDEAS.md)

The innovation-agent's top 3 are combinations. These are the real build contenders.

| Rank candidate | Concept | C1 | C2 | C3 | C4 | C5 | Total /100 | Gate posture |
|---|---|---:|---:|---:|---:|---:|---:|---|
| A | **#2 Profile-Graph Re-ranker + #6 Explainable Match Cards** (shared scoring spine) | 4 | 4 | 4 | 5 | 4 | **84.0** | Strong for G5/G3/G2; does **not** by itself satisfy G4 (needs AI moment) |
| B | **#4 Grounded Campus Copilot (RAG-over-rows)** (AI proof) | 4 | 3 | 4 | 4 | 3 | **74.0** | Directly targets G4; weak alone on "platform" (C2) and has outage risk |
| C | **#5 Missing-Skill Team Builder + #3 Opportunity-to-Plan Loop** (differentiator + cohesion) | 4 | 4 | 4 | 4 | 3 | **78.0** | Supports G2/G3/G5 if computed; does not satisfy G4 alone; C5 depends on seed quality |

**Combined MVP shape score (A spine + B minimal grounded assistant + C team-gap slice + #1/#7 shell):** C1=5, C2=4, C3=4, C4=4, C5=3 → (150+80+80+80+30)/5 = **84.0**, but with better gate coverage (G4 satisfied) than A alone. This is the recommended build shape; the organizing winner is A.

## 3. Red-team (top 3 contenders)

### A — #2 + #6 Profile-Graph Re-ranker + Explainable Match Cards (Winner candidate)

| Attack | What breaks / why it looks fake | Evidence / probe | Required response |
|---|---|---|---|
| "Hardcoded" accusation | Rankings don't visibly change after profile edit; "why you" text is static. | P1 profile delta, P2 catalogue delta, P3 fresh user (G5). | Store profile/skills in DB; compute score server-side per request; return score components; show before/after top-3 on ≥2 surfaces. |
| Math is arbitrary / hand-wavy | Weights (40/30/20/10) look invented; judge asks "why 40?". | T4 hand recompute. | Publish weights in UI/API; make them simple and consistent; be honest: "transparent heuristic, not ML" (acceptable if reproducible). |
| Bad seed data hides the effect | Adding "Flutter" doesn't move anything because no Flutter-tagged rows exist or all rows already match. | Pre-demo seed audit. | Seed must include at least 2 items that only become top-ranked after Flutter/Mobile is added; test P1 on deployed app. |
| Demo-trick risk | Profile edit is pre-baked or UI-only; refresh resets. | G3 persistence + P7 second device. | Persist profile update via API; refetch from DB; verify after hard refresh and second browser. |
| Cold start kills the "live" moment | Render free sleeps 15 min; first request takes ~60s (research §4). | D3 cold start. | Warm `/health` 2 min before demo; show "waking up" state; keep frontend static on Vercel. |

### B — #4 Grounded Campus Copilot (RAG-over-rows)

| Attack | What breaks / why it looks fake | Evidence / probe | Required response |
|---|---|---|---|
| "It's just ChatGPT" | Answer is generic, no DB citations, could be produced without student data. | G4, P5 prompt echo/join, I/T5. | Retrieve user-specific rows by SQL; include row IDs/names/dates in prompt context; render "Based on your deadlines & profile" + cited items. |
| Hallucinated deadline/date | LLM invents an exam or wrong date. | P4 ungrounded question, G4 "0 fabrications". | Constrain prompt to retrieved rows only; refuse/label when data absent; cap to 1 call/turn; prefer deterministic formatting of dates. |
| LLM timeout / 429 on stage | Groq rate limit or network lag causes spinner. | D5 fallback drill, P6 provider down. | 1 call/user turn, cache repeats, handle 429 with `retry-after` (research handoff [21]); deterministic fallback labelled "Offline answer" in same shape. |
| PII/privacy leak | Student data sent to provider with training-on-content terms. | G6, research [23]. | Use Groq for demo PII (research recommendation); send minimum needed fields; no secrets in frontend. Gemini free tier avoided for PII. |
| Empty/new user looks broken | New account has no rows; assistant gives nonsense. | P3 fresh user. | Honest empty-state prompt ("add courses/deadlines/interests") and grounded refusal/generic labelled response. |

### C — #5 + #3 Missing-Skill Team Builder + Opportunity-to-Plan Loop

| Attack | What breaks / why it looks fake | Evidence / probe | Required response |
|---|---|---|---|
| Team matching is trivial/fake | Only 2-3 seeded users, all same skills; "missing skill" always same. | P8 teammate logic. | Seed ≥8 diverse synthetic personas with ≥12 distinct canonical skills; verify coverage/gap by hand. |
| "Complementary" is undefined | Recommends similar people, not gap-fillers. | P8, T4 explainability. | Use explicit coverage score (`gain = missing skills covered - redundancy penalty`); show "covers X, missing Y" per recommendation. |
| Loop is a demo trick | "Track this" doesn't create a real deadline row; disappears on refresh. | G3, P7, N1-e1. | One API write creates deadline/registration row with FK to opportunity; UI refetches; hard refresh proves persistence. |
| Too many clicks / broken state | Flow exceeds 90s or partial write leaves orphan state. | D1, D4, C4. | Limit to 2 clicks max ("Track this", "Find teammates"); handle errors with visible message; no multi-step wizard. |
| Skill normalization chaos | "ReactJS" vs "React" vs "react" breaks matching. | Static audit / demo. | Canonicalize with small seeded skill list (O*NET names optional, CC BY 4.0 [31]); lowercase/trim normalization; ESCO data licence remains `UNVERIFIED` so prefer O*NET/small list. |

## 4. Ranked top 3 (with rationale)

| Rank | Concept | Total | Why this rank | Main risk |
|---:|---|---:|---|---|
| **1 (Winner / spine)** | **A: #2 Profile-Graph Re-ranker + #6 Explainable Match Cards**, implemented inside #1 Command Center shell with #7 urgency rule | **84.0** | Directly defeats the highest-risk judge probe ("is this hardcoded?") with a 10-second live proof (P1). Gives one scoring service reusable across all 5 required surfaces, making "single platform" credible (N1). Deterministic, low infra risk, easy to explain (T4). Highest demo-quality upside because the profile-edit moment is visible and memorable. | If seed data is poor, the re-rank is invisible and the proof backfires (G5 failure). Also A alone does not satisfy G4. |
| **2 (Mandatory AI proof)** | **B: #4 Grounded Campus Copilot (RAG-over-rows)**, minimal scope (1 endpoint, 1 call/turn, deterministic fallback) | **74.0** | Required to satisfy G4 ("at least one AI feature genuinely works") and the brief's personalization ask. Grounded retrieval over DB rows differentiates from generic chatbot (research §2). Groq free tier is sufficient (30 RPM/1000 RPD) [21]. | LLM latency/429/hallucination on stage. Mitigated by fallback, but fallback alone cannot be claimed as "AI works" (G4 rule). |
| **3 (Differentiator)** | **C: #5 Missing-Skill Team Builder + #3 Opportunity-to-Plan Loop** | **78.0** | Delivers the brief's most specific requirement (complementary teammates + missing skills) and makes the product feel unified (opportunity → deadline/team). Mostly DB/algorithmic, no new infra. Strong "judge memory" visual (missing-skill badge). | Seed/profile realism and scope creep. If built before spine is stable, it steals time from G1-G5. |

## 5. Recommendation (one)

**Recommend: Build A as the organizing spine, with B as a mandatory minimal AI slice, and C as the differentiator only after the A+B demo path is green.**

**Selected winner (organizing principle): A — Profile-Graph Re-ranker + Explainable Match Cards.**

Why:
- It is the only concept that turns the brief's hardest constraint ("no hardcoded recommendations") into a positive demo moment.
- It creates one shared scoring/profile service that naturally powers all 5 required surfaces (assistant context, event ranking, team matching, deadline urgency context, opportunity ranking) — cheapest path to "single intelligent platform".
- It is deterministic and survives LLM failure; this protects C3/C4/C5.

**Non-negotiable companion (gate-driven):** include B at minimum viable level because G4 requires at least one genuinely working AI feature. B is not the winner for product shape, but it is a release gate.

**Risk of choosing A as winner:**
- **G4 gap:** team may over-invest in scoring and ship a beautiful deterministic app with no live AI — disqualifying on the brief's AI constraint. *Control:* build B's grounded endpoint early; cap it to one call/turn.
- **Seed fragility:** the profile-edit proof depends on seeded catalog/profile diversity. *Control:* precompute a scripted P1 scenario ("add Flutter") with known before/after.
- **Over-explanation:** score breakdown clutter can hurt C4. *Control:* show max 3 factors ("skill match, interest, deadline proximity") per card.

### Why not the runner-up?

**Why not B (Grounded Copilot) as winner:** B scores 74.0 vs A's 84.0. It satisfies G4, but it is weaker on C2/C5 and dangerous as the product's center: a generic chatbot is exactly the crowded pattern (207 similar repos, research §2), and a live LLM introduces latency/429/hallucination/privacy failure modes on stage. If the model times out and the fallback runs, the product can still demo but loses the "AI genuinely works" proof. B is essential as a component, but making it the spine would optimize for the riskiest surface instead of the most defensible proof.

**Why not C (Team Builder + Loop) as winner:** C scores 78.0 and is the best differentiator, but it depends on seeded persona quality and takes UI/flow time. It also does not satisfy G4. As a spine it risks becoming a narrow "team matcher" demo that under-serves the 5 required surfaces. It wins as the "wow" second moment after A proves personalization and B proves AI.

## 6. Evidence needed before build commit (pass thresholds / cut lines)

| Decision / claim | Evidence required | Pass threshold | Cut line (if unmet) |
|---|---|---|---|
| "No hardcoded recommendations" | P1/P2/P3 on deployed app; API returns numeric score components; one ranking module | 3/3 probes change ranking; 0 per-user literal lists | Cap C2/C3 at 2; if ≤1/3, disqualifying (G5) — stop and fix ranking path |
| "AI genuinely works" | Live Groq call with DB-grounded citations; provider/key active; fallback drill separate | ≥2 DB citations, 0 fabricated dates/titles, labelled fallback 1/1 | If only fallback works, G4 unmet — do not claim AI works; fix before judging |
| "Single platform" | N1 loop edges e1–e3 | ≥2/3 edges shown live | Drop "platform" claim; present as integrated dashboard (C2 capped at 2) |
| Demo reliability | D1/D3/D5, G8 | 2 rehearsals ≤180s; cold start labelled; fallback drilled | Cut surfaces from script (not code) per ROADMAP order; never cut rehearsal/fallback drill |
| Data honesty | Seed labels + no real PII | 0 real identities; seeded catalog labelled "sample data" | Remove real PII immediately (G6 disqualifier) |
| Stack/ops constraints | Neon (not Render PG), Vercel personal repo, server-side LLM key | F2 3/3 confirmed in DEPLOYMENT notes | Switch DB/hosting config before feature work |

## 7. Final judge-simulator call

- **Green-light build:** A + B(min) + #1/#7 shell, then C if green by T−6h.
- **Kill/avoid:** #8 Live Audit Mode before core is stable; #9 as standalone; any hardcoded per-user list; Gemini free tier for PII; Render Postgres.
- **Judge-memory moment to protect:** *"One screen instead of four apps — and it re-ranks itself when your skills change."* (SUCCESS_METRICS §6). The profile-edit re-rank must happen before t=60s.
- **Disqualifiers to watch:** G4 fake AI, G5 hardcoded ranking, G6 leaked key/real PII, G1 no public URL. 

*No scores are based on fabricated evidence. Rubric weights are ASSUMPTION per SUCCESS_METRICS §0.*