# Architecture — Smart Campus Assistant

> Owner: `system-architect` (Task 4.1)  
> Status: **proposed / demo-safe baseline** (frozen for build unless S4 contracts require a named-field update)  
> Date: 2026-12-11 (UTC)  
> Inputs: `PROJECT_BRIEF.md`, `DECISIONS.md` (D-002, accepted), `docs/product/acceptance/ACCEPTANCE.md`, `docs/analysis/research/RESEARCH.md`, `docs/analysis/metrics/SUCCESS_METRICS.md`, `ROADMAP.md`.

## 1. Context

Smart Campus Assistant is a web app that gives a student one authenticated, DB-backed screen for the five required MVP surfaces: deadlines, event discovery, opportunity matching, a grounded AI assistant, and missing-skill team formation. The differentiator is a single deterministic profile-scoring spine: every ranked surface reads the same student profile and catalogue rows from Postgres and returns numeric score components. Editing a skill (e.g. adding "Flutter") visibly re-ranks results after refresh with no deploy (G5/P1).

**Users (demo scale):** 1–5 concurrent demo users/judges; synthetic seeded personas only (no real PII).  
**Outside the boundary:** WhatsApp/email/notice-board ingestion, push/SMS/email delivery, cron workers, real campus SIS/LMS, calendar OAuth, admin console, payments, React Native.  
**Timebox assumption:** 24h hackathon; deployable MVP over architectural breadth (ROADMAP). Remaining wall-clock is `UNVERIFIED` at writing — run `hackforge status`.

### System context

```mermaid
flowchart LR
  U[Student / Judge\nBrowser] -->|HTTPS| FE[Vercel\nReact SPA]
  FE -->|HTTPS JSON /api + Bearer JWT| API[Render\nFastAPI]
  API -->|SQL/TLS| DB[(Neon Postgres\npersistent)]
  API -->|HTTPS OpenAI-compatible\n1 call/turn, server-side key| GROQ[Groq API\nLLM]
  API -.->|fallback: no external call| DET[Deterministic\nrank + summary]
  SEED[Seed script / CI job\none-off] -->|SQL| DB
```

## 2. Quality attributes (targets)

| Attribute | Target | Tradeoff accepted |
| --- | --- | --- |
| Demo reliability | Full 90s path completes with Groq unavailable; cold start visible, not blank | Labelled deterministic fallback is less "magical" than live AI |
| Latency | p95 < 2s for dashboard/ranked reads (warm); assistant live <= 10s (9/10 rehearsed); fallback <= 2s | No embeddings/pgvector; small candidate sets scored in SQL/Python |
| Availability (demo) | Frontend static 99%+ (Vercel); API recoverable by warm-up + health check | Render free sleeps after idle (~60s cold start) |
| Cost | $0 on free tiers (Vercel Hobby, Render free web, Neon free, Groq free) | Cold starts, quotas, no background workers |
| Security | 0 secrets in browser bundle; 0 real PII; auth required for user data | No email verification/password reset in MVP |
| Correctness / "not hardcoded" | One ranking module; scores/sub-scores returned; P1/P2/P3 pass on deployed app | Heuristic weights, not ML; explainable over sophisticated |

**Scale assumption:** <= 50 accounts, <= 200 catalogue rows, <= 10 writes/user, <= 20 LLM calls/demo run. Exact SQL scans are fine.  
**First scaling bottleneck (10x demo load, ~50 concurrent users):** Render free single 512MB instance + cold starts; second bottleneck is synchronous Groq calls occupying request workers. Fix path: paid always-on instance, async job/queue for AI, connection pooling (Neon pooler) — *not built now*.

## 3. Components and responsibilities

