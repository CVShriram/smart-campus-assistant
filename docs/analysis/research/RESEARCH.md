# Research Dossier — Smart Campus Assistant

> Owner: `researcher` · Task: HACKFORGE 1.2 · Access date for every source: **2026-12-11**
> Inputs: `PROJECT_BRIEF.md`, `PROJECT_STATE.md`, `DECISIONS.md` (all read 2026-12-11).
> Scope note: this file is evidence and options, not the final decision. Idea selection happens in stage 2.

---

## Method and date

- **Date of research:** 2026-12-11. **Search window:** live web, single session.
- **Axes searched:** (a) campus engagement / student-life platforms, (b) early-career opportunity marketplaces, (c) AI calendar & deadline tools, (d) teammate/team-formation tools, (e) "smart campus assistant" prior art on GitHub and in conference papers, (f) free tiers of the exact stack named in the brief (FastAPI/Node, PostgreSQL, LLM API, Vercel, Render).
- **Source preference:** vendor docs, pricing pages, license pages, and official APIs first; third-party comparisons used only when the vendor page was unavailable, and labelled as third-party.
- **Rule applied:** every non-obvious claim carries a numbered source. Anything I could not verify is tagged `UNVERIFIED` and also listed in §7. I did not read any paywalled or blocked page and pretend otherwise.
- **Verification pass:** after drafting, every cited URL was re-checked on 2026-12-11. Every URL in §8 now resolves except the three explicitly flagged as blocked/4xx (TechCal docs 404, two journal PDFs non-fetchable); `unstop.com` and `readyeducation.com/dean` also failed and are therefore **not** cited as sources. Unreachable links that were replaced by working primary sources: `readyeducation.com/dean` → `readyeducation.com/readycampus/dean-conversational-ai-assistant`.

---

## 1. Comparable solutions

