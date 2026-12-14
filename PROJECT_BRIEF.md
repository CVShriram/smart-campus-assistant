# Project Brief — smart-campus-assistant

> Owner: `product-manager` · Task 3.1 · Frozen 2026-12-11 (UTC) · Implements `DECISIONS.md` D-002. Inputs: `PROBLEM_BRIEF.md`, `RESEARCH.md`, `IDEAS.md`, `IDEA_EVALUATION.md`, `SUCCESS_METRICS.md`; D-002 wins any conflict. Given/When/Then detail is in `docs/product/acceptance/ACCEPTANCE.md` (task 3.2); this file sets scope.

## One-sentence pitch

**Students run their whole week from one rank-ordered screen — deadlines, events, opportunities and teammates scored against their own skills — and it visibly re-ranks the moment their profile changes.**

Close with (≤20 words, `SUCCESS_METRICS.md:235`): *"One screen instead of four apps — and it re-ranks itself when your skills change."*

## Target user

- **Who:** active 2nd/3rd-year CSE/IT undergrad; 3+ club WhatsApp groups, weekly email, never the notice board (`PROBLEM_BRIEF.md:34`).
- **Moment:** Thursday night — "what is due in the next 7 days, and what do I do about it?"
- **JTBD:** turn scattered deadlines, events and opportunities into one ordered next action, and find people who cover the skills they lack.
- **Before → after:** four apps and forwards (missed registration, forgotten submission, weeks asking around) → one screen where every card says *why* it is there, and a registration becomes a tracked deadline.

## Why now

A campus chatbot alone is worthless (207 near-identical repos, top 6★ — `RESEARCH.md:48`); no incumbent covers more than two of the five surfaces for one student without an institution contract (`RESEARCH.md:32`, `:120`); the stack fits permanent free tiers (`RESEARCH.md:61`, `:70`, `:72`).

## MVP capabilities

Four capabilities deliver all five required features on one scoring spine. One capability = one visible outcome = one demo step. All pass conditions are observed on the **deployed** URL.

| # | Capability | Feature(s) | Demo step | Pass condition |
| --- | --- | --- | --- | --- |
| **C0** | JWT auth, registration, persistence (enabling, not a centerpiece) | — (gates) | 1 | Fresh profile registers, lands authenticated, writes once, sees it after refresh; protected route 401 without token, 200 with (G1–G3, T1) |
| **C1** | One-screen command center with cross-type urgency | (4) Deadline Manager | 2 | ≥3 of 4 content types visible without scrolling; numeric urgency + "why urgent" from `days_left × type_weight × load` on read; equal-due-date items of different types order by published weight; a due-date change reorders with no restart or DB edit (I3, T4, P9, P10) |
| **C2** | Ranked discovery with "why you" cards, registration and tracking | (2) Event Discovery, (5) Opportunity Matching | 3, 5, 6 | One ranking module returns numeric sub-scores per card; adding "Flutter" changes top-1 on ≥2 of 3 ranked surfaces, or reorders top-3 with visible deltas, after refresh and no deploy (P1); a catalogue row's required-skill edit re-ranks without restart (P2); "Register"/"Track this" persists across refresh, re-login and second browser (G3, N1-e1, P7) |
| **C3** | Grounded AI assistant | (1) AI Student Assistant | 4 | Live call cites ≥2 of the caller's own rows by name and date, 0 invented dates/titles, ≥1 structured element (G4, N3); no backing rows → grounded refusal (P4); key off or 429 → same shape labelled "offline answer" (P6, D5); one call per turn, cached repeats |
| **C4** | Missing-skill team builder | (3) Team Formation | 5 | 2–3 seeded peers, each covering ≥1 skill the team lacks with a one-line reason, plus a **named missing-skill list**, by greedy coverage over ≥8 synthetic personas and ≥12 canonical skills (P8) |

**Scope reading (fixed):** the seeded catalogue is **data, not a recommendation** — only ranking and explanation must be computed and must change with the profile. Seeds are synthetic and labelled "sample content" (`DECISIONS.md:30`, `PROBLEM_BRIEF.md:26`). Mapping: (1)→C3, (2)→C2, (3)→C4, (4)→C1, (5)→C2. One ranking module serves every surface and the assistant context; no per-surface literal lists.

## Explicit non-goals

Not built in this window, not claimed on stage:

