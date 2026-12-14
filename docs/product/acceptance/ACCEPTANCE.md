# Acceptance Criteria — smart-campus-assistant

> Owner: `product-manager` · Task 3.2 · Frozen 2026-12-11 (UTC) · Implements `PROJECT_BRIEF.md` capabilities C0–C4 and `DECISIONS.md` D-002.
> Sources of truth: `PROJECT_BRIEF.md` (scope, non-goals), `ROADMAP.md` (timebox, cut order), `DECISIONS.md` D-002 (selected solution), `SUCCESS_METRICS.md` (gates G1–G8, checks T1–T6/N1/N3/D1–D5, probes P1–P12). If this file conflicts with a plan document, `PROJECT_BRIEF.md` wins on scope and `SUCCESS_METRICS.md` wins on thresholds — report the conflict to the orchestrator instead of resolving it silently.
> `qa-engineer` executes these verbatim. `system-architect` must expose the response fields named in §2.9 so the criteria stay testable.

---

## 0. How to read and run these criteria

1. **Observed, not narrated.** A criterion passes only when the behaviour is observed on the **deployed** URL (Vercel frontend + Render API) with a UTC timestamp and verbatim evidence. A localhost-only pass is recorded as `LOCAL PASS — NOT ACCEPTED`.
2. **One criterion = one observable behaviour.** If a human cannot see it or a script cannot assert it, it does not belong here.
3. **Priority tiers** (these keep the demo and the release separate):
   - **D — demo-critical.** On the 90 s path in `PROJECT_BRIEF.md`. A failure blocks the demo rehearsal (G8/D1).
   - **R — release-critical.** Must pass before judging (gates G1–G6, probes P1–P9, quality checks) but is not scripted on stage. A failure blocks the release or forces the documented cut.
   - **S — stretch/conditional.** Only in scope if the C-slice gate (A+B demo path green by T−6h) is met. Droppable with the claim-rollback in §11.
4. **Release rule:** all **D** and **R** criteria pass → MVP accepted. Any open D/R item → declared in `TEST_REPORT.md` and either fixed or cut per `ROADMAP.md`; it is never averaged away.
5. **Evidence location:** test/probe evidence → `TEST_REPORT.md` (command, output, timestamp). Deployment/security evidence → `DEPLOYMENT_VERIFICATION.md`. The table in §10 is the index; empty rows score as unproven.
6. **Fixtures:** seed-script rows and QA API calls are allowed; manual DB edits are allowed **only for QA probes** (P2, P9, P10), never during a demo run. The demo persona is Aarav (3rd-year CSE) from the seed script.
7. **Contract names are assumptions.** Paths and field names below are the interface the criteria need; the binding API contract is frozen in S4 (`API_CONTRACTS.md`). If S4 renames an endpoint or field, the **test binding** updates — the criterion does not.

### 0.1 Accounts and fixtures used by the criteria

| Fixture | Purpose | Minimum contents |
| --- | --- | --- |
| `aarav` (seeded) | Demo persona | ≥5 deadlines covering all 4 types; profile with ≥4 skills and ≥2 interests; ≥1 prior registration |
| `aarav+flutter` | P1 profile delta | `aarav` after one-click add of skill **Flutter** (no other change) |
| `noor` (seeded, second user) | Cross-user grounding (AC-C3-07) | Disjoint deadlines/opportunities from `aarav` |
| `fresh_qa` (registered in-test, unique email per run) | G2 / P3 empty-state | No rows beyond the auto-created profile |
| `coverall` (seeded) | Team coverage-complete case (AC-C4-06) | Skills covering every skill required by the demo competition |
| Seeded catalogue | Ranking input | ≥12 events+opportunities, ≥8 synthetic peers, ≥12 canonical skills |

### 0.2 Measured budgets (used throughout)

| Budget | Value | Why this number |
| --- | --- | --- |
| Warm API read (`GET` dashboard/ranked list) | p95 ≤ 1 500 ms, max ≤ 3 000 ms | Demo path must feel instant; `ARCHITECTURE.md` target is p95 < 2 s |
| Live assistant turn | ≤ 10 000 ms, 9 of 10 rehearsed turns | Gate G4 / T5 threshold |
| Fallback assistant turn | ≤ 2 000 ms | Fallback must never look like a hang (P6/D5) |
| Demo run | ≤ 180 s, two consecutive runs; script target 150 s | G8 / D1 |
| Reseed | ≤ 5 min, idempotent | D6 |
| Cold start | first response ≤ 60 s with a visible "waking up" state | D3 / Render free tier |