| Component | Responsibility | Technology | Owner agent | Parallel? |
| --- | --- | --- | --- | --- |
| Web client | Auth screens, dashboard, profile edit, ranked cards, assistant chat, team builder, registration/track actions; loading/empty/error/offline/cold-start states | React 18 + Vite + TypeScript, React Router, TanStack Query (fetch/cache), small CSS system | frontend-developer / ui-ux | Yes (mock contract) |
| API gateway/app | REST JSON API, JWT auth, validation, error envelope, CORS, request timing/logging | FastAPI (Python 3.11), Pydantic v2, uvicorn | backend-developer | Yes |
| Auth service | Register/login, bcrypt hash, JWT issue/verify, `get_current_user` dependency | python-jose/passlib[bcrypt] (or PyJWT + bcrypt) | backend-developer | Yes (first) |
| Profile/catalogue service | Profile CRUD (skills/interests), catalogue reads, registration/track writes | FastAPI + SQLAlchemy/SQLModel/asyncpg | backend-developer | Yes |
| **Scoring/ranking service (THE spine)** | Single module computes deterministic scores + sub-scores + reasons for events, opportunities, deadlines/urgency, teammate gap coverage; used by every ranked endpoint and assistant context builder | Pure Python module (`app/scoring/`) + SQL reads | backend-developer | After schema |
| Assistant service | Build grounded context from DB rows; call LLM adapter; validate/citation-check response; deterministic fallback; per-turn cache | Python service module | ai-ml-engineer | After core rows |
| LLM adapter | Provider-agnostic `complete(prompt, context) -> {text, mode, request_id}`; timeout/retry/backoff; 429 `retry-after`; never logs secrets | httpx AsyncClient to Groq OpenAI-compatible `/chat/completions` | ai-ml-engineer | After contract |
| Database | Persistent source of truth for users/profiles/skills/catalogue/registrations/deadlines/team asks | Neon Postgres (Postgres 16), SQL migrations | database-engineer | First |
| Seed loader | Deterministic synthetic catalogue/personas; idempotent upsert; includes >=2 "Flutter-only-win" items | Python script (`python -m app.seed`) | database-engineer | With schema |
| Static hosting/CDN | Serve SPA, TLS, SPA rewrites | Vercel Hobby | devops-engineer | Late |
| API hosting | Run container/process, env vars, health checks | Render Web Service (free) | devops-engineer | Late |

**One-spine rule (non-negotiable, D-002/G5):** `app/scoring/` is the only place ranking/urgency math lives. Route handlers call it; they do not sort by ad-hoc SQL `ORDER BY` except by returned score. No per-user literal ID lists.

## 4. Data flow

### 4.1 Read / ranked surfaces (C1, C2)

```mermaid
sequenceDiagram
  autonumber
  participant B as Browser (React)
  participant A as FastAPI
  participant S as Scoring Service
  participant D as Neon Postgres
  B->>A: GET /api/dashboard (Authorization: Bearer JWT)
  A->>A: verify JWT -> user_id
  A->>D: SELECT profile, skills, deadlines, events, opportunities, registrations
  D-->>A: rows
  A->>S: score_items(user_profile, rows, now=utc)
  S-->>A: items[] {score, components, reasons} sorted desc
  A-->>B: 200 {deadlines[], events[], opportunities[], meta:{computed_at}}
  Note over B: Renders urgency + "why you" + "sample content" labels
```

### 4.2 Profile edit -> re-rank proof (G5/P1)

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as FastAPI
  participant D as Neon Postgres
  B->>A: POST /api/me/skills {skill:"Flutter"}
  A->>D: INSERT user_skill (idempotent)
  D-->>A: ok
  A-->>B: 200 profile
  B->>A: GET /api/events (after refresh/refetch)
  A->>D: read profile + catalogue
  A->>A: scoring.score_events(profile, events, now)
  A-->>B: ranked list with Flutter in reasons + score delta
```

### 4.3 Registration / tracking write (G3)

```mermaid
flowchart TD
  C[Click Register/Track] --> P[POST /api/events/:id/register or /api/opportunities/:id/track]
  P --> V{JWT valid?}
  V -- no --> E401[401 error envelope]
  V -- yes --> W[BEGIN tx\ninsert registration if not exists\ninsert deadline row source_type/source_id unique per user]
  W --> D[(Neon Postgres)]
  D --> R[200 {registration, deadline}]
  R --> UI[UI refetches dashboard/deadlines]
