# Success Metrics and Judging Model — Smart Campus Assistant

> Owner: `judge-simulator` · HACKFORGE Task 1.3 · Created: 2026-12-11
> Inputs read: `docs/analysis/problem/PROBLEM_BRIEF.md`, `docs/analysis/research/RESEARCH.md`, `PROJECT_BRIEF.md`, `DECISIONS.md`, `ROADMAP.md`, `ARCHITECTURE.md`, `API_CONTRACTS.md`, `.hackforge/state.json`.
> Output of this file: the scoring rubric, the demo checks that measure it, the pass thresholds, the cut lines, and the evidence table QA fills in.
> `docs/analysis/ideas/IDEAS.md` did **not** exist when this was written (task 2.1 in flight). No idea is scored here; this file defines the yardstick that stage 2 evaluates ideas against.

---

## 0. Rubric status — read this before trusting any weight

| Item | Status | Evidence |
| --- | --- | --- |
| Official judging rubric | **DOES NOT EXIST IN REPO** | `PROBLEM_BRIEF.md:12` (`[FACT]`). Re-checked by grep on 2026-12-11: hits for `rubric`/`judging criteria`/`20%`/`25%` occur only in `PROBLEM_BRIEF.md`, in the milestone note at `PROJECT_STATE.md:41`, and in this file. No organizer-issued rubric document and no published weights exist. |
| Weights used below | **ASSUMPTION** — standard hackathon weighting from the judge-simulator charter | impact 30 / novelty 20 / technical execution 20 / demo quality 20 / feasibility 10 |
| Second weight set in `PROBLEM_BRIEF.md:46-54` | **ASSUMPTION, superseded for scoring but preserved for traceability** | problem relevance 10 / working MVP 25 / AI works 25 / tech execution 15 / UX 10 / originality 10 / deployment 5 |
| Consequence | If the organizer publishes a different rubric, **only the weight values change** — the checks, thresholds and cut lines stay valid | §2 config block is the single source of weights |

**Why two weight sets are not a contradiction.** The brief's set is a *feature checklist* (it counts "working MVP", "AI works" and "deployment" as scored dimensions). This file treats those three as **hard gates** (§3) that veto the submission outright if absent, then scores the surviving product on the five charter dimensions. A gated criterion should not also earn points — otherwise a deployed-but-useless app outranks a working demo with a flaky URL. Both readings are represented; nothing from the brief is dropped.

**Rule applied throughout:** a claim without a probe scores **0** for that check. A capability described in a slide but not reachable with a click does not exist. Scores are evidence, not ambition.

---

## 1. The judge's actual behaviour (what this file optimises for)

A judge at this event sees ~40 demos. For this project they will do five things, in this order. Every metric below exists to survive one of them.

| # | What the judge does | What kills the score |
| --- | --- | --- |
| J1 | Decides in the first 20 seconds whether this is a student product or an architecture diagram | Opening on the stack instead of a person |
| J2 | Asks "is this hardcoded?" and watches whether you flinch | Explaining instead of editing the profile live |
| J3 | Asks "is that just ChatGPT?" | An answer that echoes the prompt or cites nothing from the DB |
| J4 | Refreshes the page or opens a second tab | Anything not in Postgres |
| J5 | Remembers one image and one sentence 10 minutes later | Five equal features and no memorable moment |

**We are optimising for judges, not engineers.** Where the two disagree, this file says which one the check serves.

| Impresses engineers | Impresses judges |
| --- | --- |
| pgvector recall, weighted scoring function, clean layering | A profile edit that visibly re-orders three screens in 20 seconds |
| Test coverage percentage | One screen showing deadline + event + opportunity + teammate together |
| Streaming tokens | A one-line "why you" answer that names the student's own deadline |
| Elegant schema | A hard refresh that keeps the registration |

Engineering depth is a **means** here. It appears in the score only where a judge can see it (§4 C3), and never as a substitute for the demo moment.

---

## 2. Scoring model