- **No WhatsApp / email / notice-board ingestion or scraping** — needs OAuth/credentials the team lacks; no verified public campus-events API (`RESEARCH.md:82`).
- **No push/SMS/email reminders, no cron, no persistent disk** — free tiers lack a reliable scheduler; urgency and next-reminder are computed on read (`RESEARCH.md:97`).
- **No React Native app** (web only, `PROBLEM_BRIEF.md:63`), **no real campus or student data** (zero real PII, G6).
- **No LLM-generated rankings or scores** — deterministic, hand-recomputable rankings; the model only phrases a grounded answer.
- **No embeddings/pgvector, calendar OAuth, social graph, chat, resume builder, organizer/admin console, payments or Live Audit Mode (#8).**
- **No adoption, retention, accuracy or "first/only" claims** (`SUCCESS_METRICS.md:249-257`).

## Demo path (90 s arc inside a 180 s slot)

Seeded persona Aarav (3rd-year CSE); no manual entry except one planned one-click skill edit; 150 s speech target for headroom (D1).

| t | Action | Visible result | Metric |
| --- | --- | --- | --- |
| 0–10 s | Open deployed URL, sign in (pre-filled account) | Authenticated dashboard with name and skills | I1, G2 |
| 10–25 s | Show "This week" | ≥3 content types; urgency + "why urgent" per item | I3, C1 |
| 25–40 s | Ask *"What should I focus on this week?"* | Live answer names his top deadline (name + date) and a matched opportunity, with "why you" and a linked card | G4, N3 |
| 40–58 s | Add skill **Flutter** (one click) | Three ranked surfaces re-order with visible deltas; Flutter appears in the reasons | G5, P1, N1-e3 |
| 58–75 s | Competition card → *Find teammates* | 2 peers with complementary skills + missing skill + reasons | P8, C4 |
| 75–88 s | Register / *Track this*, hard-refresh | Registration is a deadline row with urgency, still present | G3, N1-e1 |
| 88–90 s | Close | Memory hook | M1, I5 |

Fallback: a slow or 429'd call still renders the cached/deterministic answer in the same shape, labelled "offline answer"; the run continues without an apology. Drill before judging (D5).

## Success metrics

| What | Target | Source |
| --- | --- | --- |
| Deployed + usable | Frontend 200; `/health` 200 with `db:true`; fresh profile registers and completes 5/5 steps, 0 manual DB edits | G1, G2 |
| Persistence | 4/4 (refresh, re-login, second browser, API restart) | G3 |
| AI genuinely works | Live turn, ≥2 DB citations, 0 fabrications; live answer ≤10 s in 9/10 rehearsed turns, else labelled fallback | G4, T5, D5 |
| Not hardcoded | P1 + P2 + P3 each change ranking; one ranking module | G5 |
| No secrets / PII | 0 key hits in built assets; synthetic names only | G6 |
| Demo runs twice | Both ≤180 s; script target 150 s | G8, D1 |
| Cold recall | Uninvolved viewer names "one platform" **and** "reacts to the profile" | M1 |
| Seed sufficiency | ≥8 personas, ≥12 skills, ≥2 items that only lead after the scripted edit | P8, D-002 |

## Constraints

- **Timebox:** window anchored at `2026-12-10T20:40:44Z` (`.hackforge/state.json` `startedAt`); submission assumed **T = 2026-12-11T20:40Z** (`ASSUMPTION`; re-measure with `hackforge status`). `ROADMAP.md` is keyed to T−h.
- **Stack (fixed):** React web (Vite) + FastAPI + Neon Postgres + Groq (OpenAI-compatible) + JWT; Vercel (frontend) + Render (API). Groq's free tier needs no card (`RESEARCH.md:61`), key server-side only; Neon/Vercel/Render accounts must exist before S5.
- **Scale:** ≤50 accounts, ≤200 catalogue rows, ≤10 writes/user — exact SQL is enough; one LLM call per turn, ≤20 per demo run (F2).
- **No cron, background jobs or persistent disk.**

## Risks and controls

| Risk | P / Impact | Control | Trigger |
| --- | --- | --- | --- |
| Deterministic app, no live AI (G4) | M / Disqualifying | Grounded endpoint built right after backend core; prove a live call before polish | No live turn by T−8 h → escalate key/quota |
| Re-rank invisible → "hardcoded" (G5) | M / High | Pre-scripted "add Flutter" case; ≥2 seed items that only lead after the edit; test deployed | P1 fails at T−6 h → freeze features, fix ranking only |
| 429 / latency / hallucination | M / High | 1 call/turn, cache, `retry-after`, retrieval-only context, grounded refusal, drilled fallback | Two rehearsed turns >10 s → re-drill fallback |
| Render cold start (~60 s) | H / Medium | Warm `/health` 2 min before judging; "waking up" state; static frontend on Vercel | Blank screen on cold run → add state |
| Five features in ~23 h | H / High | One spine, four capabilities, gates first; team-builder extra conditional at T−6 h | Any gate red at T−8 h → cut |
| Secret / PII leak | L–M / Disqualifying | Server-side key, asset grep for `gsk_`, synthetic personas, Groq not Gemini free tier | Any hit → rotate key |

## Assumptions and handoffs

`ASSUMPTION`: judges weight working MVP and working AI highest; a seeded catalogue satisfies "no hardcoded recommendations". `UNVERIFIED`: official rubric (none supplied), remaining wall-clock time, Groq p50 latency, real campus data availability — none blocks this scope.

- `system-architect`: these capabilities are the contract — one ranking module, urgency on read, one LLM adapter with deterministic fallback, Neon not Render Postgres. `ui-ux-designer`: the 90 s path is the only mandatory flow, max three factors per card, and loading/empty/cold-start/offline states are in scope.
- `qa-engineer`: test C0–C4 and gates G1–G6 verbatim from `ACCEPTANCE.md`. `pitch-agent`: pitch, hook, demo path, metric table; `SUCCESS_METRICS.md:249-257` claims discipline applies to every slide.