```

### 4.4 Grounded assistant (C3, G4)

```mermaid
sequenceDiagram
  autonumber
  participant B as Browser
  participant A as FastAPI
  participant D as Neon Postgres
  participant G as Groq API
  B->>A: POST /api/assistant/ask {question}
  A->>A: auth + rate-limit (in-memory token bucket) + cache key(normalize(question)+user_id)
  A->>D: fetch user's deadlines/events/opportunities/profile (bounded rows)
  D-->>A: context rows
  A->>A: build compact context JSON (ids, names, dates, scores)
  alt cache hit
    A-->>B: 200 {mode:"cached", answer_text, citations[], cards[]}
  else live call
    A->>G: POST /chat/completions (timeout 8s, 1 retry on 5xx/429 after retry-after)
    alt success
      G-->>A: completion
      A->>A: citation/grounding validator (dates/names must map to context rows)
      A-->>B: 200 {mode:"live", answer_text, citations[], cards[]}
    else timeout/429/5xx/key missing
      A->>A: deterministic_fallback(context, question)
      A-->>B: 200 {mode:"fallback", answer_text, citations[], cards[]}
    end
  end
```

## 5. Trust boundaries and security

```mermaid
flowchart LR
  subgraph Untrusted
    BR[Browser / DevTools / attacker]
  end
  subgraph Trusted_boundary_1 [Vercel static origin]
    SPA[React bundle\nno secrets]
  end
  subgraph Trusted_boundary_2 [Render API private runtime]
    API[FastAPI]
    ENV[Env vars / secrets]
  end
  subgraph Trusted_boundary_3 [Managed data]
    DB[(Neon Postgres)]
    GROQ[Groq API]
  end
  BR --> SPA
  SPA -->|JWT bearer, JSON| API
  ENV --> API
  API --> DB
  API --> GROQ