---

## 1. Coverage map — five required features on one spine

| Brief feature | Capability | Demo step (t) | Criteria | Gate/probe |
| --- | --- | --- | --- | --- |
| — (enabling) | **C0** Auth, registration, persistence | 1 (0–10 s) | AC-C0-01–AC-C0-06 | G2, G3, T1 |
| (4) Deadline Manager + one-screen shell | **C1** Command center + cross-type urgency | 2 (10–25 s), 6 (75–88 s) | AC-C1-01–AC-C1-09 | I3, T4, P9, P10 |
| (2) Event Discovery | **C2** Ranked discovery + register | 2 (10–25 s), 4 (40–58 s), 6 (75–88 s) | AC-C2-01, -03, -04, -08 | G5, P1, N1-e1 |
| (5) Opportunity Matching | **C2** Ranked discovery + track | 2 (10–25 s), 4 (40–58 s), 6 (75–88 s) | AC-C2-02, -09 | G5, N1-e1 |
| (1) AI Student Assistant | **C3** Grounded assistant | 4 (25–40 s) | AC-C3-01–AC-C3-09 | G4, N3, P4, P5, P6 |
| (3) Team Formation | **C4** Missing-skill team builder | 5 (58–75 s) | AC-C4-01–AC-C4-06 | P8, N1-e2 |
| Differentiator (conditional) | **S** Opportunity-to-Plan extras | not required | AC-S-01–AC-S-06 | N1-e2, D-002 C-slice |

All five required features are **reachable** in the app (I2); the 90 s path touches all five, with events and opportunities sharing the ranked-surface beats.

---

## 2. Shared definitions — so the Given/When/Then are unambiguous

**2.1 Persistence (G3).** A write is persisted only if all four reads return it: (a) hard refresh, (b) logout/login, (c) second browser profile, (d) API restart or ≥15 min idle. `4/4` is the pass; `3/4` is partial and must be disclosed; `≤2/4` means the brief's persistence constraint is failed.

**2.2 Grounded citation (G4).** A citation is a structured reference `{type, id, name, date}` returned with the answer whose `id`, `name` and `date` match a row that belongs to the authenticated user in Postgres. **0 fabrications** means: every date-like token in the answer text appears in the citations list, and no row name is asserted with a date that the row does not carry. Test method: extract date tokens (`\b\d{4}-\d{2}-\d{2}\b`, `\b\d{1,2}\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b`) from `answer_text`, assert each is a subset of `citations[].date`; read the answer once as a human to confirm names. A generic labelled answer that cites nothing is not a grounding pass.

**2.3 Live vs fallback.** `mode` is `live` only when a provider completion for that turn is confirmed by a server-side log entry or provider request id/timestamp. `mode` is `fallback` when the answer is produced from DB rows without a completion. The label is rendered in the UI as "offline answer" and is never presented as live AI.

**2.4 Ranking score contract (T3/T4, G5).** Every ranked item returns `score` (number) and `components` (≥2 named numbers, e.g. `skill_match`, `interest_match`, `deadline_proximity`) plus `reasons` (1–3 strings naming the profile facts used). List order equals descending `score` for the same query. **Hand-recomputable** means: using only published components and published weights, the top-1 is reproduced within ±0.5 points. "Published" = returned by the API or shown in the UI, not hidden in a doc.

**2.5 Urgency contract (T4, P9, P10).** Each deadline returns `urgency.value`, `components.days_left`, `components.type_weight`, `components.load`, and `computed_at` (server time for that request). Urgency is computed **on read**, with no cron, worker, trigger or cached snapshot older than the request. Properties that must hold: (i) for fixed type and load, smaller `days_left` → strictly larger urgency; (ii) for equal `days_left` and load, order follows the published `type_weight`; (iii) at least two types carry different published weights (so P9 is non-trivial); (iv) if `load` is shown as a factor it must change when the user's open-item count changes, otherwise `load` is removed from the label. The `PROJECT_BRIEF.md` shorthand `days_left × type_weight × load` fixes the factors, not the arithmetic — the ranking spec owns monotonicity and clamping, and these criteria test the properties above.