```jsonc
// docs/analysis/metrics/weights.json (conceptual — single source of truth)
{
  "rubric_status": "ASSUMPTION",
  "gates_veto": true,
  "criteria": [
    { "id": "C1", "name": "Impact / problem relevance", "weight": 30 },
    { "id": "C2", "name": "Novelty / differentiation", "weight": 20 },
    { "id": "C3", "name": "Technical execution",       "weight": 20 },
    { "id": "C4", "name": "Demo quality",              "weight": 20 },
    { "id": "C5", "name": "Feasibility / ops risk",    "weight": 10 }
  ],
  "scale": { "min": 1, "max": 5, "anchors": "1=absent, 2=claimed only, 3=demoable, 4=demoable+explainable, 5=undeniable+reproducible" }
}
```

**Total score** = `Σ (weight_i × score_i) / 5` → 0–100. Weights sum to 100 (`30+20+20+20+10`). All five scores default to **1**, not 0, so a submission that fails one criterion is not erased by it; only §3 gates can veto.

**Arithmetic check (worked example, re-verify before publishing any score):**

| Criterion | Weight | Score | Contribution |
| --- | --- | --- | --- |
| C1 Impact | 30 | 4 | 24.0 |
| C2 Novelty | 20 | 4 | 16.0 |
| C3 Technical | 20 | 5 | 20.0 |
| C4 Demo | 20 | 3 | 12.0 |
| C5 Feasibility | 10 | 4 | 8.0 |
| **Total** | **100** | — | **80.0 / 100** |

Column check: `30+20+20+20+10 = 100`. Row check: `24+16+20+12+8 = 80`. Any scoring sheet that does not reproduce this arithmetic is wrong.

**Crosswalk to the brief's seven assumed dimensions** (so the team cannot claim a dimension was ignored):

| Brief dimension (assumed weight) | Primary home in this model | Gate? |
| --- | --- | --- |
| Problem relevance (10%) | C1 | — |
| Working MVP, not UI (25%) | C3 T1–T3 + **G1–G3** | partly gated |
| AI genuinely works (25%) | C3 T5 + **G4** | partly gated |
| Technical execution / architecture (15%) | C3 T1–T4, T6 | — |
| UX / design (10%) | C4 D1–D4 + C1 I1 | — |
| Originality / differentiation (10%) | C2 | — |
| Deployment / completeness (5%) | **G1** + C5 F2 | gated |

---

## 3. Hard gates — pass/fail, veto, not weighted

A gate failure means the submission **cannot be presented as complete**, regardless of score. Report it; do not narrate around it. Gates are measured **on the deployed public URL**, not localhost, unless stated.

| ID | Gate | Measurement (exact) | Pass threshold | Cut line / if it fails |
| --- | --- | --- | --- | --- |
| **G1** | Deployed and reachable | `curl -s -o /dev/null -w "%{http_code} %{time_total}" https://<frontend>/` and `https://<api>/health` | Frontend 200, `/health` 200 with `db:true`; both recorded with timestamp | No public URL = no submission. Fallback: record a local demo command and say so on stage (serviceable, but report the miss). |
| **G2** | A real visitor can register and use it | Fresh browser profile → register new email → land on dashboard → perform 1 write (register for an event) | 100% of steps succeed with 0 manual DB edits | If registration is stubbed, the "users can register" requirement is unmet — fix, or demo only the seeded account and mark it partial. |
| **G3** | Data persists in Postgres | 4 checks: hard refresh; logout/login; second browser; API restart (`render restart` or 15 min idle) | 4 / 4 preserve the registered event and profile edit | 3/4 = partial (report); ≤2/4 = "not persistent", the brief's explicit constraint is failed. |
| **G4** | At least one AI feature genuinely works | Live turn on stage with the provider key active; answer must cite ≥2 values that exist in the student's DB rows and contain 0 invented dates/titles | ≥2 grounded citations, 0 fabrications, live call confirmed (latency + provider log or `X-LLM-Mode: live` header) | If only the deterministic path runs, the "one AI feature works" constraint is **unmet**. Degraded is acceptable only if labelled, never claimed as AI. |
| **G5** | Recommendations are not hardcoded | Three probes in §5 (P1 profile edit, P2 DB row edit, P3 fresh user) | 3 / 3 change the ranking; static audit finds one ranking module, no per-user literal lists | 2/3 = at risk, downgrade C2 and C3; ≤1/3 = the brief's hard constraint is violated → **disqualifying**. |
| **G6** | No secrets, no real PII | `grep` built assets for key prefixes (`gsk_`, `AIza`); check `.env` is git-ignored; inspect seed names | 0 key hits in client bundle; 0 real student identities in seeds | A client-side key is disqualifying. Synthetic personas only. |
| **G7** | GitHub repo with in-window commits | Repo URL loads; commit timestamps fall inside the hackathon window | ≥1 commit per builder inside the window; README runs the app | Repo from a previous project = authenticity failure (see research ref [19]). |
| **G8** | 3-minute demo actually runs | Stopwatch, two consecutive full rehearsals | Both runs ≤180 s, video-recorded as backup | Over 180 s = cut scope, do not speed-talk. No backup recording = high-risk, fix before judging. |

