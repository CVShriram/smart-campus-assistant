# Problem Brief — Smart Campus Assistant

> Owner: `problem-analyst` · Task 1.1 · Created: 2026-12-11
> Inputs: `AGENTS.md` (problem statement), `PROJECT_BRIEF.md`, `PROJECT_STATE.md`, `DECISIONS.md`, `ROADMAP.md`, `.hackforge/state.json`, plus the `problem-analysis` skill template.
> `docs/analysis/research/RESEARCH.md` did **not** exist when this was written (task 1.2 in flight). No market claim below is sourced from research; all are tagged.

## Verbatim problem

> "College students struggle with scattered academic schedules, opportunities, collaboration and campus updates across WhatsApp/email/websites/notice boards. Build an AI-powered Smart Campus Assistant (web or mobile) as a single intelligent platform. MVP must include: (1) AI Student Assistant for natural-language Q&A about academics/events/deadlines/opportunities with personalized responses based on student info; (2) Smart Event Discovery with recommendations based on interests/skills and event registration; (3) Team Formation AI that recommends teammates by complementary skills and identifies missing skills; (4) Smart Deadline Manager tracking assignments/exams/applications/registrations with reminders and urgency prioritization; (5) Opportunity Matching for internships/competitions/scholarships/projects matched to skills/interests. Tech: React/React Native, FastAPI/Node.js, PostgreSQL, LLM API, JWT, Vercel+Render. Constraints: 24h hackathon, working MVP (not just UI), no hardcoded recommendations, at least one AI feature genuinely works, data persists in DB, users can register and use app, must deploy. Deliverables: working app, GitHub repo, 3-min demo."
> — `AGENTS.md` / `PROJECT_BRIEF.md:7` `[FACT]`

No explicit judging rubric was provided anywhere in the repo (`PROJECT_BRIEF.md` still holds the blank template). `[FACT]`

## Explicit and implicit ask

| Layer | Ask | Why it is decisive |
| --- | --- | --- |
| Explicit | Five named capabilities, each with a real data path | Missing any one is a visible gap against the written brief |
| Explicit | React, FastAPI/Node, PostgreSQL, LLM API, JWT, Vercel+Render | Stack is listed as a requirement, so judges may check it |
| Explicit | 24h, deploy, GitHub repo, 3-min demo, users can register | These are pass/fail gates, not features `[FACT]` |
| Implicit | **One platform, not five pages.** "Single intelligent platform" plus a shared student profile is the only thing that makes five features one product | The differentiation is the shared profile → shared ranking engine, reused by Q&A, events, teams, deadlines, opportunities |
| Implicit | Recommendations must be *computed from stored profile data at request time*, not filtered from a static list keyed by user id | "No hardcoded recommendations" is the constraint judges most often poke at |
| Implicit | The AI must be grounded in the student's own rows (deadlines, skills, registered events), not a generic chatbot | "personalized responses based on student info" is the testable half of ask (1) |
| Sponsor/political | The LLM API must be visibly working and observable in the demo, with a labelled fallback | A hidden AI call cannot earn AI credit |

**Reading (chosen):** the seed *catalog* of events/opportunities may be pre-loaded content — that is data, not a recommendation. The *ranking and explanation* must be computed per-student and vary when the profile changes. Store this reading in `DECISIONS.md` so the team is not accused of staging. `[ASSUMPTION]`

**Conflict to report:** the prompt demands five full capabilities inside 24h, which is more than 24h of build. The constraint "at least one AI feature genuinely works" is the tie-breaker — it licenses depth on one AI core with thin, honest surfaces for the rest. `[ASSUMPTION]` (recommendation, not a fact)

## Users and moments of pain

| User | Moment | Pain | Cost |
| --- | --- | --- | --- |
| **Primary — active 2nd/3rd-year undergrad** (clubs, 3+ WhatsApp groups, rarely reads email) | Thursday night, wants to know what is actually due in the next 7 days | Has to reconcile WhatsApp forwards, an email digest, a notice board photo and a department page | Missed registration or a surprise submission `[ASSUMPTION]` |
| Same user | Wants to enter a hackathon/competition but lacks one skill | Messaging strangers one by one to ask who knows Flutter | Weeks of delay, or skipping the event `[ASSUMPTION]` |
| Same user | A scholarship/competition is announced | Announcement lives on a page they never visit | Discovers it after the deadline `[ASSUMPTION]` |
| **Secondary — club/event organizer or placement cell** | Posts an event | No single place with reach; relies on group forwards | Low turnout `[UNVERIFIED]` |
| **Tertiary — judge/demo viewer** | Watches 90 seconds | Cannot tell a real product from a mockup | Scores it as "just UI" `[ASSUMPTION]` |