**2.6 "Why you" / "why urgent".** A visible block of at most three factors naming the profile facts (skill, interest, days left, type) that produced the score. It must name the added skill after a profile edit (P1), not merely restate the item title.

**2.7 Missing skill (P8).** A canonical skill required by the target event/competition that is absent from the union of the user's skills and the recommended teammates' skills. The response carries `missing_skills[]` (canonical names) separate from `covered_skills[]`.

**2.8 Sample content.** Seeded catalogue and personas are labelled "sample content" in the UI (footer or card badge) and in the README. No real student identities, real emails or phone numbers.

**2.9 Interface fields the criteria require (confirm at S4).** Auth `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/me`; dashboard `GET /api/dashboard`; deadlines `GET /api/deadlines`; ranked lists `GET /api/events`, `GET /api/opportunities`; writes `POST /api/events/{id}/register`, `POST /api/opportunities/{id}/track`; assistant `POST /api/assistant/ask` returning `{answer_text, mode, citations[], cards[]}`; teams `GET /api/teams/suggest` with a `target_id` query parameter, returning `{peers[], covered_skills[], missing_skills[], gains{}}`; health `GET /health` returning `{status, db}`. Errors use `{error:{code,message}}`.

---

## 3. C0 — Auth, registration, persistence (enabling; gates G2, G3, T1)

| ID | Pri | Given | When | Then (observable pass) | Evidence · gate |
| --- | --- | --- | --- | --- | --- |
| AC-C0-01 | R | Fresh browser profile, no cookies/storage; email never used before | Register with name, unique email, password; then register for one seeded event | Account is created (201), user lands on an authenticated dashboard within 5 s, `GET /api/me` returns that email, and one event write succeeds — the whole flow needs **0 manual DB edits** | G2; screen recording + network log |
| AC-C0-02 | D | Seeded demo account | Sign in with valid credentials; then attempt a wrong password | Valid: 200 + token, dashboard shows the persona's name and skills. Wrong: 401 with `{error:{code,message}}`, no token stored, no 5xx | Scripted sign-in; G2/T1 |
| AC-C0-03 | R | No token / tampered token / valid token | Call a protected endpoint (`GET /api/me`) three ways | 401, 401, 200 respectively; response bodies use the error envelope; token is sent as a bearer header, never in the URL | T1; curl output verbatim |
| AC-C0-04 | D | `aarav` signed in | Add skill **Flutter** (one click), register for the scripted event, then hard-refresh | Both states survive the refresh; the skill is visible in the profile panel and the registration is visible as a deadline row; 0 console errors | G3(a); demo step 4→6 |
| AC-C0-05 | R | Same session as AC-C0-04 | Complete all four persistence reads: refresh, logout/login, second browser, API restart (or 15 min idle); also clear browser storage | 4/4 preserve the skill and the registration; clearing local/session storage does not remove either (server-side source of truth) | G3/T2; per-check timestamps |
| AC-C0-06 | R | Fresh email already registered; malformed email; 1-character password | Submit each invalid registration | Duplicate → 409; invalid email/short password → 4xx validation error with field detail; 0 × 5xx; no partial account row created | T6; API responses |

---

## 4. C1 — One-screen command center + deadline manager (brief feature 4)