**Gate roll-up for reporting:** `PASS` (8/8) · `PASS WITH DISCLOSURE` (7/8, the miss named on stage) · `FAIL` (≤6/8 or any of G4/G5/G6 missing). A `FAIL` roll-up means the team must not describe the app as a working MVP.

---

## 4. Weighted criteria — checks, thresholds, cut lines

Each criterion lists its weight, 1/3/5 anchors, and the checks that produce the score. Thresholds are the **pass** line for a 3; cut lines say what is dropped when a check cannot be met.

### C1 — Impact / problem relevance · weight 30

Judged against: J1 (first 20 seconds) and J5 (what is remembered). This is the heaviest criterion because the field is full of near-identical campus chatbots (research §2: 207 repos) — relevance alone does not win, but irrelevance loses immediately.

| ID | Check | Measurement | Pass threshold | Cut line |
| --- | --- | --- | --- | --- |
| **I1** | The story opens on a student moment, not the stack | Timestamp in the rehearsed script: first user-facing screen before t=20 s; no slide of architecture in the first 60 s | First screen ≤20 s; the judge can restate the problem in one unprompted sentence (recall test §6) | If the script opens on architecture, rewrite it — this is free to fix and costs the most. |
| **I2** | All five MVP surfaces exist and at least four are shown | Click-path inventory: assistant, events+registration, team formation, deadlines, opportunities | 5/5 reachable; ≥4/5 in the demo script; ≥3/5 demonstrated live | A surface broken at T−4 h is **removed from the script and from claims**, never faked. 5 reachable / 3 shown = pass at 3, not 5. |
| **I3** | The "one screen instead of four apps" claim is visible | Count distinct content types on the dashboard in one view: deadline, event, opportunity, team ask | ≥3 of 4 types visible without scrolling or navigation | 2 types = the claim is not demonstrated; cut it from the pitch and score C1 at 2. |
| **I4** | No invented research | Every statistic spoken on stage is tagged to `RESEARCH.md` or dropped | 0 unsourced numbers | Any invented percentage/brand name = fail I4; state the observation instead. |
| **I5** | Pain relief is stated in a user's terms, once | The closing sentence names the user's cost (missed deadline / weeks of asking around), not the feature | 1 sentence, ≤15 words, no jargon | If it describes the stack, rewrite the sentence — never add length. |

**Anchors.** 1 = unclear user, features listed but not connected. 3 = all five surfaces reachable, four in the script, three shown, one-screen delta visible. 5 = 3 passes I1–I5 plus the cold viewer restates problem **and** value unprompted (§6).

**Cut trigger:** if a surface is incomplete at T−4 h, drop it from the script; the impact score stays at 3 by keeping the loop tight, and the deck stops claiming 5 of 5.

---

### C2 — Novelty / differentiation · weight 20

The research is unambiguous: a campus chatbot scores zero on its own (207 repos, top result 6 stars). Differentiation is the **cross-feature loop**, not any one feature — research §6 says the wedge is a single skill-and-deadline graph owned by one student that all five surfaces read from and write to.