```

**Controls:**
- **Browser is untrusted.** All authorization decisions server-side. Client never receives GROQ_API_KEY, DATABASE_URL, JWT_SECRET.
- **Auth:** JWT HS256 (demo-simple). Passwords hashed with bcrypt (`passlib`). Token expiry 24h (demo) + logout clears client token. Protected routes return 401 `{error:{code:"UNAUTHORIZED",message:...}}`.
- **CORS:** allow only configured frontend origin(s) (`CORS_ORIGINS`), no wildcard with credentials.
- **Input validation:** Pydantic schemas for every request; canonical skill normalization (case/trim/map) before scoring/storage; IDs are UUIDs.
- **Secrets:** Render/Vercel env vars only; `.env` gitignored; `.env.example` committed with placeholders. Built frontend asset grep must show 0 `gsk_`/`AIza`.
- **PII:** synthetic seed data only; sample-content label in UI/README. No real student records sent to Groq (only synthetic/demo rows).
- **LLM safety:** retrieval-only context (no tool execution, no DB writes from model output). Model output is treated as untrusted text; citation validator checks referenced ids/dates against actual context rows before returning.
- **Rate/abuse limits (demo-light):** in-memory per-user limit on `/assistant/ask` (e.g. 10/min, burst 3) to protect Groq 30 RPM / 1000 RPD org limit; global concurrency guard.
- **Logging:** request id, endpoint, latency, mode(live/fallback/cached), provider status; never log Authorization header, passwords, or API keys.

## 6. Scoring and urgency model (deterministic)

**Single module:** `app/scoring/` with pure functions. Inputs are DB rows + profile + `now_utc`. Outputs include numeric components so T4 can be hand-recomputed.

### 6.1 Ranked items (events/opportunities)
Score (0–100, clamped), published components:
- `skill_match` (0-50): matched required skills / required skills * 50 (0 if none required).
- `interest_match` (0-20): overlap with interests/tags.
- `deadline_proximity` (0-20): sooner relevant deadline => higher, monotonic.
- `profile_fit` (0-10): level/type preference / simple bonus.

`score = skill_match + interest_match + deadline_proximity + profile_fit` (weights published in API response `meta.weights`). Reasons are top 1–3 contributing facts (e.g. "Matches Flutter you just added"). Tie-break: higher `skill_match`, then earlier deadline, then id (stable).

### 6.2 Urgency (C1, computed on read, no cron)
Published components: `days_left`, `type_weight`, `load`, `value`, `computed_at`.

```text
days_left = max((due_at_utc - now_utc).total_hours / 24, 0)
base = type_weight / max(days_left, 0.25)         # monotonic: smaller days_left => larger
load = min(open_items_count, 20) * 0.5            # 0.5 points per open item, capped
value = round(base * 10 + load, 2)
```

**Published type weights (must differ, P9):** exam=5, application=4, assignment=3, registration=2.  
**Properties satisfied:** fixed type/load + smaller `days_left` => strictly larger value; equal `days_left` and load => order by `type_weight`; `load` changes when user's open-item count changes (if no open-item count is available, drop `load` from label and set to 0 — per AC 2.5 item iv; S4 confirms).  
`computed_at` is set per request. No stored urgency snapshot.

### 6.3 Team formation (C4)
Greedy coverage over seeded peer personas:
1. Build required skill set for target event/competition.
2. Compute user's covered skills.
3. For each peer: `gain = newly_covered_missing_skills - 0.2*redundant_skills`; exclude current user.
4. Pick top 2–3 by gain (stable tie-break by gain then name/id); return `covered_skills[]`, `missing_skills[]`, per-peer `reason` naming covered missing skill.
5. If no gap remains: `missing_skills=[]` and explicit "coverage complete" message.

## 7. API surface (contract-level, frozen in detail by S4)

| Method | Path | Auth | Purpose | Key response fields |
| --- | --- | --- | --- | --- |
| GET | `/health` | none | Liveness/readiness | `{status:"ok", db:true, version, time}` |
| POST | `/api/auth/register` | none | Create user | `{user, access_token}` |
| POST | `/api/auth/login` | none | Login | `{access_token, token_type}` |
| GET | `/api/me` | bearer | Current user/profile | `{id,name,email,skills[],interests[]}` |
| PUT/POST | `/api/me/skills` | bearer | Add/set skills (P1) | profile |
| GET | `/api/dashboard` | bearer | One-screen aggregate | deadlines/events/opportunities/team_asks + scores |
| GET | `/api/deadlines` | bearer | Deadline manager | `{items:[{..., urgency:{value,components,computed_at}}]}` |
| GET | `/api/events` | bearer | Ranked events | `{items:[{..., score,components,reasons[]}]}` |
| GET | `/api/opportunities` | bearer | Ranked opportunities | same shape |
| POST | `/api/events/{id}/register` | bearer | Register + create deadline row | `{registration, deadline}` (idempotent) |
| POST | `/api/opportunities/{id}/track` | bearer | Track + create deadline row | idempotent |
| POST | `/api/assistant/ask` | bearer | Grounded Q&A | `{answer_text, mode, citations[], cards[]}` |
| GET | `/api/teams/suggest?target_id=` | bearer | Team suggestions | `{peers[], covered_skills[], missing_skills[]}` |

Error envelope (all non-2xx): `{"error":{"code":"STRING","message":"human readable","details":{}}}`.  
Timestamps ISO-8601 UTC. IDs UUIDv4.

## 8. Data model (logical)

```mermaid
erDiagram
  USERS ||--|| PROFILES : has
  USERS ||--o{ USER_SKILLS : has
  USERS ||--o{ REGISTRATIONS : makes
  USERS ||--o{ DEADLINES : owns
  USERS ||--o{ ASSISTANT_CACHE : has
  SKILLS ||--o{ USER_SKILLS : referenced
  EVENTS ||--o{ EVENT_REQUIRED_SKILLS : needs
  OPPORTUNITIES ||--o{ OPP_REQUIRED_SKILLS : needs
  SKILLS ||--o{ EVENT_REQUIRED_SKILLS : referenced
  SKILLS ||--o{ OPP_REQUIRED_SKILLS : referenced
  EVENTS ||--o{ REGISTRATIONS : source
  OPPORTUNITIES ||--o{ REGISTRATIONS : source
  PERSONAS ||--o{ PERSONA_SKILLS : has
  SKILLS ||--o{ PERSONA_SKILLS : referenced

  USERS { uuid id PK
    text email UK
    text password_hash
    text name
    timestamptz created_at }
  PROFILES { uuid user_id PK_FK
    text year
    text department
    jsonb interests }
  SKILLS { uuid id PK
    text canonical_name UK
    text category }
  EVENTS { uuid id PK
    text title
    text type
    timestamptz starts_at
    timestamptz registration_deadline
    text description
    bool is_sample }
  OPPORTUNITIES { uuid id PK
    text title
    text kind
    timestamptz deadline_at
    text description
    bool is_sample }
  DEADLINES { uuid id PK
    uuid user_id FK
    text title
    text type
    timestamptz due_at
    text source_type
    uuid source_id
    text status }
  REGISTRATIONS { uuid id PK
    uuid user_id FK
    text source_type
    uuid source_id
    timestamptz created_at }
  PERSONAS { uuid id PK
    text name
    text summary
    bool is_sample }
```

**Constraints/indexes:** unique `(users.email)`; unique `(user_id, source_type, source_id)` on registrations and deadlines for idempotency (AC-C2-08/09); indexes on `deadlines(user_id, due_at)`, `user_skills(user_id)`, `event_required_skills(event_id)`. Canonical skill table prevents "React"/"ReactJS" drift (AC-C4-04).

## 9. Failure modes and fallbacks

| Failure | Detection | User-visible behaviour | Recovery / control |
| --- | --- | --- | --- |
| Groq timeout / 5xx / 429 / missing key | httpx timeout (8s), HTTP status, `retry-after` header | Same assistant response shape; `mode:"fallback"`; UI label **"offline answer"**; no spinner >10s | 1 retry on transient 5xx/429 respecting `retry-after`; then deterministic DB-summary fallback; cache identical question |
| Groq returns ungrounded/invalid citations | Citation validator (ids/dates not in context) | Return fallback/grounded refusal; never invent dates/titles | Log validation failure; keep response schema stable |
| Neon DB unavailable / slow | SQLAlchemy exception / `/health` db check | `/health` returns 503 `{status:"degraded", db:false}`; UI shows error state + retry; no raw stack trace | Render restart; verify `DATABASE_URL`; seed idempotent (`python -m app.seed`) |
| Render cold start (~60s) | First request latency / health warm-up | Frontend shows "Waking up the server…" state (not blank) | Warm `/health` 2 min before judging; static Vercel frontend loads instantly |
| Invalid/expired JWT | decode/expiry check | 401 error envelope; client routes to login | Re-login; token cleared |
| Duplicate register/track click | unique constraint `(user_id,source_type,source_id)` | Return existing row / 200 idempotent success (or documented 409 handled as success in UI) | DB constraint is source of truth |
| Bad user input | Pydantic validation | 4xx with `{error:{code:"VALIDATION_ERROR",...}}` field detail | No 5xx; no partial writes |
| Groq quota exhaustion (30 RPM/1000 RPD) | 429 + rate limiter | Fallback labelled; demo stays under 20 calls | One LLM call/turn; in-memory cache; per-user limiter; pre-rehearsed script |
| Vercel/Render deploy misconfig | health check / smoke test | `/health` fails or CORS error visible | Env var checklist; rollback to previous deployment |
| Secret leaked in bundle | `grep -r "gsk_\|AIza" dist/` | Build/release blocked | Rotate key, purge history if needed, move key to server env |

**External dependency policy (all):** explicit timeout, bounded retry, safe fallback. Groq: 8s timeout, 1 retry, fallback. Neon: connection timeout 5s, pool pre-ping, fail fast with 503. No other external runtime dependency.

## 10. Auth flow

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant D as DB
  B->>A: POST /api/auth/register {name,email,password}
  A->>A: validate + normalize email + bcrypt hash
  A->>D: INSERT user + empty profile
  D-->>A: user
  A->>A: sign JWT {sub:user_id, exp:+24h}
  A-->>B: 201 {access_token, user}
  B->>A: GET /api/me (Authorization: Bearer <token>)
  A->>A: verify signature+exp -> user_id
  A->>D: select user/profile/skills
  A-->>B: 200 profile
```

Notes: stateless JWT for hackathon simplicity (no session store). Revocation is by expiry/logout-only — acceptable for demo; documented tradeoff. Password reset/email verification out of scope.

## 11. Deployment topology

```mermaid
flowchart TB
  subgraph Internet
    Judge[Judge browser]
  end
  subgraph Vercel [Vercel Hobby - personal repo]
    FE[Static SPA\nbuild: npm run build\noutput: dist/]
  end
  subgraph Render [Render Free Web Service]
    API[FastAPI uvicorn\n0.0.0.0:$PORT]
  end
  subgraph Neon [Neon Free Postgres]
    DB[(Postgres 16\nTLS required)]
  end
  subgraph Groq [Groq Cloud]
    LLM[openai/gpt-oss-20b or 120b\nOpenAI-compatible]
  end
  Judge -->|HTTPS 443| FE
  FE -->|HTTPS 443 /api| API
  API -->|5432+TLS| DB
  API -->|443 HTTPS| LLM
```

| Component | Host | Port / binding | Health check | Notes |
| --- | --- | --- | --- | --- |
| Frontend | Vercel (Hobby, personal GitHub repo — not org, research R8) | HTTPS 443 | `GET /` returns 200 | SPA rewrite to `index.html`; env `VITE_API_BASE_URL` |
| API | Render Web Service (free, Python) | Bind `0.0.0.0:$PORT` (Render injects PORT; local 8000) | `GET /health` => 200 `{"status":"ok","db":true}` | Warm before demo; cold start ~60s |
| Database | Neon Postgres (free, no expiry) | 5432 TLS (`sslmode=require`) | via API `/health` DB ping | Not Render Postgres (30-day expiry, D-002) |
| LLM | Groq API | HTTPS 443 | none (external); app handles failure | key server-side only |

### Environment variables

| Name | Where | Secret | Purpose |
| --- | --- | --- | --- |
| `DATABASE_URL` | Render | yes | Neon Postgres connection string (`sslmode=require`) |
| `JWT_SECRET` | Render | yes | HS256 signing secret (>=32 random bytes) |
| `JWT_ALGORITHM` | Render | no | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Render | no | `1440` (demo) |
| `GROQ_API_KEY` | Render | yes | Groq bearer key; never in frontend |
| `GROQ_BASE_URL` | Render | no | `https://api.groq.com/openai/v1` |
| `GROQ_MODEL` | Render | no | `openai/gpt-oss-20b` (lower latency) or `120b` |
| `GROQ_TIMEOUT_SECONDS` | Render | no | `8` |
| `CORS_ORIGINS` | Render | no | `https://<vercel-app>.vercel.app` |
| `APP_ENV` | Render | no | `production` |
| `SEED_DEMO_PASSWORD` | Render/local (optional) | yes | deterministic demo-user password for seed |
| `VITE_API_BASE_URL` | Vercel | no (public) | `https://<render-api>.onrender.com` |

### Build / run

```powershell
# API (local)
cd apps/api
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:DATABASE_URL="postgresql+psycopg://..."
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Web (local)
cd apps/web
npm ci
npm run dev -- --port 5173

# Seed (idempotent)
cd apps/api; python -m app.seed
```

## 12. Observability / demo evidence

- `/health` includes DB connectivity boolean and UTC time (G1 evidence).
- Structured log fields: `request_id`, `path`, `status`, `latency_ms`, `user_id` (when authed), `llm_mode`, `llm_request_id` (never prompt PII beyond synthetic demo). 
- Assistant responses include `mode` so QA can prove live vs fallback (G4/P6).
- Response header or body field `X-LLM-Mode` / `mode` (S4 picks one; either acceptable per acceptance).

## 13. Delivery plan mapped to architecture

| Work | Depends on | Can parallelize |
| --- | --- | --- |
| Repo skeleton, env, Neon DB, migrations | none | yes |
| Auth + profile endpoints | schema | with frontend shell |
| Seed script (synthetic, >=2 Flutter-only wins) | schema | with auth |
| Scoring module + unit tests (P1/P9/P10 math) | schema/seed shape | with frontend mocked cards |
| Ranked/catalogue endpoints + register/track | scoring + auth | with assistant |
| Assistant endpoint + fallback + cache | ranked rows + scoring | after core rows |
| Frontend dashboard/profile/assistant/team UI | API contract (mock first) | parallel |
| Deploy Vercel+Render+Neon, CORS, health | build green | late |
| P1/P6/G1-G6 verification on deployed URL | deploy | final |

**Critical path (serial):** schema+seed spec -> auth/profile -> scoring module -> catalogue/register writes -> assistant endpoint -> frontend demo flow -> deploy -> P1/G4 verification.

## 14. Risks and architectural controls

| Risk | Impact | Control | Trigger |
| --- | --- | --- | --- |
| G5 fails (ranking looks hardcoded) | Disqualifying | One scoring module; API returns components; seed contains 2 Flutter-only-win items; P1 tested on deployed URL | T-6h: freeze features, fix ranking only |
| G4 fails (no live AI) | Disqualifying if claimed | Groq adapter behind interface; fallback labelled; prove live turn before polish | No live turn by T-8h: escalate key/quota; do not claim AI |
| Render cold start | Bad first impression | `/health` warm-up; frontend "waking up" state; static frontend independent | 2 min before judging |
| Groq free-tier trains on content / quota | Privacy/quota risk | Synthetic data only; one call/turn; cache; 429 backoff | Any real PII -> stop and remove |
| Secret in client bundle | Disqualifying | Server-only key; env vars; build grep | Any `gsk_` hit -> rotate |
| Contract drift across parallel lanes | Integration churn | S4 freezes field names; this doc defines shape; mock payloads | S4 signoff |

## 15. Alternatives considered (summary; D-002 authoritative)

- **Render Postgres instead of Neon:** rejected (expires 30 days; D-002). Neon free is permanent.
- **LLM-generated rankings:** rejected (non-deterministic, unverifiable; G5). LLM only phrases grounded answer.
- **Embeddings/pgvector:** rejected for 200-row demo (complexity, no visible gain). Deterministic score is enough.
- **Cron/push reminders:** rejected (no reliable free scheduler). Urgency computed on read.
- **Microservices/queue:** rejected (3 deployables would break 24h demo). One API service.
- **Node/Express backend:** allowed by brief but FastAPI chosen for Pydantic validation speed, typed contracts, and scoring/seed scripting in Python (team can swap only if S4 owner decides; contracts unchanged).

## 16. Handoff to specialists

- **database-engineer:** implement schema in §8; enforce unique registration/deadline idempotency; seed >=8 personas, >=12 skills, >=2 Flutter-only wins; `is_sample` flags.
- **backend-architect:** freeze §7 endpoints/field names in `API_CONTRACTS.md`; expose `score/components/reasons` and `urgency.components/computed_at`; publish weights.
- **frontend-architect:** one-screen dashboard layout; show urgency + why-you (max 3 factors); profile skill toggle; assistant states (loading/live/fallback/cached); cold-start/waking-up state.
- **ai-ml-engineer:** implement adapter with 8s timeout, 1 retry, 429 retry-after, cache; citation validator; fallback summary from DB rows; no key in client.
- **devops-engineer:** Vercel+Render+Neon topology in §11; env vars; `/health` probe; warm-up instruction; secret grep in CI/manual check.
- **security-engineer:** review CORS, JWT handling, rate limit, log redaction, PII-free seeds before deploy.
- **qa-engineer:** verify G1-G6, P1-P10 against acceptance criteria on deployed URL; confirm `mode` and score components visible.

## 17. Verification checklist (this document)

- [x] Every MVP capability (C0-C4, features 1-5) maps to components and a data flow (§1, §3, §4, §7).
- [x] Every external dependency has timeout, retry and fallback behaviour (§6.4 Groq, §9 table, §10 policy).
- [x] Trust boundaries and secret storage are explicit (§5, §11 env vars).
- [x] Deployment topology names ports, env vars and health checks (§11).
- [x] Design can be built by available specialists within timebox (single API + SPA + managed DB/LLM, §13).
- [x] Consistent with D-002 / PROJECT_BRIEF / ACCEPTANCE (Neon not Render PG, no cron, one ranking module, labelled fallback, synthetic data).

*Note: this task's write scope excludes `DECISIONS.md`; D-002 is already the accepted decision record. If an ADR is needed in the decision log, orchestrator/product-manager should append a reference to `docs/architecture/ADR-001-system-architecture.md`.*