No user interviews, surveys or quotes exist for this project. Every pain above is inference from the prompt's own list of channels. `[FACT]` (absence of evidence)

## Judging criteria → observable proof

The rubric is **not supplied** `[UNVERIFIED]`. Table below uses the standard hackathon weighting; `judge-simulator` must confirm or replace it.

| Criterion | Weight (assumed) | Observable proof in the demo | Fails if |
| --- | --- | --- | --- |
| Problem relevance | 10% | Judge hears one story: "one Thursday, four apps, one missed deadline" | Opening on architecture instead of a student |
| Working MVP (not UI) | 25% | Real login → real DB write → survives refresh and a second browser session | Anything needing manual data edits on stage |
| AI genuinely works | 25% | Live LLM answer that cites the student's own deadlines; profile edit visibly changes later recommendations | Static answer, echo of prompt, or an answer with no personalization |
| Technical execution / architecture | 15% | One profile table feeding all five surfaces; JWT auth; Postgres-backed | Five isolated hardcoded lists |
| UX / design | 10% | Clean single screen, clear next action, loading and empty states | Cold-start blank screen on stage |
| Originality / differentiation | 10% | Cross-feature link: an opportunity becomes a deadline, and a deadline becomes a team ask | Generic "Notion for students" |
| Deployment / completeness | 5% | Public Vercel URL + Render health endpoint returning 200 | Localhost-only |

Criteria that **cannot** be demonstrated in 90 seconds: real retention, real campus adoption, real organizer supply. Do not claim them. Say "next step" instead.

## Hard constraints / soft preferences

| Item | Type | Actionable consequence |
| --- | --- | --- |
| 24 hours total | Hard | Scope must be sequenced; 5 features × depth is impossible |
| React (web) or React Native | Hard | Choose **React web** — mobile adds build/store cost with no judging upside |
| FastAPI or Node | Hard | Pick one now; do not mix |
| PostgreSQL | Hard | No SQLite demo path; verify the managed DB survives restart |
| LLM API | Hard | Key + budget + rate limits must be confirmed before the AI lane starts |
| JWT auth | Hard | Register + login must be in the demo path, not stubbed |
| Vercel + Render | Hard | CORS and Render cold start must be handled before demo time |
| "No hardcoded recommendations" | Hard | Ranking lives in code/tables; profile changes must change output |
| Working MVP, deployed | Hard | Health endpoint + public URL verified with timestamps |
| 3-min demo (deliverable is 3-min, this brief plans 90s of product) | Hard | Script must fit 180s including intro and close |
| Single platform | Soft (strong) | Shared profile + matching service is the design constraint |
| Persistence of registrations | Soft → de facto hard | "Register for event" that does not persist is a demo loss |

Time budget is a live risk: `.hackforge/state.json` was created `2026-12-10T20:40Z`; today is 2026-12-11, so a large share of the 24h may already be spent. `[UNVERIFIED]` — validate with `hackforge status` before planning hours.

## Demo surface (90 seconds)

Single persona, one arc, no manual data entry.

1. **0–10s — Login.** Sign in as seeded student "Aarav, 3rd year CSE" (JWT). Profile panel shows skills, interests, and 3 upcoming items.
2. **10–35s — Ask the assistant.** Type: *"What should I focus on this week?"* Answer cites his actual top deadline by name and date, and one matched opportunity, with a short "why you" line. **This is the AI moment.**
3. **35–55s — Prove it is computed.** Edit the profile live (add skill "Flutter" or change interest). Re-run the same question or refresh the opportunity list; the ranking visibly changes. This defeats "hardcoded".
4. **55–75s — Team formation.** On a competition card, click *Find teammates*. Output: 2 recommended peers with complementary skills, plus a named **missing skill** and a one-line reason each.
5. **75–90s — Close the loop.** Register for the event; it appears in the deadline manager with an urgency score; hard-refresh the browser and it is still there. Close on: *"One screen instead of four apps — and it tells you what to do next."*

Fallback: if the LLM times out, the assistant returns a cached, clearly labelled "offline answer" the same shape as the live one, and the demo continues without an apology. `[ASSUMPTION — design requirement for ai-ml-engineer]`

## Facts vs assumptions

**Facts** `[FACT]`
- Problem statement, stack and constraints are as quoted above (`AGENTS.md`, `PROJECT_BRIEF.md:7`).
- Repo currently contains only documentation templates: no `backend/`, `frontend/`, `ai/`, `tests/` directories. Nothing is built yet (verified by directory listing).
- `docs/analysis/research/`, `docs/analysis/metrics/`, `docs/product/acceptance/` are empty.
- Stage S1 is `in_progress`; tasks 1.1 and 1.2 are claimed; 0/34 tasks complete (`PROJECT_STATE.md:46-50`).
- `DECISIONS.md` contains only D-001 (workspace bootstrap). No product decision is frozen.
- ROADMAP cut order exists and forbids cutting demo path, smoke test, security fixes, deployment verification (`ROADMAP.md:29-36`).