| ID | Check | Measurement | Pass threshold | Cut line |
| --- | --- | --- | --- | --- |
| **N1** | Cross-feature loop edges are demonstrated live | Three observable edges: (e1) recommendation → register → item auto-created in deadline manager; (e2) deadline/competition → team ask with missing skills; (e3) profile edit → ≥3 ranked surfaces re-order | ≥2 of 3 edges shown live | 1 edge = a feature bundle, not a platform; cap C2 at 2 and stop using the word "platform". |
| **N2** | The gap statement is evidence-backed or absent | Every competitor claim in the pitch traces to `RESEARCH.md` §1 / refs [1]–[13]; no ranking numbers from unverified sources | 0 unsupported claims; "first / only / no one has" appears 0 times (prohibited — research U7) | If evidence is missing, say "these tools exist separately" without naming numbers. A claim with no source is removed, not softened. |
| **N3** | The assistant is not a plain chatbot | The answer contains at least one structured artifact: a linked deadline card, an action button, or a labelled "why you" block | ≥1 structured element in the answer render | If output is prose only, show the recommendation list beside it and score N3 as 0. |
| **N4** | Differentiation is visible without explanation | A judge who saw no slide can point at the screen and say what is different | Cold-viewer names the loop or the shared profile | If it needs a sentence of explanation, it is not visible; reorder the demo to show the loop earlier. |

**Anchors.** 1 = five disconnected pages, or "ChatGPT for campus". 3 = two loop edges visible, gap statement sourced, one structured answer. 5 = three edges, all claims sourced, cold viewer names the loop unaided.

**Cut trigger:** if a loop edge cannot be completed live at T−6 h, cut the *write* and demo the read path, but **stop calling it a loop** in the pitch. Never script a loop that only works because a row was pre-seeded in the right state — a judge who tries it on a fresh user exposes it (that is probe P3, §5).

---

### C3 — Technical execution · weight 20

Judged against J2 ("hardcoded?") and J3 ("just ChatGPT?"). Only what a judge can *see* counts; the schema is not scored for elegance, only for whether the persistence and ranking claims survive inspection.

| ID | Check | Measurement | Pass threshold | Cut line |
| --- | --- | --- | --- | --- |
| **T1** | JWT auth is real | Register + login on the public URL; call a protected endpoint with and without the token | Register 201, login 200 with token, protected route 401 without token, 200 with | If auth is bypassed for the demo, state that hashing/login exists but the gate is pre-filled; C3 capped at 3. |
| **T2** | Persistence is real (gate G3 instrumented) | The 4 persistence checks in G3, run with timestamps | 4 / 4 | Any failure is reported verbatim in `TEST_REPORT.md`; do not describe it as "eventually consistent". |
| **T3** | Ranking is computed (gate G5 instrumented) | Probes P1/P2/P3 (§5) + static audit: ranking lives in one module, no per-user literal arrays, scores returned by the API | 3 / 3 probes change order; API returns numeric score components for each item | 2/3 = downgrade; ≤1/3 = disqualifying constraint breach. |
| **T4** | Ranking is explainable and reproducible by hand | For the top item of events/opportunities/teams: read the returned score components and recompute the top-1 by hand from the documented weights | Top-1 for ≥2 surfaces recomputes to the same order within ±0.5 point | If the formula is opaque, show the "why you" reason text instead and score T4 as 2. Do not show a black box you cannot defend. |
| **T5** | AI is grounded, and the fallback is honest (gate G4 instrumented) | Live turn citing DB facts; then disable the key (or force 429) and repeat | ≥2 cited DB values, 0 fabrications live; fallback labelled ("offline answer") and the same response shape; fallback drills 1/1 | If grounding cannot be shown, do not claim personalisation — label the answer generic. Never present the fallback as a live model call. |
| **T6** | It fails cleanly | `/health` includes a DB check; error responses use the `{error:{code,message}}` envelope; demo log has no 5xx or unhandled rejection | 1 health check green; 0 5xx during the demo run; 0 raw stack traces in the UI | Any 5xx on stage is reported as observed, not retried until it disappears. |

**Anchors.** 1 = UI over fixtures. 3 = auth + persistence + 3/3 probes + grounded answer. 5 = all of that plus hand-recomputable ranking and a drilled, labelled fallback.

**Cut trigger:** at T−5 h, T4 is the first thing to simplify (keep the reason string, drop the numeric breakdown). T3 and T5 are never cut — they are the two constraints the brief names explicitly.

---

### C4 — Demo quality · weight 20

Judged against J4 and J5. An honest 3-minute demo that runs twice beats an ambitious one that needs a retry.

