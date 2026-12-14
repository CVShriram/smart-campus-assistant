# Idea Portfolio — Smart Campus Assistant

> Owner: `innovation-agent` · Task 2.1 · Date: 2026-12-11  
> Inputs read: `docs/analysis/problem/PROBLEM_BRIEF.md`, `docs/analysis/research/RESEARCH.md`, `PROJECT_BRIEF.md`, `DECISIONS.md` (all 2026-12-11).  
> Purpose: 10 differentiated solution concepts for the 24h Smart Campus Assistant. These are *product angles/hooks* that all preserve the 5 required MVP capabilities (AI Assistant, Event Discovery, Team Formation, Deadline Manager, Opportunity Matching). The winner is handed to `judge-simulator` before `product-manager`.

## Design constraints (non-negotiable)

| Constraint | Consequence for ideas |
|---|---|
| 24h, working MVP, deployed (Vercel+Render) | One thin vertical slice per surface; shared backend spine; no new infra. |
| 5 required capabilities | No idea may drop a surface; differentiation is in how they connect. |
| No hardcoded recommendations | Every ranking = computed score from DB rows at request time; profile edit must visibly re-rank output. |
| ≥1 AI feature genuinely works | At least one live LLM call grounded in student DB rows, with labelled fallback. |
| Data persists in DB; register/use | PostgreSQL (Neon, not Render PG — expires 30d per research [24]). JWT auth real. |
| Stack: React/React Native, FastAPI/Node, PostgreSQL, LLM API, JWT | Prefer React web (lower build cost). One backend. |
| Demo = 3 min; product moment = 90s | One persona, one arc, no manual data entry on stage. |
| Risks to design around | Render cold start (~60s) → warm `/health`; no cron on free tier → compute urgency on read; Gemini free tier trains on content → prefer Groq for PII; Vercel Hobby cannot connect to Git-org repo. |

**Design spine (from research §6):** a single skill-and-deadline graph owned by one student, read/written by all five surfaces. Falsifiable test: change profile → recommendations change.

## Idea table (10 ideas, 4 angles)

Angles used: **A = User moment/product framing**, **B = AI/tech mechanism**, **C = Experience/interaction model**, **D = Trust/proof model**.