| ID | Pri | Given | When | Then (observable pass) | Evidence · probe |
| --- | --- | --- | --- | --- | --- |
| AC-C1-01 | D | `aarav` signed in at 1280×800 and 1440×900 | Open the dashboard without scrolling | ≥3 of the 4 content types (deadline, event, opportunity, team ask) are visible in one viewport, each labelled with its type; the "sample content" label is visible | I3; two screenshots |
| AC-C1-02 | D | `aarav` has ≥5 deadline rows | Open the deadline list | All four types (assignment, exam, application, registration) are represented; every row shows title, due date, type and a numeric urgency; no row is missing an urgency value | I2/I3; screenshot + API payload |
| AC-C1-03 | D | Any deadline row | Read its urgency and "why urgent" block | `urgency.value` is numeric and rendered; the block names ≤3 factors; 0 `NaN`, `undefined`, or empty reason strings on any row | T4; DOM/API check |
| AC-C1-04 | R | Published weights and components | Recompute the top-1 deadline by hand | Recomputed value equals the returned value within ±0.5; for fixed type/load, halving `days_left` raises urgency; a failed recompute is recorded, not explained away | T4; written calculation in `TEST_REPORT.md` |
| AC-C1-05 | R | Two deadlines with the **same due date**, different types (assignment vs application) | Reload the list | Order matches the published `type_weight`; the two types have different published weights; order is not alphabetical, insertion-order, or pure due-date | P9; before/after payload |
| AC-C1-06 | R | One deadline due tomorrow, one due in 10 days | Read the list, then change just the due date via API/QA DB edit, then read again | The order and urgency values change on the next read with **no restart, no cron, no manual trigger, no background worker running**; `computed_at` is within the request window | P10/C3-T6; two payloads + timestamps |
| AC-C1-07 | R | Rows due today, tomorrow, in 10 days | Open the list | Each row shows a correct relative countdown ("due today", "due in 1 day", "due in 10 days"); 0 rows show a stale value after reload; the UI does not claim a push/email/SMS reminder was sent | C1-I3; screenshots at controlled dates |
| AC-C1-08 | D | `aarav` has not registered for the scripted event | Click **Register** on that event | Within 5 s a new registration deadline row appears in the deadline manager with a source link to the event, a type, and computed urgency; the event card shows a registered state | N1-e1; demo step 6 |
| AC-C1-09 | R | `fresh_qa` account with no deadlines | Open the dashboard | Honest empty state ("no deadlines yet — track an event or add one"), 0 console errors, no `NaN`, other tiles still usable | P3/D4; screenshot |

---

## 5. C2 — Ranked discovery: events (feature 2) + opportunities (feature 5)

| ID | Pri | Given | When | Then (observable pass) | Evidence · probe |
| --- | --- | --- | --- | --- | --- |
| AC-C2-01 | D | `aarav` signed in; ≥6 seeded events | Open the events list | Items are ordered by descending `score`; every card exposes ≥2 numeric `components` and 1–3 `reasons`; top-1 recomputes within ±0.5 using published components/weights | T3/T4; payload + hand calc |
| AC-C2-02 | D | `aarav` signed in; seeded opportunities | Open the opportunities list | All four kinds (internship, competition, scholarship, project) are present; same score/components/reasons contract as AC-C2-01; order is score-descending | T3; screenshot + payload |
| AC-C2-03 | D | Any top-3 card on either list | Read its "why you" block | ≤3 factors, each naming a profile fact (skill/interest/timing); the factor matches the actual profile row; 0 cards in the top 3 have an empty or generic-only reason | N3/G5; screenshot per card |
| AC-C2-04 | D | `aarav` before and after adding **Flutter**; no deploy, no restart | Compare top-3 on the three ranked surfaces (events, opportunities, teammates) with a recorded before/after table | ≥2 of 3 surfaces change: top-1 changes, or top-3 order changes with a visible score delta ≥1.0; **Flutter is named** in ≥1 reason; changes persist after refresh | P1/G5/N1-e3; before/after table |
| AC-C2-05 | R | One catalogue row with a required skill | Change that required skill in the DB (e.g. Design → Flutter), reload, then revert | Ranking changes on the next read without a code deploy or API restart; reverting restores the prior order; proves no stale literal/cached list | P2/G5; two payloads |
| AC-C2-06 | R | A newly registered account with different skills/interests | Open events, opportunities, deadlines | Recommendations differ from `aarav`'s on ≥2 surfaces; empty states are honest; 0 × 5xx; no `aarav` row leaks into the new user's data | P3/G2/G5; screenshots |
| AC-C2-07 | R | Repository at the deployed commit | Static audit of the ranking path | Exactly one module computes ranking and is called by every ranked endpoint; 0 per-user literal item lists (grep for user ids/emails next to hardcoded id arrays); API returns numeric score components | T3/G5; grep output + file path in `TEST_REPORT.md` |
| AC-C2-08 | D | `aarav` signed in, not registered for the scripted event | Click **Register** twice (double click / repeat request) | Exactly 1 registration row and 1 tracked deadline row; the card shows a registered state; a repeat call returns success or a documented 409, never a duplicate row; survives refresh (full 4/4 in AC-C0-05) | G3/N1-e1/F2; DB count + screenshot |
| AC-C2-09 | R | A seeded opportunity | Click **Track this**, then repeat the request | One deadline row is created with a source link to the opportunity; second attempt creates no duplicate; the row appears in C1 with urgency | N1-e1; DB count + payload |
| AC-C2-10 | R | Seed script output | Run the seed audit test | Catalogue ≥12 events+opportunities; ≥8 synthetic personas; ≥12 canonical skills; **≥2 catalogue items rank #1 only after the Flutter edit** (script asserts rank-without > 1 and rank-with = 1); 0 real identities | P8/P1 seed gate; audit script output |