| ID | Check | Measurement | Pass threshold | Cut line |
| --- | --- | --- | --- | --- |
| **D1** | It fits the time | Stopwatch, two consecutive runs, recorded | 2 runs ≤180 s each; no single pause >5 s | If over, delete content — do not speed-talk. Target script 150 s for headroom. |
| **D2** | No manual data entry on stage | Count of typed inputs during the run, excluding the one planned profile edit | ≤1 typed input total; the planned profile edit is a skill selection, not typing | If registration needs typing a long form, pre-create the account; score D2 as 2. |
| **D3** | Cold start is handled | Idle the API ≥15 min (Render free spins down), then load the app | First response ≤60 s and the UI shows a "waking up" state; no blank/broken screen | If the wake is slow and unlabelled, add the state; if it is not added, pre-warm 2 min before judging and say so. |
| **D4** | The screen is clean under pressure | Browser console + network tab during a full run | 0 console errors, 0 unhandled rejections, 0 `undefined`/`NaN` in UI, 0 red network calls | Any error visible = fail D4 for that run; re-run after fixing, do not narrate over it. |
| **D5** | The fallback drill is rehearsed | Force the LLM failure path and complete the whole run | Run completes end-to-end, 1/1, fallback clearly labelled | If untested, the "AI moment" is a single point of failure; do not go on stage without it. |
| **D6** | Recovery is fast | Wipe/seed the DB from the documented command | Re-seed + green demo path in ≤5 min, idempotent (running twice changes nothing) | If seeding is slow or manual, snapshot the DB before judging instead. |

**Anchors.** 1 = live debugging on stage. 3 = two clean timed runs, one typed input, cold start labelled. 5 = 3 plus a drilled fallback and a one-command reseed.

**Cut trigger:** D2 is negotiable (pre-fill the form). D1, D4, D5 are not. If time is short, cut the *number of features shown*, never the rehearsal count.

---

### C5 — Feasibility / operational risk · weight 10

The cheapest criterion to lose points on and the easiest to protect. Everything here is already answered by the research; this is a compliance check.

| ID | Check | Measurement | Pass threshold | Cut line |
| --- | --- | --- | --- | --- |
| **F1** | Build finishes with rehearsal time left | Timestamp when the demo path first goes green vs. submission deadline | Demo path green with ≥10% of the window remaining (≥1 h of a 10 h remainder), and ≥3 rehearsals completed | If the demo path is not green by 85% of the window, execute the ROADMAP cut order immediately. |
| **F2** | Free tiers do not undermine the demo | Confirm Neon (not Render Postgres, which expires at 30 days — research §4); LLM calls per run ≤20 (Groq free 1,000/day); Vercel project imports from a personal repo (Hobby cannot use a Git-org repo) | 3 / 3 confirmed in writing in `DEPLOYMENT.md` | Render Postgres = the data disappears in week 4; switch to Neon now, it is a connection-string change. |
| **F3** | Secrets stay server-side | Grep the built frontend assets for `gsk_` / `AIza`; confirm `.env` ignored; network tab shows no key in any request | 0 occurrences | Rotate the key if it ever shipped; a leaked key is gate G6. |
| **F4** | The demo does not depend on one unavailable person | Script lists who drives each step; every credential is in the team's shared vault | 0 steps require an absent person or a personal laptop only | Pre-record the backup video — that is the real mitigation, not optimism. |

**Anchors.** 1 = discovered a hosting/DB trap on demo day. 3 = Neon + quota + repo-account confirmed, secrets clean. 5 = all of that plus rehearsals recorded and a reseed verified.

---

## 5. Adversarial probes — the "is it hardcoded?" test and friends

These are the questions the judge will ask (J2/J3) and the *only* acceptable evidence. Each probe has an expected observation, not an expected explanation. Run them on the **deployed** app, before judging, with a fresh browser profile.