**Assumptions** `[ASSUMPTION]`
- Judges weight "working MVP" and "AI genuinely works" highest.
- Primary user is a web-using undergrad; React web is sufficient.
- A seeded catalog plus computed ranking satisfies "no hardcoded recommendations".
- One shared profile table can drive all five features without a redesign.
- 90 seconds is enough to show the loop; the remaining 90s of the 3-min demo is narrative.

**Accepted without validation** (deliberate, low cost if wrong): React web over React Native; one shared profile table as the design spine. Both are reversible within hours and cheaper to accept than to research. `[ASSUMPTION accepted]`

**Unverified** `[UNVERIFIED]`
- Actual rubric and any sponsor/API prizes.
- Whether an LLM API key with available budget exists.
- Render free-tier cold start and managed Postgres lifetime (check provider docs before committing).
- Whether any real campus event/opportunity data is obtainable, or the catalog must be synthetic.
- Remaining wall-clock time in the 24h window.

## Unknowns and cheap validation

| Unknown | Cheapest validation | Owner | Blocks |
| --- | --- | --- | --- |
| Rubric / prizes | Ask organizer or read event page | orchestrator | Metric weighting, feature priority |
| LLM key, model, rate limit, cost | One `curl` to the provider with the key; measure latency | ai-ml-engineer | AI lane start |
| Render + Vercel cold start behaviour | Deploy a hello-world API + health check today | devops-engineer | Demo reliability |
| Real event/opportunity data | Ask one club contact; if no answer in 30 min, go synthetic and label it | researcher | Content quality |
| Remaining time | `hackforge status` | orchestrator | Scope cuts |
| Team-formation viability with few users | Count seeded student profiles; need ≥8 with varied skills | product-manager | Feature 3 demo |

## Risks and disqualifiers

| Risk | Type | Probability | Impact | Mitigation | Disqualifying? |
| --- | --- | --- | --- | --- | --- |
| Five features in 24h → everything half-built | Scope | High | High | Build shared profile + ranking first; thin UI per surface; pre-agree cut order | No, if cut early |
| Recommendations look hardcoded | Judging | Medium | High | Live profile-edit demo beat; scores stored/derived, not literals | **Yes**, if literal arrays |
| AI answers ungrounded (hallucinated deadline) | Correctness | Medium | High | Retrieve student rows into the prompt; refuse when data absent; cite record ids | No, but destroys trust |
| LLM timeout / quota on stage | Demo | Medium | High | Timeout, labelled fallback, cached response, rehearsal | No |
| Render cold start / DB unreachable | Demo | Medium | Medium | Warm-up ping before demo; health check; keep-alive | No |
| Unseeded empty DB → blank first screen | Demo | Medium | High | Deterministic seed script, idempotent, re-runnable | No |
| Real student PII in seeds | Privacy/legal | Low | High | Synthetic personas only; no real names, emails or phone numbers | **Yes**, if real PII |
| API key exposed in frontend | Security | Medium | High | Server-side only; secret scan in CI | **Yes** |
| No deployment / broken URL | Delivery | Medium | High | Deploy hello-world on day one, not at the end | **Yes** |
| Team-formation shows only the demo user's friends | Product | Medium | Medium | Seed ≥8 diverse profiles; rank by complementary skill, explain why | No |
| Auth friction on stage (typo, 2FA) | Demo | Low | Medium | Pre-created demo account, password in script, warm session | No |

## Decisions needed (next three)

1. **Scope shape:** shared profile + one ranking engine + five thin surfaces, or three deep features and two stubs? Recommend the former and record it in `DECISIONS.md`.
2. **AI spine:** one grounded retrieval-and-ranking service reused by all five features, or five separate prompts? Recommend one service — it is cheaper, more testable, and is the "single platform" story.
3. **Data honesty:** synthetic catalog labelled as seeded demo data (recommended) versus waiting for real campus data that may never arrive.

## Handoffs

- `researcher`: confirm rubric, LLM/provider constraints, Render/Vercel free-tier behaviour, and whether real campus opportunity data is obtainable. Bring source URLs + dates.
- `judge-simulator`: replace the assumed weights and thresholds above with the real rubric; design the scoring sheet and the "is it hardcoded?" adversarial probe.
- `product-manager`: use the demo surface above as raw material for `PROJECT_BRIEF.md` MVP capabilities, non-goals and the 3-minute path.