---

## 6. C3 — Grounded AI assistant (brief feature 1; gate G4)

| ID | Pri | Given | When | Then (observable pass) | Evidence · probe |
| --- | --- | --- | --- | --- | --- |
| AC-C3-01 | D | `aarav` signed in with ≥2 relevant rows; provider key active | Ask *"What should I focus on this week?"* | 200 within 10 s; `mode=live` backed by a server log line or provider request id/timestamp; `citations.length ≥2` covering ≥1 deadline (name + exact date) and ≥1 opportunity; every date-like token in `answer_text` exists in `citations[].date` (**0 invented dates/titles**); ≥1 cited id verified in Postgres for this user | G4/T5/N3; transcript + citations + provider log |
| AC-C3-02 | D | Same answer as AC-C3-01 | Inspect the rendered answer | ≥1 structured element: a linked deadline/opportunity card, an action button, or a labelled "why you" block; the linked card opens the referenced row; prose-only output fails | N3; screenshot + click |
| AC-C3-03 | R | No grade/course-record rows exist for `aarav` | Ask *"What's my grade in Physics?"* | Explicit grounded refusal ("I don't have that record") or a clearly marked generic answer; 0 invented numbers/dates; no 5xx; the refusal is not labelled as a personalised answer | P4/T5; transcript |
| AC-C3-04 | D | LLM key disabled or forced 429 via the documented switch | Repeat the AC-C3-01 question and complete the full demo run | Same response schema; visible "offline answer" label; `mode=fallback`; latency ≤2 s; no spinner >10 s; the run continues and no part of the UI calls it live or AI-generated | P6/D5/T5; screenshot + log |
| AC-C3-05 | R | Provider call counter visible in server logs | Ask the identical question twice, then a different question | First turn = 1 provider call; identical repeat = 0 additional calls, response flagged cached; different question = 1 new call; a demo run stays ≤20 calls | P5/F2; log counts |
| AC-C3-06 | R | `aarav` has a Thursday exam row and a named skill gap | Ask *"What should I do this week given my Thursday exam and my Flutter gap?"* twice | Answer cites both the exam row and the skill/opportunity row (2 citation ids); the repeated answer is consistent (same citations, cached or identical); it does not merely restate the question | P5/G4; two transcripts |
| AC-C3-07 | R | `aarav` and `noor` have disjoint rows; both signed in on separate sessions | Ask the same question as each user | Each answer cites only that user's row ids; 0 cross-user citations or names; a shared/leaked row fails the test | G4/G6/T5; two transcripts |
| AC-C3-08 | R | Provider returns timeout/5xx | Trigger the failure and call the assistant | Client receives a usable response (fallback, `mode=fallback`), not a 5xx; if both live and fallback fail, a 503 with `{error:{code,message}}` and the UI offers retry; 0 raw stack traces | T6; API responses |
| AC-C3-09 | R | Ten rehearsed live questions | Time each turn | p90 ≤10 s, 0 turns >15 s; any turn over budget is recorded with the measured value; two consecutive over-budget turns trigger the fallback drill (D5) | G4/T5; timing table |

---

## 7. C4 — Missing-skill team builder (brief feature 3)

| ID | Pri | Given | When | Then (observable pass) | Evidence · probe |
| --- | --- | --- | --- | --- | --- |
| AC-C4-01 | D | `aarav` on the scripted competition card; seeded peer pool | Click **Find teammates** | 2–3 peers returned within 3 s; each peer covers ≥1 skill that the user+selected team does not have; each has a one-line reason naming that skill; no peer is the current user | P8/N1-e2; screenshot + payload |
| AC-C4-02 | D | Same response | Read the gap summary | `missing_skills[]` is non-empty and names ≥1 canonical skill for the demo case; the UI labels the list "Missing" separately from "Team covers", each followed by the actual skill names; an always-empty gap list fails | P8; screenshot |
| AC-C4-03 | R | Peer payload with `gains` | Recompute the top peer by gain (missing skills covered minus redundancy penalty) | Recomputed top-1 matches within ±0.5; peers whose skills are already fully covered are not recommended above gap-fillers; a "similar skills" list fails | T4/P8; calculation |
| AC-C4-04 | R | Seed data | Run the seed audit (AC-C2-10) against personas | ≥8 synthetic personas and ≥12 canonical skills across them; 0 real names/emails/phones; sample-content label present; skill strings normalised (ReactJS/React/react collapse to one canonical value) | P8/G6; audit output |
| AC-C4-05 | R | Two consecutive requests for the same target | Compare responses | Same input → same peers in the same order (deterministic); current user excluded; no duplicate peer; repeated request creates no write | P8/T4; two payloads |
| AC-C4-06 | R | `coverall` account whose skills cover every required skill | Open the same competition and find teammates | `missing_skills[]` is empty and the UI states team coverage is complete, naming the covered set; no invented gap is shown to manufacture a result | P8 honesty check; screenshot |