| Probe | Steps | Expected observation (pass) | Fail signature | Serves |
| --- | --- | --- | --- | --- |
| **P1 — Profile delta** | As the demo student, add skill "Flutter" (or flip one interest). Reload the events, opportunities, teammate lists. | Top-1 changes on ≥2 of 3 surfaces **OR** a visibly different top-3 order with score deltas; the added skill appears in the "why you" reasons | Lists identical before/after; or a reason that mentions Flutter without a score change (cosmetic churn) | G5, T3, N1-e3 |
| **P2 — Catalogue delta** | Change one seed row in the DB (e.g. an event's required skill from "Design" to "Flutter"), reload. | The ranking changes without any code deploy or restart | The event stays ranked the same → the list is cached or literal | G5, T3 |
| **P3 — Fresh user** | Register a brand-new account with different skills/interests. | Recommendations differ from the demo student's; empty states are honest ("no deadlines yet — add one") | The new user sees identical lists, or the app errors on empty state | G2, G5, T3, D4 |
| **P4 — Ungrounded question** | Ask about something with no DB rows ("What's my grade in Physics?"). | Grounded refusal ("I don't have that record") or a clearly marked generic answer; **no invented number** | A confident fabricated grade/date | G4, T5 |
| **P5 — Prompt echo** | Ask the same question twice, then ask a question requiring a join ("What should I do this week given my Thursday exam and my Flutter gap?"). | Second answer is consistent (or cached, labelled); join answer references both the exam row and the skill gap | The answer just restates the question; or ignores one of the two facts | G4, T5, N3 |
| **P6 — Provider down** | Disable the LLM key (env change) or force a 429, then run the assistant. | Labelled fallback in the same shape; the demo continues; no apology loop | Spinner forever, stack trace, or a fallback silently presented as live AI | T5, D5 |
| **P7 — Second device** | Open the app in another browser/profile, log in as the same user. | The registration and the profile edit are there | "Please register again" or an empty dashboard | G3, T2 |
| **P8 — Teammate logic** | Verify the seeded pool (≥8 synthetic students, ≥12 distinct canonical skills across them), then pick the competition card and click *Find teammates*. | Pool meets the seed threshold; 2–3 peers, each with a skill the current team lacks and a one-line reason; a **non-empty** missing-skills list (or an explicit "team coverage complete" with the filled set named) | Pool smaller than 8 or skill pool too narrow to be non-trivial; teammates who duplicate existing skills with no justification; a missing-skills list that is always empty | C1-I2, C2-N1 |
| **P9 — Urgency math** | Add two deadlines with the same due date but different types (assignment vs application). Reload the deadline manager. | Ordering reflects the documented type weight; the urgency components are visible; the top item matches a hand recomputation | Pure due-date sort pretending to be "prioritisation" | C3-T4, C1-I3 |
| **P10 — Time travel** | Set one deadline to due-tomorrow and one to due-in-10-days (seed or API). | Urgency changes on read with no cron, restart or manual trigger (research §4: no in-process cron on free tiers) | The score only updates after a background job or a manual DB edit | C3-T6, C5-F2 |
| **P11 — Claim audit** | Ask the presenter, for each number on a slide: "where is that from?" | Every number maps to `RESEARCH.md` or is absent | A competitor number or a usage statistic with no source | C2-N2, I4 |
| **P12 — Scope honesty** | Ask: "what did you not build?" | A crisp non-goal list (real-time chat, push notifications, real campus data intake) and why | Overclaiming, or discovering a gap live | C1-I4, C2-N2 |

**Probe ranking for QA effort.** Non-negotiable: P1, P3, P6, P7. High value: P2, P4, P5, P8. Nice to have: P9–P12 (P11 can be done in the pitch rehearsal, not the app).

---

## 6. The judge-memory moment and the recall test

**The moment we are buying:** at ~t=45 s the presenter edits their own profile and **three screens re-order in front of the judge**, then at ~t=85 s the event they registered for is already a deadline after a hard refresh. That is the thing that survives 10 minutes of other demos, because it is a *before/after* the judge watched happen, not a claim.

**Memory hook (one sentence, ≤20 words, no jargon):** *"One screen instead of four apps — and it re-ranks itself when your skills change."*

| Test | Method | Pass threshold | Cut line |
| --- | --- | --- | --- |
| **M1 — Cold recall** | After a full run, ask one person who was not involved: "what does it do, and what was different from other campus apps?" (record their words) | They name (a) one platform replacing scattered tools **and** (b) recommendations reacting to the profile — unprompted, 2/2 | If they recall only "a chatbot", the profile edit is too late or too small; move it before the assistant answer. |
| **M2 — The image** | One screenshot exists that alone implies the loop: a deadline, an event and a team ask on one screen | 1 screenshot usable in a deck with no caption | If no such screen exists at T−3 h, compose it in the UI (dashboard layout), not in a slide. |
| **M3 — One-line repeatability** | The hook survives being repeated to the next judge by the previous one | Sentence reproduced within one paraphrase | If it needs a second sentence, it is not a hook; cut it to one clause. |

---

## 7. Claims discipline — what may and may not be said

The single fastest way to lose credibility with a skeptical judge is an unsourced number. These are pre-decided.

| Forbidden claim | Why | Say this instead |
| --- | --- | --- |
| "No one has built this" / "we're the first" | Research U7: no verifiable winner or exclusivity found | "These five surfaces exist in products that don't talk to each other; a student has to run five of them." |
| Any Unstop scale number ("850M students") | Research U3: internally inconsistent marketing | "Large incumbents cover opportunity supply; they don't see coursework." |
| "Our AI is 90% accurate" | No benchmark exists; inventing one is fabrication | "Grounded on this student's rows: every answer cites records from the database." |
| "Soon 10,000 students" | Retention/adoption cannot be shown in 3 minutes (`PROBLEM_BRIEF.md:56`) | "Next step: pilot with one department's event calendar." |
| Fake user quotes or testimonials | No interviews exist (`PROBLEM_BRIEF.md:40`, absence of evidence) | Describe the pain as a scenario, explicitly framed as a scenario. |
| "Real campus data" if seeded | Seeds are sample content (`RESEARCH.md` §5) | "Sample campus data, clearly labelled; the ranking is computed from it." |
| "Streaming AI" if it is a single completion | Observable and checkable | "One grounded model call per question, capped for the free tier." |

**Usage rule:** if a sentence contains a number, it must be reproducible from the repo or from `RESEARCH.md`. Otherwise the number is deleted, not softened.

---

## 8. Cut lines keyed to remaining time

Remaining wall-clock time is `UNVERIFIED` (`PROBLEM_BRIEF.md:75`; `.hackforge/state.json` last update 2026-12-10T20:48Z). Cut lines are therefore keyed to **hours before submission**, and the first action is always to measure the real remaining time with `hackforge status`.

| When | Trigger observation | Action (in this order) | Metric consequence |
| --- | --- | --- | --- |
| T−8 h and demo path not green | Any of the 5 surfaces missing an end-to-end path | Cut surfaces 5 and 2's non-demo parts; keep assistant + deadline + team ask (the loop), per ROADMAP cut order | C1-I2 → 4/5; still ≥3 live; C1 stays 3 |
| T−6 h and P1 fails | Rankings do not move on profile edit | Freeze the other features; fix the ranking path only — this is gate G5, disqualifying if unfixed | C2/C3 collapse without it; do not demo "personalisation" until it passes |
| T−4 h and P6 fails | No labelled fallback | Ship the deterministic answer path with a visible badge | C4-D5 = 0; still demoable; G4 must be proven live separately |
| T−3 h and D1 fails | Rehearsal > 180 s | Delete the second and third surfaces from the script (keep them in the app) | C1-I2 → 3 shown; D1 recovers |
| T−2 h and G1 fails | Public URL 4xx/5xx | Deploy the current commit, verify `/health`, keep a local recording | G1 fail ⇒ cannot claim deployed; report honestly |
| T−1 h | Anything still red | Freeze features. Record the backup video. Pre-warm the API. Reseed. | No code changes after this point except gate fixes |

**Never cut:** gate checks G1–G6, the demo path, the fallback drill, the backup recording (ROADMAP:36). Cosmetic polish is always cut first.

---

## 9. Evidence table — QA fills this in, not the presenter

Every score must be traceable to a row here. Observed values, verbatim, with timestamps. `/api/health` output pasted, not summarised.

| Metric | Probe / command | Observed (verbatim) | Timestamp (UTC) | Pass? | Owner |
| --- | --- | --- | --- | --- | --- |
| G1 health | `curl -s https://<api>/health` | _pending_ | | | devops-engineer |
| G1 frontend | `curl -s -o /dev/null -w "%{http_code}" https://<frontend>/` | _pending_ | | | devops-engineer |
| G2 register | Browser, fresh profile, register → dashboard | _pending_ | | | qa-engineer |
| G3 persistence | 4 checks (refresh / relogin / 2nd browser / restart) | _pending_ | | | qa-engineer |
| G4 grounded answer | Live assistant turn; count DB citations | _pending_ | | | qa-engineer + ai-ml-engineer |
| G5 P1 profile delta | Add "Flutter"; record top-3 before/after for 3 surfaces | _pending_ | | | qa-engineer |
| G5 P2 catalogue delta | Edit one event's required skill in DB; reload | _pending_ | | | backend-developer |
| G5 P3 fresh user | Register new account with different skills | _pending_ | | | qa-engineer |
| G6 secret scan | `grep -r "gsk_\|AIza" <build-dir>` | _pending_ | | | security-reviewer |
| G8 demo time | Stopwatch, 2 runs | _pending_ | | | product-manager |
| T1 auth | 401 without token, 200 with | _pending_ | | | qa-engineer |
| T4 recompute | Top-1 events/opportunities recomputed by hand | _pending_ | | | judge-simulator |
| C4-D1/D4/D5 | Timed run + console + forced 429 | _pending_ | | | qa-engineer |
| C5-F2/F3 | Neon confirmed; quota count; asset grep | _pending_ | | | devops-engineer |
| M1 cold recall | Uninvolved viewer, verbatim recall | _pending_ | | | product-manager |

**Scoring rule:** a criterion with an empty row scores at most 2 (claimed, not shown). A row marked `fail` forces the cut line for that check; it does not get averaged away.

---

## 10. Handoffs

- **`qa-engineer` (non-negotiable, must be automated or scripted):** G1–G5, T1, T2, T3, T5, D4, D5, and probes P1, P3, P6, P7. These are the checks whose failure is disqualifying or unrecoverable on stage.
- **`product-manager`:** adopt §6's memory hook and §7's claims discipline into `PROJECT_BRIEF.md` "Success metrics" and the pitch; the 3-minute script must fit C4-D1 (target 150 s).
- **`innovation-agent`:** stage-2 ideas are scored against §4's C1–C5 and must declare, per idea, which probes (§5) they cannot pass. An idea whose core value cannot survive P1/P3 is not viable here, regardless of how good it reads.
- **`devops-engineer`:** F2's three confirmations (Neon, quota, personal-repo Vercel import) belong in `DEPLOYMENT.md` with timestamps; G1 evidence goes in the same file.
- **`researcher` (open question):** the only item that would change the weights is the official rubric. If it is found, update §0/§2 and nothing else.

---

## 11. Self-check of this document

| Requirement | Where | Status |
| --- | --- | --- |
| Every criterion has a weight | §2 (30/20/20/20/10 = 100) | ✅ |
| Every criterion has a measurement method | §4 checks I1–I5, N1–N4, T1–T6, D1–D6, F1–F4 | ✅ |
| Every check has a numeric pass threshold | §3 gates, §4 checks, §6 recall | ✅ |
| Every dimension has a cut line | §3 last column, §4 last column, §8 time-keyed table | ✅ |
| Ranking arithmetic verified | §2 worked example, column and row sums | ✅ |
| Judge-memory moment defined and testable | §6 (M1–M3) | ✅ |
| Unsourced claims prohibited with substitutes | §7 | ✅ |
| No fabricated evidence | Every claim traces to `PROBLEM_BRIEF.md`, `RESEARCH.md`, or is marked `ASSUMPTION` | ✅ |
| Rubric explicitly labelled where assumed | §0 | ✅ |

**Known weaknesses of this model, stated up front:** (1) the weights are an assumption and a real rubric could reorder priorities; (2) two gates (G4 AI, G5 no-hardcoding) are the only ones where a single failure makes the brief's stated constraints unmet, which makes them the highest-leverage checks in the file; (3) the recall test (M1) needs one uninvolved human and cannot be run at 3 a.m. with a team of three — if no such person exists, substitute a recorded cold-watch by a team member who did not write the script, and say so; (4) scores from a single run are noisy — D1's two-run rule exists for that reason and should not be relaxed.