| # | Name | What it actually does | Gap that matters for us | Source |
|---|---|---|---|---|
| C1 | **Handshake** | Early-career network: personalised job/internship recommendations, career-shaping events, employer DMs, plus "AI Skills Studio" project courses. Free for students. | Covers *opportunities + career events only*. No coursework, no academic deadlines, no team formation. Value depends on the student's institution being a partner; the money is on the employer side — Handshake's own page shows **Basic free (10 messages/month), Pro $450/month ($4,500/yr), promoted jobs from $34/day**. A third-party review says the student feed now mixes in paid AI-training gigs and cites a Columbia career office criticism of "ill-fitting opportunities" — **third-party claim, not independently verified**. | [1][2][3] |
| C2 | **Ready Education — CampusGroups + "Dean"** | Enterprise student-engagement suite: clubs, events + ticketing, attendance, community feed, co-curricular transcript, SIS/LMS integrations. `Dean` is a conversational AI assistant spanning modules that can *find and register students for events* and answer staff how-to questions; the LLM is hosted by the vendor and "only contains your institution's data". | The closest thing to a direct competitor, and it is **sold to institutions, not students**: requires procurement, no public sign-up, no free tier published. Scope is engagement (clubs/events), not academic deadlines, opportunity matching or teammate matching. In practice a 24h team cannot compete on modules — but *can* compete on being usable today, by a student, without a university contract. | [4][5][6] |
| C3 | **Unstop** (ex‑Dare2Compete) | India-focused platform bundling internships, jobs, hackathons, case competitions, quizzes and hiring challenges; profile + resume; in-app "personalized recommendations" and "real-time alerts" so you "never miss an important deadline"; some challenges lead to interviews/offers. Free for students. | Strong on *opportunity supply*, and it does alert on deadlines — but only on **its own listings**. Nothing about the student's coursework, exams or internal academic calendar, no cross-type urgency, and no teammate matching (team-forming happens off-platform in comments/Discord). Scale claims are marketing: the Play listing says **"Trusted by 850M+ students"** next to **1M+ downloads** — internally inconsistent, see U3. | [7][8][9] |
| C4 | **SkillLinkr** | India student collaboration network: swipe/discover compatible students, AI matching on skills + domain + college + year + goal, team creation, real-time chat, plus hostel-room and academic-section swaps. "Completely free for students." | Nails *teammate discovery* and even has an AI assistant — but its AI is a *platform guide + teammate finder*; it holds no deadlines, no events, no opportunity corpus. Its own social proof is literally "Coming Soon" for students registered / teams created / matches, so there is no public traction evidence. Textbook example of a single-feature slice of our 5-feature MVP. | [10] |
| C5 | **Reclaim.ai (Dropbox)** | AI calendar scheduling: focus time, habits, buffer time, task scheduling, "universal priorities" mapping every event from Critical (P1) to Low (P4), daily digests, AI assistant chat. Free "Lite" plan: free forever, 1 user, 1-week scheduling range, 1 calendar sync, 1 scheduling link. Paid $10–22/seat/mo. | Solves *urgency prioritisation* well and is the best precedent for our priority model — but it is calendar-shaped, not campus-shaped: requires a Google/Outlook calendar connection, has no events/opportunities/clubs corpus, no teammate matching, and its free tier deliberately caps the scheduling horizon at 1 week. | [11] |
| C6 | **Internshala** | Large internship + fresher-job board in India (founded 2010), MoU with AICTE since 2017. | Listing-board model: browse and apply, no personalised AI matching of a *skill graph* to an opportunity, no academic context, no team formation. Only verified through a third-party comparison article — `UNVERIFIED` at vendor-page level. | [9] |
| C7 | **AWS "Smart Campus Assistant" blueprint** | A published reference architecture whose pitch is exactly our problem statement: one AI interface for exam schedules, announcements, events, internships, academic documents, deadlines. Advice given: "start with a small working version… deploy early". | Not a product — an article. Useful as validation that the problem framing is uncontroversial, and as a warning: **the framing alone is not differentiating**, because a hyperscaler already publishes it as a tutorial. | [12] |
| C8 | **Generic AI calendars** (Motion, Trevor AI, Structured, Lifestack) | Task/calendar AI that auto-blocks time; Motion ≈$19/mo with no free tier, Trevor AI has a free tier with Pro ≈$5/mo annual, Structured is visual/manual planning. | Same gap as C5, minus the priority model. Feature comparisons come from a **vendor blog roundup** (Lifestack's own), so treat them as marketing; the Motion/Trevor price points were not checked on their own pricing pages. | [13] |

**Reading of the market:** the five MVP features are each individually solved by a specialist (C1 opportunities, C2 events, C4 teammates, C5 deadlines, C3 supply). Nobody in this set joins them *for a single student account with no institution contract*. That is the only defensible wedge a 24h team can occupy.

### 1b. Team-formation-specific prior art

| Name | What it does | Gap / lesson | Source |
|---|---|---|---|
| **SkillLinkr** | Skill + goal matching, team creation, chat (see C4). | Best productised example; no gap-analysis output ("your team still lacks X"). | [10] |
| **TechCal hackathon team formation** | Skill levels (Beginner→Intermediate→Advanced→Expert) across Frontend/Backend/Mobile/AI-ML/Design; browse registered participants for complementary skills and similar experience; team capacity 3/5; team chat; participation analytics. | Shows the right data model: **skill × level**, not a flat tag list. Caveat: the docs URL returns **404 to a direct fetch** (2026-12-11); content quoted from the search index — `INDIRECT`. | [14] |
| **Fast Surveys (hackathon team formation)** | Pre-event survey; AI analyses responses and reports skill distribution so organisers can see a shortage of designers and connect complementary participants. | Confirms the "identify missing skills" half of our feature is a real organiser pain, not invented. | [15] |
| **ProjectBuddy (IJSRED paper)** | Prototype recommending teammates by *complementary* skills: a Python/TensorFlow student is matched with React/Data-Viz/DevOps, "rather than candidates who also list TensorFlow and thereby duplicate an already-covered competency". | The single most useful design sentence I found: score **coverage of the team's missing skills**, and penalise redundancy. Full PDF not machine-readable — quote is from the search index, treat as indirect. | [16] |
| **Startup Team Connect (IRE Journals)** | Web platform for skill-based student/startup team formation; explicitly says AI recommendation is *future work* and that existing platforms "still have to search manually". | Peer-reviewed confirmation that the gap is real and that most shipped tools stop at profiles + search. | [17] |

---

## 2. Prior art and "hackathon winner" evidence

- **The pattern is extremely well-trodden.** GitHub search for `smart campus assistant ai students` returns **207 repositories** (queried 2026-12-11 via the GitHub REST search API). The top result has 6 stars; most have 0–1. Typical descriptions: AI study assistant + face-recognition attendance + timetable chatbot. Interpretation: a campus chatbot is a *commodity demo*. Judging must therefore hinge on the cross-feature loop (deadline → event → opportunity → teammate) and on real DB-backed personalisation, not on "we built a chatbot".
- Named examples observed: `vaibhav537/ClassifyAI` (6★), `omprakashnahak9/IQ` (AI study assistant + portals), `aish-meh/smart-campus-assistant` ("AI-powered schedule reminders"), `abhayvermacse/smart-campus-assistant` (timetable/notices chatbot, pushed 2026-12-06). [18]
- **Hackathon track reality:** education/campus tracks are common and explicitly reward working software + commits made during the event, e.g. Code4Cause 2025 judges "Authenticity & Commit History — ensure commits and changes are made April 5th and not carried over from a previous project"; an AWS Student Builder Group hackathon lists "Campus & Student Life — tools for study planning, hostel/transport logistics, note summarization, or peer mentorship" as Track 1. [19][20]
- **I did not find a verifiable, named first-place winner for a "smart campus assistant" specifically.** One aggregator claims a 2026 Azure hackathon winner called "UHIRED" (interview practice), but the source is an Instagram aggregation page — `UNVERIFIED`, not usable in a pitch. Do **not** claim "no one has won with this" or "we're the first"; claim what is provable: many small attempts exist, few combine the five surfaces.

---

## 3. Reusable building blocks

### 3.1 LLM inference

| Block | Free-tier limits (verified) | Cost | Auth / notes | Source |
|---|---|---|---|---|
| **Groq API** | `openai/gpt-oss-120b`: **30 RPM, 1,000 RPD, 8K TPM, 200K TPD**. `openai/gpt-oss-20b`: same. `whisper-large-v3`: 20 RPM, 2,000 RPD. Limits are **per organisation**, and you hit whichever ceiling comes first. 429 returns `retry-after`. | Free tier is free; Developer plan raises limits. | `Authorization: Bearer <key>`; OpenAI-compatible base URL, so the same client code works with a different provider later. | [21] |
| **Google Gemini API** | Free tier exists and for Flash-class models input+output are "Free of charge" (`gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3.5-flash-lite`). **`gemini-4-carbon` and `gemini-4-neon` are not available on the free tier.** | Paid Flash-class ≈ $0.30–$1.50 / 1M input tokens, $2.50–$7.50 / 1M output (promo pricing through 2026-12-31, doubling 2027-01-01 for 3.8/3.6 Flash). | API key. Rate limits are **per project**, RPD resets at **midnight Pacific**; docs state "Specified rate limits are not guaranteed". **Free tier: "Content used to improve our products."** — a privacy problem for student PII. | [22][23] |
| **LLM choice risk** | Exact per-model RPM/RPD for the Flash models is **not** published on the docs page I read — it lives behind AI Studio's limits view. `UNVERIFIED` numerically. | — | Mitigation: treat any LLM as optional; have a deterministic non-LLM path (see §5). | [22] |

### 3.2 Data / persistence

| Block | Free-tier limits (verified) | Cost | License / notes | Source |
|---|---|---|---|---|
| **Render Postgres** | **1 GB**, **only one free DB per workspace**, **expires 30 days after creation** (14-day grace, then deleted), no backups, no managed pooling. | Paid plan removes caps. | Managed Postgres. **Disqualifying for a demo that must survive past week 4.** | [24] |
| **Neon (Postgres)** | Free plan is **permanent, no card**: **1 GB storage/project**, **100 CU-hours/project/month**, 5 GB egress/project, 100 projects, autoscaling to 2 CU, **scale-to-zero after 5 min idle** (resumes in "a few hundred milliseconds"), 60k auth MAU, pgvector **included**. | $0; paid from ~$15/mo typical. | Postgres + extensions (pgvector, PostGIS, TimescaleDB). **Best fit for our persistence requirement.** | [25] |
| **pgvector** | v1.0.0, Postgres 15+. HNSW + IVFFlat indexes; `vector` indexable to 2,000 dims (halfvec 4,000, binary 64,000); cosine (`<=>`), L2 (`<->`), inner product (`<#>`). Exact search is the default (perfect recall) — fine at our row counts. | Free (open source). | Needs `CREATE EXTENSION vector`. Available on Neon (see above) and in the official Docker image. | [26] |
| **Render free web service** | **0.1 CPU / 512 MB**, spins down after **15 min** idle, cold start **~1 minute**, **750 instance hours/month**, ephemeral filesystem, no shell, cannot receive private network traffic, no persistent disk. | $0; paid instance removes the above. | **Demo risk #1:** first request after idle takes ~60s. Mitigate with a warm-up ping 2 min before the demo. | [24] |
| **Vercel Hobby** | 100 deployments/day, 100 builds/hour, 45 min build cap, Functions max **300s** duration, 2 GB / 1 vCPU, runtime logs kept **1 hour**, 100 MB CLI source upload, 64 KB total env vars. **Hobby projects cannot be connected to Git repositories owned by a Git organisation.** | $0 | **Demo risk #2:** if the repo lives under a GitHub org, Hobby import fails — use a personal repo or a Vercel team. Frontend host only; do not put the LLM calls in a 300s-capped edge function. | [27] |

### 3.3 Skill-taxonomy datasets (kills "hardcoded skills")

| Dataset | Size / shape | Cost, license, auth | Why it matters | Source |
|---|---|---|---|---|
| **ESCO** (European Commission) | **~3,039 occupations**, **~13,485–14,000 skills/competences**, labels in **28 languages**, linked to ISCO-08; published as Linked Open Data (SKOS/RDF, CSV, ODS). | **Free.** Two APIs: web-service API at `ec.europa.eu/esco/api` and a downloadable Local API. **No API key, no registration** reported by third parties; the EC page documents the APIs and says the API *software* is EUPL 1.2 / Apache-2.0. **Data licence text not verified — see §7.** | Gives canonical skill IDs + an occupation→skill graph, so "complementary skills" and "missing skills" are computed over a real taxonomy instead of a hand-written list. | [28][29][30] |
| **O*NET database (v31.0)** | US occupation database with skills, abilities, knowledge, tools/technology. | **Free**, licensed **CC BY 4.0** — must credit "O*NET 31.0 Database, USDOL/ETA", link the licence, and state modifications. Optional developer registration. | Alternative/additional taxonomy; CC BY 4.0 is unambiguous and safe to embed, unlike ESCO's data terms which I could not confirm. | [31] |

**Boring-but-important reuse:** none of these datasets contains *campus events* or *scholarship deadlines*. There is no free public "campus events API" I could verify. So event/opportunity content must be **seeded from our own DB rows** (which is what the brief demands anyway: "no hardcoded recommendations" ≠ "no seed data"). The recommender must compute scores from DB values at request time — that is the part judges can inspect.

---

## 4. Feasibility checks (what could break the demo)

| Check | Finding | Consequence for the build | Source |
|---|---|---|---|
| **LLM auth** | Groq = bearer token, OpenAI-compatible. Gemini = API key. Both single-header, no OAuth dance. | Integration is a 20-minute job, not a risk. | [21][22] |
| **LLM quota** | Groq free: 1,000 requests/day, 30 RPM. A 3-minute demo plus rehearsal stays far under this. Gemini free: limits per project, not guaranteed. | Cap each user turn to **one** LLM call; cache identical questions; never loop the model per item in a list. | [21][22] |
| **LLM latency** | Groq is optimised for low-latency inference (its own positioning). Exact p50/p95 not published on the pages read — `UNVERIFIED`. | Design the UI with a streaming or "thinking" state; if the first token is slow, the demo feels broken even when it isn't. | [21] |
| **Free-tier privacy** | Gemini free tier states *"Content used to improve our products"*; paid tier states the opposite. | Either use paid/other provider for anything containing student PII, or never send real student records — send only the profile fields needed, and say so on stage. | [23] |
| **Cold start** | Render free spins down after 15 min idle; ~1 min to wake. | Warm the service before judging; keep a `/health` endpoint; frontend should show a "waking up" message instead of a spinner that looks like a crash. | [24] |
| **DB expiry** | Render free Postgres dies at day 30. Neon free does not. | **Use Neon.** A demo that forgets its data overnight fails the brief's "data persists in DB" criterion outright. | [24][25] |
| **Deploy linkage** | Vercel Hobby cannot connect to a Git-org repo. | Create the repo under a personal account, or accept one extra step. Decide before the clock starts. | [27] |
| **Reminders / background jobs** | Render free services have an ephemeral FS and no persistent process guarantee; Vercel Hobby functions cap at 300s and logs vanish after 1 hour. | **Do not architect reminders as an in-process cron.** Compute urgency/next-reminder **on read** (deterministic function of `now` vs `due_at`) and expose `/deadlines/urgency`. If a real push is needed, use an external scheduler hitting an authed endpoint. | [24][27] |
| **Data quality of competitor claims** | Vendor pages state their own strengths; third-party pages restate them. Traction numbers for small products were unavailable or marked "Coming Soon". | Never put a competitor's marketing number on a slide as if it were measured. | [3][10] |
| **Dataset licence** | O*NET = CC BY 4.0, explicit. ESCO API software = EUPL/Apache; ESCO *data* terms not confirmed. | If we embed ESCO rows, add attribution and verify terms; otherwise use O*NET or a small in-house skill list derived at runtime. | [29][31] |

---

## 5. Build vs reuse recommendations

| Capability | Recommendation | Why | Binding constraint |
|---|---|---|---|
| Auth + JWT | **Reuse** standard library patterns (FastAPI security + bcrypt/passlib + JWT libs); build only the `/auth/register`, `/auth/login`, `/me` endpoints. | Zero differentiation in hand-rolling crypto; the brief judges "users can register and use the app". | Do not store plaintext passwords; hash with bcrypt/argon2; keep the JWT secret in env, never in the repo. |
| Persistence | **Reuse Neon Postgres + pgvector**. | Free, permanent, gives us both relational data and embeddings; satisfies "data persists in DB". | 1 GB / 100 CU-hours per month; watch scale-to-zero latency on first query. [25][26] |
| AI assistant (feature 1) | **Wrap** an LLM (Groq first, Gemini second) with **retrieval over our own tables**, and keep a **deterministic no-LLM fallback** that answers from SQL. | "At least one AI feature genuinely works" is satisfied by grounded generation; the fallback guarantees the demo never dies when a quota does. | 1,000 req/day; free-tier data-usage terms; never send more PII than needed. [21][22][23] |
| Event/opportunity recommendation (2, 5) | **Build** the scorer, **reuse** embeddings + pgvector for candidate recall. Hybrid: cosine similarity for recall, then an explicit weighted score (skill overlap, interest match, deadline proximity) for ranking + a human-readable "why". | This is the feature judges will interrogate; a cosine-only ranking cannot explain itself, and an LLM-only ranking is not inspectable. Must be computed from DB rows, never hardcoded. | Explainability and determinism beat sophistication at 24h. |
| Team formation (3) | **Build** a greedy skill-coverage algorithm over DB profiles; **reuse** a taxonomy (O*NET/ESCO) for canonical skill names. | The valuable output is two-part: ranked teammates **and** the residual "skills still missing". A greedy set-cover gives both in a few lines and is trivially demoable. | Correctness is checkable by hand — good, because judges can verify it live. |
| Deadline manager (4) | **Build** urgency as a pure function (`f(days_left, weight, type)`), computed on read; **reuse** the client/browser for notification if needed. | In-process schedulers are the classic 24h failure on free hosting; a pure function cannot fail. | No cron on free tiers; keep reminders derived, not stored state. [24][27] |
| Skill taxonomy | **Reuse** O*NET (CC BY 4.0) or ESCO; do not hand-type 200 skills. | Kills the "hardcoded" criticism at the source and demos well ("these aren't my words, this is a published taxonomy"). | Attribution text + licence link required for O*NET. [31] |
| Campus events/opportunities corpus | **Build** seed data (own DB), because no verified public campus-events API exists. | Judges accept seeded *content* when the *ranking* is computed; they do not accept seeded *answers*. | Label seed data as sample content in the README and UI. |

---

## 6. The gap (one paragraph, falsifiable)

Existing tools each solve one of our five surfaces for one audience: **Handshake and Unstop** own opportunity *supply*; **Ready Education's CampusGroups + Dean** owns *events and an AI concierge*, but only inside a university that has bought it; **Reclaim.ai** owns *deadline prioritisation*, but only if you already live in a Google/Outlook calendar; **SkillLinkr** owns *teammate discovery*, but nothing else, and its public traction is still "Coming Soon". So a student today must run five products that do not know each other, and every one of them fails specifically because it cannot see the student's *other* context — an opportunity recommender cannot weigh a mid-semester exam load, a teammate matcher cannot see that two candidates are already in the same club, a calendar cannot see an event that was never in an `.ics` file. **The wedge is a single skill-and-deadline graph, owned by one student, that all five surfaces read from and write to** — provably not hardcoded because every recommendation is a score computed from DB rows against that student's profile, and provably not a clone because no single incumbent (C1–C5) covers more than two of the five surfaces.

Falsifiable test: if a judge can supply a fresh profile and the recommendations do not change, the claim is false. Build the demo so that changing the profile visibly re-ranks the output.

---

## 7. Evidence gaps / UNVERIFIED claims

| # | Claim | Status | What I actually saw |
|---|---|---|---|
| U1 | Exact Gemini free-tier RPM/RPD per Flash model | **UNVERIFIED** | The rate-limits page describes the *mechanism* (per project, RPD resets midnight Pacific, "not guaranteed") and publishes tables only for newer/other models; it points to AI Studio for the real numbers, which needs login. Do not print a Gemini RPM number on a slide. [22] |
| U2 | ESCO **data** licence terms | **UNVERIFIED** | Verified: ESCO is published as Linked Open Data with a web-service API and local API; the EC page documents EUPL 1.2 / Apache-2.0 for **API software components**. The page I read did not state the licence for the classification content itself. Verify at [28] before embedding ESCO rows. |
| U3 | Unstop feature set and scale | **PARTIAL** | `https://unstop.com/` returned a "Cookies Disabled" error page on 2026-12-11, so the vendor site is **inaccessible to fetch**; features come from the Google Play listing and third-party roundups. Scale is self-contradictory on the vendor's own listing: "850M+ students" alongside "1M+ downloads" — mathematically implausible, so treat **all** Unstop numbers as unverified marketing. Play reviews alleging paid-recruiter scams are **user claims**, not evidence. [7][8] |
| U4 | Handshake's matching being "rule-based, not AI" | **UNVERIFIED (third-party)** | A 2026 employer-oriented comparison asserts it; Handshake's own pages describe "personalized job recs". Marketing vs. mechanics unconfirmed. [1][2][3] |
| U5 | Reclaim "part of Dropbox" | **Labelled as wording, now second-hand too** | The Reclaim pricing page logo reads "Reclaim.ai from Dropbox"; an independent-ish vendor blog (Lifestack) also writes "(now part of Dropbox)". Neither is a corporate registry — fine to say "Reclaim, now under Dropbox" casually, not as verified fact. [11][13] |
| U6 | Academic papers (ProjectBuddy, Startup Team Connect) + TechCal docs | **INDIRECT** | ProjectBuddy and Startup Team Connect PDFs could not be fetched (PDF content type unsupported by the fetch tool). The TechCal docs URL returns **404 to a direct fetch**. All three are quoted from search-engine excerpts of those exact URLs on 2026-12-11. Cite as "reported in", not "verified in". [14][16][17] |
| U7 | A named hackathon **winner** for this exact problem | **NOT FOUND** | Devpost listings confirm the *track* exists (education/campus, authenticity-of-commits rules) but I found no verifiable winning project to cite. Do not claim a precedent. [19][20] |
| U8 | Groq p50 latency | **UNVERIFIED** | Docs describe the rate-limit model and headers, not performance numbers. Measure ourselves before putting a latency claim in the pitch. [21] |

---

## 8. Sources

All URLs opened or queried on **2026-12-11** unless marked inaccessible.

1. Handshake — student site. https://joinhandshake.com/students/ — personalised job recs, career events, AI Skills Studio, "free to get started"; page footer ©2026.
2. Handshake — employer plans and pricing. https://joinhandshake.com/employers/pricing/ — **read directly**: Basic free (post jobs, 10 messages/month, 100 talent matches/job), Pro **$450/month or $4,500/year** (200 messages/month, AI-powered applicant tools, 3 promoted days/month), Enterprise on quote; promoted jobs from $34/day.
3. Hack'celeration — "Handshake Alternatives in 2026". https://hackceleration.com/labs/alternatives/handshake-alternatives — third-party (read 2026-12-11); independently repeats Pro $450/mo and Basic 10 messages/mo, and adds the Columbia College Chicago career-dean criticism ("a very limited product with no options for customization") plus the "abundance of ill-fitting opportunities" quote. Editorial page with affiliate links — treat its judgments as opinions.
4. Ready Education — ReadyCampus / CampusGroups. https://www.readyeducation.com/readycampus — CampusGroups + Data Intelligence + Dean; ©2026.
5. Ready Education — "Dean: Conversational AI Assistant". https://www.readyeducation.com/readycampus/dean-conversational-ai-assistant — natural-language search over events/clubs/resources.
6. Ready Education — launch news for ReadyCampus + Dean. https://www.readyeducation.com/news/ready-education-launches-readycampus-the-only-engagement-platform-higher-education-needs-to-drive-student-success — Dean "works across every module", can register students for events; LLM hosted by vendor containing only institution data.
7. Unstop — Google Play listing. https://play.google.com/store/apps/details?id=com.dare2compete.app — read 2026-12-11; updated 2026-12-08; **1M+ downloads, 26.2K reviews, 4.0★**; describes jobs, internships, hackathons, competitions, hiring challenges, personalized recommendations, real-time deadline alerts; says **"Trusted by 850M+ students"** and "completely free to use". (unstop.com itself **inaccessible**: cookie wall.) Several 2026 user reviews allege fee-charging recruiters and fake listings — **user claims, unverified**, not usable as fact.
8. Top10Space — "Top 10 Hackathon Platforms in India: Complete 2027 List". https://top10space.com/news/top-10-hackathon-platforms-in-india — published **Aug 23, 2026**; third-party; ranks Unstop #1 for hackathons/talent engagement, cites AI for Bharat Hackathon 2026 using Unstop for registration + submission.
9. UpNxtWork — "Internship platforms in India compared: Internshala, Unstop, AICTE and UpNxtWork". https://upnxtwork.in/guides/internship-platforms-india-compared — updated **Oct 30, 2026**; third-party; Internshala founded 2010 with an AICTE MoU in 2017 (renewed 2024); Unstop was Dare2Compete, **renamed 2022**; AICTE portal free for students.
10. SkillLinkr. https://www.skilllinkr.com — team formation, AI matching, smart discover, real-time chat, hostel/section swaps, "completely free for students"; traction counters read "Coming Soon"; ©2026.
11. Reclaim.ai — pricing. https://reclaim.ai/pricing — Lite free forever (1 user, 1-week range, 1 calendar sync, 1 scheduling link, 5 AI agents); Starter $10, Business $15, Enterprise $22 /seat/mo (monthly); "Universal priorities … Critical (P1) to Low (P4)"; logo "Reclaim.ai from Dropbox".
12. AWS Builder Center — "Building an AI-Powered Smart Campus Assistant with AWS", by PATTIPATI VEERA NARAYANA. https://builder.aws.com/content/3Jys2s5otFSIAumSq1n8mBOLExC/building-an-ai-powered-smart-campus-assistant-with-aws — **published 2026-09-29**; one AI interface over exam schedules, announcements, events, internships, deadlines; architecture = S3 documents → Lambda → DynamoDB → Bedrock, retrieve-then-generate; explicitly warns against over-architecting ("Build small. Ship early."). Opinions are the author's, not AWS's.
13. Lifestack — "5 Best AI School Calendar Apps in 2026". https://lifestack.ai/blog/ai-school-calendar — published 2026-07-10; **Lifestack is itself one of the five products**, so the ranking is marketing. Useful only for category context: Motion ~$19/mo no free tier, Trevor AI free/Pro ~$5/mo annual, Reclaim free Lite, Structured manual timeline.
14. TechCal docs — "Hackathon Team Formation". https://sarmadc-tech-cal.mintlify.app/community/hackathons — **direct fetch returns 404** on 2026-12-11; content (skill levels Beginner/Intermediate/Advanced/Expert, complementary-skill browsing, team capacity, team chat) recovered from the search index only. Cite as "reported", not verified.
15. Fast Surveys — "Hackathon Team Formation Surveys". https://fast-surveys.com/use-cases/events-communities/hackathon-team-formation-surveys — published 2026-07-08; read 2026-12-11; argues day-one team formation "favors extroverts", AI summarises project ideas, dashboard shows skill distribution to find "a shortage of designers", free tier "up to 50 responses per survey".
16. IJSRED Vol.9 Iss.3 — "ProjectBuddy" paper (PDF). https://ijsred.com/volume9/issue3/IJSRED-V9I3P15.pdf — **PDF not fetchable**; excerpt via search index: complementary-skill recommendation that avoids duplicating an already-covered competency.
17. IRE Journals — "Startup Team Connect: A Web Platform for Skill-Based Startup and Project Team Formation" (PDF). https://www.irejournals.com/formatedpaper/1724624.pdf — **PDF not fetchable**; excerpt: AI teammate recommendation listed as future work; existing platforms require manual search.
18. GitHub REST search API — `GET /search/repositories?q=smart+campus+assistant+ai+students&sort=stars` — **200 OK**, `total_count: 207`; top repo `vaibhav537/ClassifyAI` 6★; examples `omprakashnahak9/IQ`, `aish-meh/smart-campus-assistant`, `abhayvermacse/smart-campus-assistant`. https://api.github.com/search/repositories
19. Devpost — Code4Cause 2025 (Ohio State, Youth for STEM Equity). https://code4cause-2025.devpost.com — Apr 5 2025, 74 participants, $2,800 prizes; judging criteria include "Problem-Solution Fit", "Technical Implementation", and "**Authenticity & Commit History** — ensure commits and changes are made April 5th and not carried over from a previous project".
20. Devpost — National Hackathon 2026 (AWS SBG COMSATS Sahiwal × ILC × Devsinc). https://aws-sbg-cui-sahiwal-hack-2026.devpost.com — Nov 26 – Dec 2 2026, 200 participants, students only; "**Track 1: Campus & Student Life** — tools for study planning, hostel/transport logistics, note summarization, or peer mentorship".
21. Groq — Rate Limits. https://console.groq.com/docs/rate-limits — Free plan table: `openai/gpt-oss-120b` 30 RPM / 1,000 RPD / 8K TPM / 200K TPD; `whisper-large-v3` 20 RPM / 2,000 RPD; per-organisation limits; 429 includes `retry-after`.
22. Google — Gemini API rate limits. https://ai.google.dev/gemini-api/docs/rate-limits — per-project limits, RPM/TPM/RPD, RPD resets midnight Pacific, spend-based limits N/A on Free, "Specified rate limits are not guaranteed".
23. Google — Gemini Developer API pricing. https://ai.google.dev/gemini-api/docs/pricing — Free tier "Content used to improve our products"; `gemini-3.8-flash` input/output "Free of charge", paid $0.75/$3.75 per 1M through 2026-12-31; `gemini-4-carbon` / `gemini-4-neon` "Not available" on Free.
24. Render — "Deploy for Free". https://render.com/docs/free — spins down after 15 min idle, ~1 min spin-up; 750 free instance hours/mo; 0.1 CPU / 512 MB; ephemeral FS; free Postgres 1 GB, one per workspace, **expires 30 days after creation**, no backups, no managed pooling.
25. Neon — Pricing. https://neon.com/pricing (page last updated 2026-12-08) — Free $0, permanent, no card: 1 GB/project, 100 CU-hours/project, 5 GB egress, 100 projects, scale-to-zero after 5 min, pgvector included, 60k auth MAU.
26. pgvector — README. https://github.com/pgvector/pgvector — v1.0.0, Postgres 15+, HNSW/IVFFlat, `vector` indexable ≤2,000 dims (halfvec 4,000 / bit 64,000), cosine `<=>` / L2 `<->` / inner product `<#>`; exact search by default.
27. Vercel — Limits. https://vercel.com/docs/limits (last updated 2026-09-16) — Hobby: 100 deployments/day, 100 builds/hour, 45 min build, Functions max 300s, 2 GB / 1 vCPU, runtime logs 1 hour, 100 MB CLI upload, 64 KB env vars, **Hobby projects cannot connect to Git-org repos**.
28. European Commission — ESCO "Use ESCO Services (API)". https://esco.ec.europa.eu/en/use-esco/use-esco-services-api — web-service API + Local API; API software under EUPL 1.2 / Apache-2.0; "Current version: ESCO v1.2.1 (last update 10/12/2025)".
29. European Commission — ESCOpedia "ESCO API". https://esco.ec.europa.eu/en/about-esco/escopedia/escopedia/esco-api — `https://ec.europa.eu/esco/api`, example occupation URIs, licensing section (EUPL 1.2, Solr/Fuseki/Tomcat/Spring Apache-2.0).
30. European Commission — "Use ESCO" (Linked Open Data). https://esco.ec.europa.eu/en/use-esco — SKOS-RDF/ODS/CSV downloads + two API types; stable URIs. Pagination/counts (~3,039 occupations, ~13,485–14,000 skills, 28 languages) corroborated by third-party catalogues (opendata.best, Dublin Core MSI) — treat exact counts as approximate.
31. O*NET Resource Center — "O*NET 31.0 Database Content License". https://www.onetcenter.org/license_db.html — **CC BY 4.0**; attribution wording provided; optional developer registration; site updated 2026-10-06.

---

## 9. Handoff notes

- **To `innovation-agent`:** the gap is the *shared graph*, not any single feature (§6). Highest-value unexploited angles: (a) team formation that outputs "skills your team still lacks" as first-class UI, (b) urgency that reasons across *types* (exam vs assignment vs application) rather than a due-date sort, (c) one profile edit visibly re-ranking every surface.
- **To `judge-simulator`:** defensible evidence is §1 (no incumbent covers >2 of 5 surfaces for an individual student), §2 (207 near-identical repos ⇒ chatbot alone scores zero), §6's falsifiable test. **Unusable** in any slide: U1, U3 scale numbers, U4, U7.
- **To `system-architect`:** Neon (not Render Postgres) for persistence; pgvector for recall; recompute urgency on read; no in-process cron; LLM behind one adapter with a deterministic fallback; Vercel Hobby ↔ Git-org repo trap.
- **To `integration-engineer`:** Groq free tier is 1,000 req/day / 30 RPM per organisation — one LLM call per user turn, cache repeats, and handle 429 with `retry-after` instead of retrying blind. Gemini free tier may train on submitted content; do not send real student PII there.