---

## 8. S — Stretch / conditional slice (D-002 C-slice gate: only if A+B green by T−6h)

These are **not** required for MVP acceptance. They are specified so that if built, they are testable, and so that cutting them has a defined claim rollback (§11). None may break a D/R criterion.

| ID | Pri | Given | When | Then (observable pass) | Claim if cut |
| --- | --- | --- | --- | --- | --- |
| AC-S-01 | S | A tracked opportunity | Open the opportunity after tracking | The plan shows deadline + team ask + next action in one place, each linking to the underlying row; the assistant includes the tracked item in its next answer within one turn | Keep "Track this → deadline" (AC-C2-09); drop "plan loop" wording |
| AC-S-02 | S | `aarav` signed in | Open the dashboard | A "next 3 moves" block lists three ranked actions with source rows; 0 items without a DB source; generated without an extra LLM call per page load | Do not claim proactive briefing |
| AC-S-03 | S | A user with no deadlines | Add a deadline manually (title, type, due date) | Row is created, validated, appears with computed urgency, persists 4/4, and re-ranks the list | Do not claim manual deadline capture |
| AC-S-04 | S | A competition card | Click **Register team interest** | One team-interest row persists across all four persistence reads; repeat click does not duplicate | Do not claim team registration |
| AC-S-05 | S | Seeded catalogue | Filter by type and search by title | Filtering/search does not mutate urgency or scores; 0 results state is honest; clear filter restores full ranked list | Do not claim search/filter |
| AC-S-06 | S | An event whose registration deadline has passed | Attempt to register | 409 with a clear message; no row created; no 5xx | Do not claim deadline enforcement |

---

## 9. Platform, security and demo acceptance (gates)

| ID | Pri | Given | When | Then (observable pass) | Evidence · gate |
| --- | --- | --- | --- | --- | --- |
| AC-G-01 | R | Deployed build | `curl` frontend and `/health` | Frontend 200; `/health` 200 with `db:true`; both recorded with UTC timestamp; a repeat after warm-up is also ≤3 s | G1/F2; `DEPLOYMENT_VERIFICATION.md` |
| AC-G-02 | R | Built frontend assets and live network traffic | Grep the build for `gsk_` and `AIza`; inspect all requests during a full run | 0 key hits in client assets; 0 provider key in any request/response body or URL; key exists only in server env; `.env` is git-ignored | G6/F3; grep output |
| AC-G-03 | R | Seed files and UI | Inspect all seeded identities and labels | 0 real student names, emails or phone numbers; synthetic domains only; "sample content" label visible in the UI and stated in the README | G6; seed audit |
| AC-G-04 | R | A full demo run with devtools open | Run the path end to end | 0 console errors, 0 unhandled rejections, 0 red network calls, 0 `undefined`/`NaN` in rendered text; the forced-failure drill is the only allowed red call and is labelled | D4; console/network capture |
| AC-G-05 | R | API idle ≥15 min | Load the app cold | First response ≤60 s and a visible "waking up" state; no blank or broken screen; if warming manually, the pre-warm step is documented and timestamped | D3; screen recording |
| AC-G-06 | R | Any failing request | Trigger 401/404/409/422, then a provider failure | Every error body matches `{error:{code,message}}`; 0 raw stack traces or SQL in the UI; demo log has 0 unhandled 5xx outside the labelled drill | T6; responses |
| AC-G-07 | R | Documented reseed command | Run it twice, then run the demo path | Second run changes no row counts (idempotent); reseed + green demo path ≤5 min; no manual SQL step | D6; command output |
| AC-G-08 | R | Rehearsal build | Run the full demo twice with a stopwatch | Both runs ≤180 s, no single pause >5 s, ≤1 typed **data-entry** input outside the scripted assistant question and the pre-filled sign-in (the planned skill edit is a click) | G8/D1/D2; timings |
| AC-G-09 | R | Running app | Force each state: loading, empty (fresh user), error (bad id), fallback (key off), cold start | Each state is reachable with a distinct, labelled UI; no state shows a blank screen or a spinner without text | D3/D4/D5; five screenshots |
| AC-G-10 | R | Rehearsed pitch | Apply P11/P12: challenge every spoken number; ask "what did you not build?" | Every number traces to `RESEARCH.md`/repo output or is removed; the non-goal answer is immediate and matches `PROJECT_BRIEF.md`; 0 "first/only" claims | P11/P12/I4/N2; rehearsal notes |
| AC-G-11 | R | Dashboard and forms | Keyboard-only navigation; inspect urgency rendering | Inputs have labels; primary actions are keyboard-focusable in a sensible order; urgency is conveyed by number/text, not colour alone | D4/UX; checklist |
| AC-G-12 | R | Public GitHub repository for this project | Load the repo URL, list commits, follow the README on a clean machine or fresh clone | Repo is public and loads; ≥1 commit per builder with timestamps inside the hackathon window; README documents install/run/seed commands that get the app running within 15 min without undocumented steps | G7; repo URL + commit list + README run log |