| # | Name | Angle | Insight | 90-second demo | Feasibility | Novelty | Risk |
|---|---|---|---|---|---|---|---|
| 1 | **Thursday Command Center** *(boring-but-certain)* | A | Students don't need 5 tools; they need "what matters this week" across types. | Login as Aarav → dashboard shows top 3 urgent items (exam + app deadline + event) with one urgency score → ask "what should I focus on?" → grounded answer cites those rows. | **High.** Pure SQL + deterministic urgency function + one LLM call. All verified (Neon, Groq). | Low-Med | Feels generic if cross-type urgency isn't visible. |
| 2 | **Profile-Graph Re-ranker** | B | One shared profile vector/feature row can power every surface; the demo proof is a live re-rank. | Add skill "Flutter" to profile → refresh Opportunities & Events → ranking/order changes live; assistant mentions Flutter in "why you". | **High.** Weighted score over DB columns; optional pgvector for recall (pgvector available on Neon [26]). | Med | Scoring weights look arbitrary unless explained. |
| 3 | **Opportunity-to-Plan Loop** | C | An opportunity is useless until it becomes a deadline + a team + a next action. | Open a hackathon card → "Add to my plan" creates deadline + registers interest → "Find teammates" shows complementary peers + missing skill → all persisted after refresh. | **High.** CRUD + joins across existing tables; no external API. | Med-High | Needs tight UI; too many clicks kills 90s. |
| 4 | **Grounded Campus Copilot (RAG-over-rows)** | B | Personalization is only credible if the answer cites the student's actual DB rows. | Ask "What should I focus on this week?" → LLM receives retrieved deadlines/events/opps for this user → answer names "DBMS Midterm (Mar 14, urgency 92)" and "ACM Hackathon (matches Flutter)". Fallback shows labelled deterministic answer. | **High.** Groq OpenAI-compatible [21]; retrieval is SQL. Fallback = template over same rows. | Med | Hallucination if retrieval omitted; must cap to 1 LLM call/turn. |
| 5 | **Missing-Skill Team Builder** | A | Team formation's real value is not "people like you" but "who covers what you lack." | On hackathon card click "Find teammates" → shows 2 peers with complementary skills + "Missing: UI Design" badge + one-line reasons. Uses seeded 8+ diverse profiles. | **High.** Greedy set-cover over profile skills; O*NET/ESCO for canonical names [28,31] (or small seeded taxonomy). | High | Looks fake if seeded profiles are thin; needs ≥8 diverse personas. |
| 6 | **Explainable Match Cards ("Why you")** | D | "No hardcoded recommendations" is best proven by showing the math, not claiming it. | Each opportunity/event card shows score breakdown: skill match 40%, interest 30%, deadline proximity 20%, history 10% (example weights) + "because you have X, due in Y days". | **High.** Compute sub-scores server-side; render bars/text. | Med | Over-explaining clutters UI; keep to 3 factors. |
| 7 | **Cross-Type Urgency Engine** | B | Deadlines feel different (exam vs form vs hackathon) but students see them in separate channels. | Deadline Manager lists assignments/exams/apps/registrations in one sorted view; urgency = f(days_left, type_weight, user_load) computed on read. "Why urgent" label shown. | **High.** Pure function on read (no cron) — fits Render free constraints [24]. | Med | Type weights feel subjective; make them visible/configurable. |
| 8 | **Live Audit Mode ("Prove it's not hardcoded")** | D | Judges distrust AI demos; make the computation inspectable live. | Toggle "Show scoring" → panel reveals retrieved rows, score components, and LLM prompt summary (no secrets). Edit profile → numbers change in real time. | **Med.** UI work + careful not to leak secrets/PII. Needs discipline. | High | Risky if it exposes messy internals or slows demo; ambitious. |
| 9 | **Campus Opportunity Radar** | A | Students miss opportunities because they never visit the right page; match should feel like a personalized feed. | After onboarding (skills/interests), Opportunities tab shows ranked internships/competitions/scholarships/projects with "Apply/Register" → creates tracked deadline. Empty-state prompts profile completion. | **High.** Standard CRUD + ranking query. Seeded catalog labelled sample data. | Low-Med | Commodity "recommendation feed" unless tied to profile edit proof. |
| 10 | **Morning Briefing Action Plan** | C | A chatbot is passive; a briefing tells the student the next 3 actions. | Home screen shows "Today's 3 moves": submit X (due 2d), register for Y (matches skills), message Z (missing teammate skill). Generated from ranked DB rows; LLM phrases it naturally. | **Med.** Needs good prompt + retrieval; fallback = deterministic template list. | Med-High | LLM may produce vague actions; must ground in real row IDs. |

## Detailed cards for top 5

### Idea 1 — Thursday Command Center (boring-but-certain base)
- **Insight:** The pain is fragmentation across time, not missing information. A single prioritized view across exams/assignments/applications/registrations wins trust faster than a clever chatbot.
- **90-second demo:** Login → home shows "This week" with 4 items across types sorted by urgency score (color + number) → click one to see source/details → ask assistant "What should I focus on this week?" → answer cites top 2 items by name/date.
- **Core technical bet:** A deterministic urgency function `score = type_weight * g(days_left) * h(completion)` computed on read is enough to feel "smart" without LLM risk.
- **Reuse:** Neon Postgres for persistence; FastAPI/Node for `/deadlines/urgency`; React dashboard; Groq only for the natural-language summary (optional enhancement).
- **Hard part:** Making cross-type urgency feel fair (an exam in 5 days vs an application tonight) — weights must be visible and defensible.
- **Unfair advantage:** Zero external dependency for the core value; survives LLM outage; easiest to deploy and demo reliably.
- **Why it could fail:** Looks like a todo list; judges may score "AI" low unless the grounded assistant is also shown.

### Idea 2 — Profile-Graph Re-ranker (the spine)
- **Insight:** The only defensible answer to "no hardcoded recommendations" is a live profile mutation that re-ranks outputs. The profile is the product.
- **90-second demo:** Show Opportunities ranked for Aarav (React, ML interests) → edit profile to add "Flutter" + interest "Mobile" → re-run/reload → "Flutter Hackathon" jumps up; card shows "why you: Flutter (new), Mobile interest". Same profile feeds assistant, events, team matching.
- **Core technical bet:** A small weighted scoring function over normalized profile fields (skills/interests/tags) yields visibly different rankings; pgvector cosine similarity can be added for recall if time allows (`UNVERIFIED` whether embeddings needed at seed scale — SQL overlap may suffice).
- **Reuse:** Neon + pgvector [25,26]; O*NET/ESCO skill names for normalization [28,31]; one `recommendations` service/module used by all 5 surfaces.
- **Hard part:** Keeping scoring deterministic and explainable while still feeling personalized; avoiding per-surface duplicated logic.
- **Unfair advantage:** Directly defeats the judge's hardest probe ("is this hardcoded?") in 10 seconds.
- **Why it could fail:** If profile edit doesn't obviously change top results (bad seed data), the proof backfires.