---

## 10. Traceability and evidence index

| Metric / probe | Criterion | Evidence owner | Recorded in |
| --- | --- | --- | --- |
| G1 deployed + health | AC-G-01 | devops-engineer | `DEPLOYMENT_VERIFICATION.md` |
| G2 register and use | AC-C0-01, AC-C2-06 | qa-engineer | `TEST_REPORT.md` |
| G3 persistence 4/4 | AC-C0-04, AC-C0-05, AC-C2-08 | qa-engineer | `TEST_REPORT.md` |
| G4 grounded AI | AC-C3-01–AC-C3-04, AC-C3-09 | qa-engineer + ai-ml-engineer | `TEST_REPORT.md` |
| G5 not hardcoded (P1/P2/P3) | AC-C2-04, AC-C2-05, AC-C2-06, AC-C2-07 | qa-engineer + backend-developer | `TEST_REPORT.md` |
| G6 secrets and PII | AC-G-02, AC-G-03, AC-C3-07 | security-reviewer | `DEPLOYMENT_VERIFICATION.md` |
| G8 / D1 demo time | AC-G-08 | product-manager | rehearsal log |
| G7 repo and README | AC-G-12 | orchestrator + devops-engineer | repo URL + commit list |
| T1 auth | AC-C0-02, AC-C0-03 | qa-engineer | `TEST_REPORT.md` |
| T4 explainable ranking | AC-C1-03, AC-C1-04, AC-C2-01, AC-C4-03 | judge-simulator + qa-engineer | `TEST_REPORT.md` |
| T5 AI honesty, T6 clean failure | AC-C3-04, AC-C3-05, AC-C3-08, AC-G-06 | qa-engineer | `TEST_REPORT.md` |
| P4 refusal, P5 join, P6 fallback | AC-C3-03, AC-C3-04, AC-C3-06 | qa-engineer | `TEST_REPORT.md` |
| P7 second device | AC-C0-05, AC-C2-08 | qa-engineer | `TEST_REPORT.md` |
| P8 team logic + seeds | AC-C4-01–AC-C4-06, AC-C2-10 | qa-engineer | `TEST_REPORT.md` |
| P9 cross-type urgency, P10 time travel | AC-C1-05, AC-C1-06 | qa-engineer | `TEST_REPORT.md` |
| P11/P12 claims and scope | AC-G-10 | product-manager | rehearsal notes |
| D3 cold start, D4 console, D5 fallback, D6 reseed | AC-G-04, AC-G-05, AC-G-07, AC-C3-04 | qa-engineer + devops-engineer | `TEST_REPORT.md` |
| M1 cold recall | not a product criterion | product-manager | pitch rehearsal |

---

## 11. Release checklist, cut protocol and claim rollback

**QA acceptance run (deployed only).** For each capability C0–C4, execute the D and R rows and paste the command/probe, observed value and UTC timestamp. Suggested verification set (set `API` and `WEB` from `DEPLOYMENT_VERIFICATION.md`; no literal URLs are stored here):

```bash
curl -s -o /dev/null -w "%{http_code} %{time_total}\n" "$WEB/"
curl -s "$API/health"
curl -s -o /dev/null -w "%{http_code}\n" "$API/api/me"                       # expect 401
curl -s -H "Authorization: Bearer $TOKEN" -o /dev/null -w "%{http_code}\n" "$API/api/me"
grep -r "gsk_\|AIza" dist/ || echo "0 key hits"
```

**Definition of accepted:** every D row passes, every R row passes or has a recorded, orchestrator-approved disclosure in `TEST_REPORT.md`, and no S row is claimed unless its row passes.

**Cut protocol (aligned to `ROADMAP.md`).** When a trigger fires, cut in the published order, and for every cut capability remove the matching claim from the UI, README and pitch the same hour:

| Cut | Criteria that stop being claimed | What must remain |
| --- | --- | --- |
| C extras (T−6h gate) | AC-S-01–AC-S-06 | AC-C0–C4 core; "Track this → deadline" stays as AC-C2-09 |
| Rich team card | AC-C4-01 presentation richness only | 2–3 peers + named `missing_skills[]` (AC-C4-02) |
| Opportunity/event to read-only | AC-C2-08 and AC-C2-09 for the dropped surface | One register/track write still proven |
| Assistant to deterministic only (P6 fail, no key) | AC-C3-01 live claim | Labelled fallback (AC-C3-04); **do not claim AI works** (G4 unmet, disclosed) |
| Surfaces reduced in script | none removed from app | ≥3 types on screen (AC-C1-01) and the profile-edit proof (AC-C2-04) |

**Never cut for acceptance:** AC-C0-05 (persistence), AC-C2-04 (P1), AC-C3-01/04 (G4 honesty and fallback), AC-G-02 (secrets), AC-G-01 (deployment), AC-G-08 (timed rehearsals).

---

## 12. Assumptions and open items

| Item | Status | Owner / resolution |
| --- | --- | --- |
| Endpoint paths and response fields in §2.9 | `ASSUMPTION` | system-architect freezes them in S4 `API_CONTRACTS.md`; criteria bind to behaviour, tests rebind names |
| Urgency arithmetic (`days_left × type_weight × load` shorthand) | `ASSUMPTION` on sign/clamping | ranking spec must publish weights and satisfy AC-C1-04/05/06; PM reviews at S4 |
| `load` factor definition | `UNRESOLVED` | backend-architect: if `load` cannot change observably, remove it from the label (§2.5 item iv) |
| Provider "live" evidence (log line vs `X-LLM-Mode`) | `ASSUMPTION` | ai-ml-engineer chooses at S6; either is acceptable if timestamped and per-turn |
| Forced-failure switch for P6/D5 | required, mechanism open | ai-ml-engineer documents the switch (env flag or admin-only endpoint) before T−6h |
| Exact seed row counts beyond the ≥12/≥8/≥12 floor | `ASSUMPTION` | database-engineer owns the seed list; PM re-checks the ≥2 Flutter-only wins at S4 |
| G7 (repo commits in window) | covered by AC-G-12 | orchestrator + devops-engineer at S10 |

---

## 13. Self-check of this document

| Requirement | Where | Status |
| --- | --- | --- |
| Every MVP capability has Given/When/Then | §3–§7 (C0–C4, 40 criteria) | ✅ |
| All five required brief features covered | §1 mapping, AC-C1/C2/C3/C4 | ✅ |
| Demo-critical separated from stretch | §0 item 3, §8, §11 cut protocol | ✅ |
| Criteria totals are consistent | 40 MVP (C0–C4) + 6 conditional (S) + 12 platform (G) = 58 unique ids | ✅ |
| Every criterion observable by a human or a test | each "Then" names a count, order, value or state | ✅ |
| Thresholds aligned to G1–G8 / T / P checks | §0.2 budgets, §10 traceability | ✅ |
| Performance/security targets measurable | §0.2 (ms/s), AC-G-02 (0 key hits), AC-C3-07 (0 cross-user citations) | ✅ |
| No criterion depends on an absent credential | no push/email/WhatsApp/OAuth/cron criteria; urgency and reminders are on-read | ✅ |
| No placeholder text | all rows filled; `$API`/`$WEB` are runtime variables, not blanks | ✅ |
| Cut protocol removes claims with the feature | §11 table | ✅ |