### Idea 4 — Grounded Campus Copilot (RAG-over-rows) (AI proof)
- **Insight:** A generic chatbot is commodity (207 GitHub repos per research §2). A copilot that answers from *this student's* DB rows is verifiably personal.
- **90-second demo:** Type "What should I focus on this week?" → backend retrieves Aarav's upcoming deadlines/opportunities/events (SQL) → Groq generates answer citing real names/dates/urgency → UI shows "Based on your deadlines & profile" label. Pull network/LLM? fallback returns deterministic templated summary labelled "Offline mode".
- **Core technical bet:** Retrieval-then-generate with strict context packing (only user's rows) prevents hallucination and keeps tokens low.
- **Reuse:** Groq API (free, OpenAI-compatible, 30 RPM/1000 RPD [21]); FastAPI/Node endpoint; prompt template; deterministic fallback builder.
- **Hard part:** Prompt/format discipline so the model cites rows, not invents them; handling empty-profile/new-user case.
- **Unfair advantage:** Satisfies "at least one AI feature genuinely works" and "personalized based on student info" in one moment.
- **Why it could fail:** LLM timeout/rate limit on stage (mitigate: warm, cache, fallback); Gemini free-tier PII training risk if wrong provider chosen [23].

### Idea 5 — Missing-Skill Team Builder (differentiator)
- **Insight:** Teammate matching is only useful when it explains *complementarity* and the *gap*. "Similar students" is the wrong optimization.
- **90-second demo:** Open "Campus Hackathon" event → "Build my team" → system picks from seeded students: recommends Priya (UI/Design, covers gap) and Dev (Backend) → shows "Your team covers: React, ML, Backend, UI. Missing: Pitch/Presentation" → register team interest; persists.
- **Core technical bet:** Greedy coverage score: `gain(candidate) = |candidate.skills ∩ needed_missing| - λ*|candidate.skills ∩ already_covered|` over DB profiles. Simple, inspectable, no ML training.
- **Reuse:** Seeded student profiles (≥8 diverse, synthetic); O*NET/ESCO skill labels [28,31]; Postgres joins.
- **Hard part:** Seeding realistic diverse profiles and making "missing skill" computation obviously correct.
- **Unfair advantage:** Directly matches the brief's required output ("recommends teammates by complementary skills and identifies missing skills") and is rare in campus tools (SkillLinkr lacks gap analysis per research §1b).
- **Why it could fail:** With too few users/profiles the match looks trivial; must ship deterministic seed data.

### Idea 3 — Opportunity-to-Plan Loop (cohesion)
- **Insight:** The "single intelligent platform" claim becomes real when one action propagates across surfaces (opportunity → deadline → team → assistant context).
- **90-second demo:** Aarav opens a matched scholarship → clicks "Track this" → deadline appears in Deadline Manager with urgency → assistant now includes it in "focus this week" → refresh proves persistence.
- **Core technical bet:** Shared IDs/relations (user, opportunity, deadline, registration) so surfaces are views over the same records, not separate lists.
- **Reuse:** Postgres FK relations; single REST API; React state refetch.
- **Hard part:** Keeping the flow to 2 clicks; avoiding broken state when one write fails.
- **Unfair advantage:** Makes the 5 features feel like one product (the brief's implicit ask) rather than 5 tabs.
- **Why it could fail:** Scope creep into workflow builder; must be a thin link, not a project-management system.

## Top 3 recommendation

Ranked for *judge memory × 24h feasibility × requirement coverage*.

| Rank | Idea | Why | Tradeoff |
|---|---|---|---|
| **1 (build this spine)** | **#2 Profile-Graph Re-ranker + #6 Explainable Match Cards** (combined) | Directly satisfies "no hardcoded recommendations" with a live, inspectable proof. One scoring service feeds all 5 surfaces — cheapest way to make 5 features coherent. High feasibility (SQL/weighted score). | Needs careful seed data so the re-rank is visible; explanation UI must stay small. |
| **2 (AI proof)** | **#4 Grounded Campus Copilot (RAG-over-rows)** | Satisfies "at least one AI feature genuinely works" and "personalized based on student info". Groq free tier is sufficient (1k RPD) [21]. Deterministic fallback manages demo risk. | LLM adds latency/failure mode; must not send PII to Gemini free tier [23]. |
| **3 (differentiator)** | **#5 Missing-Skill Team Builder + #3 Opportunity-to-Plan Loop** (combined) | #5 delivers the brief's most specific requirement (complementary skills + missing skills) in a memorable visual. #3 makes the platform feel unified. Both are DB-join/algorithmic, low infra risk. | Team formation needs ≥8 seeded diverse profiles; loop must be limited to one-click actions. |

**How they combine (recommended MVP shape):** Use #1 as the shared engine, #2 as the AI moment, #3 as the "wow" interaction. #1 Thursday Command Center is the layout shell. #7 Cross-Type Urgency Engine is the scoring rule inside it. This yields all 5 required surfaces with one spine.

**Explicitly ambitious pick:** #8 Live Audit Mode — build only if the core loop is stable; it is high-judge-impact but can leak secrets / eat UI time.  
**Explicitly boring-but-certain pick:** #1 Thursday Command Center + #7 Urgency Engine — deterministic, demo-safe, works even with no LLM.

## Ideas explicitly rejected (and why)

| Rejected idea | Why rejected |
|---|---|
| Real WhatsApp/Email/notice-board ingestion | Requires integrations/OAuth/scraping permissions; unavailable in 24h; brittle on demo. Seeded catalog is acceptable if ranking is computed. |
| Auto-scrape live campus opportunities | No verified public campus-events API (research §3.2); scraping is legal/fragile and not demo-reliable. |
| Push-notification reminder system (cron/SMS/email) | No cron on free tiers; Render ephemeral FS; Vercel 300s cap (research §4). Compute urgency on read instead. |
| Fine-tuned / self-hosted model | No time, no GPU, unnecessary. Groq API is sufficient. |
| Gemini free tier as primary for student PII | Free tier content may be used to improve products [23]. Privacy/disqualifier risk. |
| Real social graph / friend import | Needs real users and OAuth; empty graph on demo. Use seeded synthetic profiles. |
| Blockchain/credential verification | Unrelated to pain; adds complexity; no judging upside. |
| Full calendar sync (Google/Outlook OAuth) | OAuth consent + token handling eats hours; Reclaim already owns this niche (research C5). |
| Mobile-native (React Native) build | Build/store cost, no judging upside over web; React web chosen per problem brief. |
| Five separate AI prompts/services per feature | Contradicts "single platform"; harder to test; duplicates failure modes. One grounded service + deterministic scorers preferred. |
| Hardcoded "recommended for you" lists keyed by user id | Directly violates "no hardcoded recommendations"; disqualifying (problem brief §141). |

## Evidence / feasibility notes

- LLM: Groq free = 30 RPM, 1000 RPD, OpenAI-compatible; 1 call/user turn + cache + `retry-after` on 429 [21]. Gemini free tier trains on content; paid differs [22,23] — **use Groq for demo PII**.
- DB: Neon free Postgres permanent, 1GB, scale-to-zero ~few hundred ms, pgvector included [25]. Render Postgres free expires 30 days [24] — **do not use**.
- Hosting: Render free web spins down after 15 min, ~1 min cold start; warm `/health` before demo [24]. Vercel Hobby cannot connect to Git-org repos [27].
- Taxonomy: O*NET CC BY 4.0 (safe to embed with attribution) [31]; ESCO data licence `UNVERIFIED` [28,29] — prefer O*NET or small seeded canonical skill list.
- Prior art gap: no incumbent covers >2 of 5 surfaces for an individual student without institution contract (research §1, §6). 207 similar GitHub repos means chatbot-only is not differentiating (research §2).
- `UNVERIFIED`: exact Gemini RPM/RPD numbers; Groq p50 latency; ESCO data licence; real campus data availability; remaining hackathon wall-clock time. None block the top-3 concepts.

## Handoff

- **To `judge-simulator`:** score top 3 (combined concepts) against the assumed rubric in `PROBLEM_BRIEF.md` §4; run the "is it hardcoded?" adversarial probe; confirm whether #8 Audit Mode is worth the scope.
- **To `ai-ml-engineer`:** confirm Groq model choice (`gpt-oss-120b` vs `20b` per latency), prompt shape for grounded Q&A, and fallback contract; verify 1-call-per-turn budget.
- **To `product-manager` (after judge ranking):** convert winning combo into MVP capabilities, non-goals, and the 90s demo script; keep the profile-edit re-rank beat.
- **To `system-architect`:** design the shared profile + scoring service + retrieval context builder; enforce Neon, JWT, server-side LLM key, deterministic urgency function.
