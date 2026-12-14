# API Contracts — Smart Campus Assistant

> Owner: `backend-architect` (Task 4.4). Status: **FROZEN for build** (contract v1).
> Date: 2026-12-11 (UTC). Consumers: `backend-developer`, `frontend-developer`, `frontend-architect`, `ai-ml-engineer`, `qa-engineer`, `integration-engineer`, `devops-engineer`, `security-engineer`.
> Normative inputs: `ARCHITECTURE.md` §7/§8/§9/§10, `DATABASE_SCHEMA.md`, `docs/product/acceptance/ACCEPTANCE.md` §2.9, `docs/design/UI_UX.md`, `docs/architecture/frontend/FRONTEND_ARCH.md` §11, `DECISIONS.md` D-002.
> Supporting notes: [`docs/api/README.md`](docs/api/README.md) (field map, QA quick-start, integration checklist) and [`docs/api/assistant-context.md`](docs/api/assistant-context.md) (backend ↔ AI module boundary).
>
> **Rule:** this file is the contract. Field names, status codes, error codes and formulas below are normative. Changes are additive only; a breaking change needs `/api/v2` (§11). If code and this document disagree, this document wins until amended by the backend-architect in the same change.

---

## 1. Scope and authority

- Base path for all application endpoints: **`/api`** (implicitly v1).
- Liveness endpoint: **`/health`** (unversioned, outside `/api`, per `ARCHITECTURE.md` §7/§11).
- Every endpoint maps to an MVP capability (C0–C4) or a gate (G1–G6). Nothing else is in scope.
- No endpoint exposes vendor payloads (Groq), SQL, stack traces, secrets, or another user's rows.
- All authenticated data is scoped by the `user_id` in the verified JWT — never by a body/query parameter.

### 1.1 Environment

| Environment | Origin | Notes |
| --- | --- | --- |
| Local | `http://localhost:8000` | `VITE_API_BASE_URL=http://localhost:8000` |
| Demo/production | `https://<render-service>.onrender.com` | Render free; cold start ≤60 s; CORS allow-list only |

Clients call `VITE_API_BASE_URL + path`. No other production origin is allowed (CORS §14.4).

---

## 2. Conventions

| Topic | Normative rule |
| --- | --- |
| Content type | Requests/responses `application/json; charset=utf-8`. `POST`/`PUT`/`PATCH` bodies must be JSON; anything else → `415 UNSUPPORTED_MEDIA_TYPE`. |
| Encoding | UTF-8. Body size limit **64 KB**; larger → `413 PAYLOAD_TOO_LARGE`. |
| IDs | UUID v4 string (`^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$`). Path IDs are validated before lookup. |
| Timestamps | ISO-8601 UTC with `Z` suffix, second precision: `2026-12-11T09:00:00Z`. Never local time, never epoch numbers. |
| Dates in assistant citations | Date-only `YYYY-MM-DD` (UTC) — required by the grounding check (`ACCEPTANCE.md` §2.2). |
| Numbers | JSON numbers, rounded to ≤2 decimals where computed (`score`, `urgency.value`, components). |
| Booleans | JSON `true`/`false`. Query booleans accept `true`/`false` only. |
| Nulls | `null` means absent; clients must tolerate `null` for every optional field. |
| Unknown response fields | Clients **must ignore** unknown fields and unknown enum values (forward compatibility, §11). |
| Unknown request body fields | Rejected with `422 VALIDATION_ERROR` (Pydantic `extra="forbid"`) so typos are loud. |
| Unknown query params | Ignored (documented leniency); only listed params have meaning. |
| Ordering | Ordering is server-authoritative (score/urgency). There is no `sort` parameter. |
| Auth | `Authorization: Bearer <jwt>` on every protected route. Never in URL/query/cookie. |
| Tracing | `X-Request-ID` accepted (8–64 chars `[A-Za-z0-9._-]`) or generated; echoed on every response. |
| Version header | `X-API-Version: 1` on every response (§11). |
| Caching | Authenticated responses: `Cache-Control: no-store`. `GET /api/skills` may use `private, max-age=300`. |
| Charset of display text | Trim leading/trailing whitespace on input; store display text as given after trim. |

### 2.1 Authentication

- JWT **HS256**, signed with `JWT_SECRET` (server env only, ≥32 random bytes), algorithm pinned server-side; `alg:none` rejected.
- Claims: `sub` = user UUID, `iat`, `exp` (`ACCESS_TOKEN_EXPIRE_MINUTES`, default 1440 = 24 h), `typ: "access"`, `iss: "smart-campus-assistant"`.
- Clock skew allowance: 30 s. Expired/invalid/missing token → `401 UNAUTHORIZED` with `WWW-Authenticate: Bearer`.
- No refresh token, no server session, no logout endpoint in v1 (client discards token). This is a documented demo tradeoff (`ARCHITECTURE.md` §10); revocation is by expiry.
- Login failure and unknown email return the same `401 INVALID_CREDENTIALS` (no account oracle).
- Passwords hashed with bcrypt (cost ≥12). Plaintext passwords never logged or echoed.

---

## 3. Error envelope

Every non-2xx response (including `/health` 503) uses this envelope:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please check the highlighted fields.",
    "details": {
      "fields": [
        { "field": "email", "issue": "invalid_format", "message": "Enter a valid email address." }
      ]
    },
    "request_id": "b0b6c1f0c2a34c8e"
  }
}
```

Rules:
- `code` is a **stable machine code** from §3.1. Clients branch on `code`, never on `message`.
- `message` is short, human, actionable, and safe to show. No stack traces, SQL, vendor text, keys, emails, or row contents.
- `details` is always an object (may be `{}`). Validation detail is `details.fields[]` (`field`, `issue`, `message`).
- `request_id` matches the `X-Request-ID` response header and the server log line.

### 3.1 Error code registry (closed set for v1)

| HTTP | `code` | When | `details` | Retryable |
| ---: | --- | --- | --- | --- |
| 400 | `BAD_REQUEST` | Malformed JSON / unparsable body | `{}` | No |
| 401 | `UNAUTHORIZED` | Missing, malformed, expired or invalid bearer token | `{}` | After re-login |
| 401 | `INVALID_CREDENTIALS` | Login email/password mismatch (same for unknown email) | `{}` | No |
| 404 | `NOT_FOUND` | Unknown route | `{}` | No |
| 404 | `EVENT_NOT_FOUND` | `POST /api/events/{id}/register` target missing | `{"event_id":"<uuid>"}` | No |
| 404 | `OPPORTUNITY_NOT_FOUND` | `POST /api/opportunities/{id}/track` target missing | `{"opportunity_id":"<uuid>"}` | No |
| 404 | `DEADLINE_NOT_FOUND` | Deadline missing **or owned by another user** (no existence leak) | `{"deadline_id":"<uuid>"}` | No |
| 404 | `TEAM_TARGET_NOT_FOUND` | `target_id` not in events/opportunities | `{"target_id":"<uuid>"}` | No |
| 405 | `METHOD_NOT_ALLOWED` | Wrong verb on a known path | `{"allowed":["GET"]}` | No |
| 409 | `EMAIL_TAKEN` | Register with an email that already exists (case-insensitive) | `{}` | No (log in) |
| 409 | `REGISTRATION_CLOSED` | Event registration deadline has passed (`S-06` behaviour, enforced in MVP) | `{"registration_deadline":"<ts>"}` | No |
| 409 | `NO_DEADLINE_TO_TRACK` | Opportunity has no `deadline_at`, so no honest deadline row can be created | `{}` | No |
| 413 | `PAYLOAD_TOO_LARGE` | Body > 64 KB | `{"max_bytes":65536}` | No |
| 415 | `UNSUPPORTED_MEDIA_TYPE` | Non-JSON body | `{"expected":"application/json"}` | No |
| 422 | `VALIDATION_ERROR` | Any field/param/path validation failure, including unknown body fields | `{"fields":[...]}` | No |
| 422 | `UNKNOWN_SKILL` | Skill not in the canonical catalogue (after alias resolution) | `{"skills":["Kotlin"],"hint":"Use GET /api/skills"}` | No |
| 429 | `RATE_LIMITED` | Hard abuse cap exceeded (§10) | `{"retry_after_s":42}` + `Retry-After` header | Yes |
| 500 | `INTERNAL_ERROR` | Unhandled server defect | `{}` | Maybe |
| 503 | `SERVICE_UNAVAILABLE` | Dependency unavailable and no safe fallback exists (DB down for reads/writes) | `{}` | Yes |
| 503 | `DB_UNAVAILABLE` | `/health` DB probe failed (health body keeps `status`/`db` fields, §6.1) | `{}` | Yes |

Never add a code without updating this table and notifying frontend/QA (`docs/api/README.md` change log).

---

## 4. Endpoint summary

`Pri` = priority: **D** demo-critical, **R** release-critical, **S** conditional stretch (see `ACCEPTANCE.md` §0.3).

| # | Method | Path | Auth | Pri | Purpose | Success | Error codes |
| ---: | --- | --- | ---: | ---: | --- | --- | --- |
| 1 | GET | `/health` | none | D | Liveness + DB check | 200 | 503 `DB_UNAVAILABLE` |
| 2 | POST | `/api/auth/register` | none | D | Create account (C0) | 201 | 409 `EMAIL_TAKEN`, 422, 429, 503 |
| 3 | POST | `/api/auth/login` | none | D | Sign in (C0) | 200 | 401 `INVALID_CREDENTIALS`, 422, 429, 503 |
| 4 | GET | `/api/me` | bearer | D | Current user + profile | 200 | 401 |
| 5 | PUT | `/api/me/profile` | bearer | R | Set name/year/dept/bio/skills/interests | 200 | 401, 422, 422 `UNKNOWN_SKILL` |
| 6 | POST | `/api/me/skills` | bearer | D | Add one skill (P1 one-click) | 200 | 401, 422, 422 `UNKNOWN_SKILL` |
| 7 | DELETE | `/api/me/skills/{skill}` | bearer | R | Remove one skill | 200 | 401, 422 |
| 8 | GET | `/api/skills` | bearer | R | Canonical skill catalogue (typeahead) | 200 | 401 |
| 9 | GET | `/api/dashboard` | bearer | D | One-screen aggregate (C1–C4) | 200 | 401, 503 |
| 10 | GET | `/api/deadlines` | bearer | D | Deadline list + urgency (C1) | 200 | 401, 422, 503 |
| 11 | PATCH | `/api/deadlines/{id}` | bearer | R | Edit/close own deadline (P10 proof) | 200 | 401, 404 `DEADLINE_NOT_FOUND`, 422 |
| 12 | GET | `/api/events` | bearer | D | Ranked events (C2) | 200 | 401, 422, 503 |
| 13 | POST | `/api/events/{id}/register` | bearer | D | Register + auto deadline (idempotent) | 200 | 401, 404 `EVENT_NOT_FOUND`, 409 `REGISTRATION_CLOSED`, 422, 503 |
| 14 | GET | `/api/opportunities` | bearer | D | Ranked opportunities (C2) | 200 | 401, 422, 503 |
| 15 | POST | `/api/opportunities/{id}/track` | bearer | D | Track + auto deadline (idempotent) | 200 | 401, 404 `OPPORTUNITY_NOT_FOUND`, 409 `NO_DEADLINE_TO_TRACK`, 422, 503 |
| 16 | GET | `/api/teams/suggest` | bearer | D | Missing-skill team suggestions (C4) | 200 | 401, 404 `TEAM_TARGET_NOT_FOUND`, 422, 503 |
| 17 | POST | `/api/assistant/ask` | bearer | D | Grounded answer (C3) | 200 | 401, 422, 429, 503, 500 |

Not in v1 (do not build, do not claim): event/opportunity detail routes (list data + drawer is enough), manual deadline create (`S-03`), delete registration, admin/console, push/email, search/filter beyond §12, refresh tokens, `/api/v2`.

---

## 5. Shared object schemas

All response objects below are normative. `entity` is the only discriminator clients should trust.

### 5.1 `UserProfile`

Returned flat by `GET /api/me` and all profile mutations; nested under `user` in auth/dashboard responses.

| Field | Type | Req | Notes | DB source |
| --- | --- | ---: | --- | --- |
| `id` | uuid | yes | User id | `users.id` |
| `name` | string | yes | Display name, 1–80 chars | `users.name` |
| `email` | string | yes | Lower-cased, trimmed | `users.email` |
| `year` | integer \| null | yes | 1–8 | `profiles.year` |
| `department` | string \| null | yes | ≤40 chars, e.g. `CSE` | `profiles.department` |
| `bio` | string \| null | yes | ≤280 chars (not rendered in MVP) | `profiles.bio` |
| `skills` | string[] | yes | Canonical names, deduped, **alphabetical** | `user_skills` + `skills.canonical_name` |
| `interests` | string[] | yes | Normalized lower-case tokens, deduped, **alphabetical** | `user_interests.interest` |
| `is_demo` | boolean | yes | Seeded account marker | `users.is_demo` |
| `created_at` | timestamp | yes | UTC | `users.created_at` |

```json
{
  "id": "7b1f7d0e-3a52-4f5b-9a10-2f4c1d8e9a01",
  "name": "Aarav Mehta",
  "email": "aarav.demo@campus.example.edu",
  "year": 3,
  "department": "CSE",
  "bio": null,
  "skills": ["Communication", "Data Analysis", "Flutter", "Python", "SQL"],
  "interests": ["ai", "hackathons", "internships"],
  "is_demo": true,
  "created_at": "2026-12-01T08:00:00Z"
}
```

### 5.2 `RankedEvent` (events list / dashboard `events[]`)

| Field | Type | Req | Notes |
| --- | --- | ---: | --- |
| `id` | uuid | yes | `events.id` |
| `entity` | `"event"` | yes | Discriminator |
| `type` | enum | yes | `event_type` value (see §8.1) |
| `event_type` | enum | yes | Same value as `type`; kept for DB alignment |
| `title` | string | yes | ≤200 chars |
| `description` | string \| null | yes | |
| `location` | string \| null | yes | |
| `starts_at` | timestamp | yes | UTC |
| `ends_at` | timestamp \| null | yes | UTC |
| `registration_deadline` | timestamp \| null | yes | Used by proximity + closed check |
| `organizer` | string \| null | yes | |
| `tags` | string[] | yes | Normalized lower-case tokens |
| `required_skills` | string[] | yes | Canonical names, sorted |
| `is_sample` | boolean | yes | Always `true` for seeded rows |
| `score` | number | yes | 0–100, 2 dp (§7.1) |
| `components` | object | yes | `{skill_match, interest_match, deadline_proximity, profile_fit}` numbers |
| `reasons` | string[] | yes | 1–3 strings, each names a profile fact used by a component |
| `is_registered` | boolean | yes | Current user's registration state |
| `registration` | object \| null | yes | `{id, status, created_at}` when registered |

### 5.3 `RankedOpportunity` (opportunities list / dashboard `opportunities[]`)

Same contract as §5.2 with these differences:

| Field | Type | Req | Notes |
| --- | --- | ---: | --- |
| `entity` | `"opportunity"` | yes | Discriminator |
| `kind` | enum | yes | `internship`, `competition`, `scholarship`, `project` |
| `type` | enum | yes | Mirrors `kind` for the shared card component |
| `organization` | string \| null | yes | |
| `deadline_at` | timestamp \| null | yes | Application/registration deadline |
| `url` | string \| null | yes | Synthetic placeholder only; never a real external link |
| `is_tracked` | boolean | yes | Current user's tracking state |
| `tracking` | object \| null | yes | `{id, status, created_at}` when tracked |

No `starts_at`, `ends_at`, `registration_deadline`, `location`, `organizer` on opportunities.

### 5.4 `DeadlineItem` (deadlines list / dashboard `deadlines[]` / register/track `deadline`)

| Field | Type | Req | Notes |
| --- | --- | ---: | --- |
| `id` | uuid | yes | `deadlines.id` |
| `entity` | `"deadline"` | yes | Discriminator |
| `title` | string | yes | Denormalized display title |
| `type` | enum | yes | `assignment`, `exam`, `application`, `registration` |
| `due_at` | timestamp | yes | UTC |
| `status` | enum | yes | `open`, `done`, `cancelled` |
| `course_code` | string \| null | yes | Optional context |
| `notes` | string \| null | yes | Optional |
| `source_type` | enum \| null | yes | `event`, `opportunity`, `manual`, `seed` |
| `source_id` | uuid \| null | yes | Polymorphic source id |
| `source` | object \| null | yes | `{type, id, title}` resolved server-side for the "from: …" link; `title` null when the catalogue row is gone |
| `is_sample` | boolean | yes | |
| `urgency` | `Urgency` | yes | §5.5, computed on read |
| `reasons` | string[] | yes | 1–3 "why urgent" factors, e.g. `"3.19 days left"` |

### 5.5 `Urgency`

| Field | Type | Req | Notes |
| --- | --- | ---: | --- |
| `value` | number | yes | 2 dp, 0–∞ (§7.2) |
| `components.days_left` | number | yes | 2 dp; 0 for overdue |
| `components.type_weight` | number | yes | Published weight |
| `components.load` | number | yes | `0.5 * min(open_items, 20)` |
| `components.open_items` | integer | yes | User's open deadline count at read time |
| `computed_at` | timestamp | yes | Server time for **this** request |

`urgency` is never stored in the DB (`DATABASE_SCHEMA.md` §3.12) and is recomputed on every read.

### 5.6 `TeamSuggestion`

| Field | Type | Req | Notes |
| --- | --- | ---: | --- |
| `target` | object | yes | `{id, entity, title, required_skills[]}` |
| `user.skills` | string[] | yes | Canonical, sorted |
| `team.skills` | string[] | yes | Union of user + selected peers (all skills) |
| `covered_skills` | string[] | yes | Target-required skills covered by user + peers |
| `missing_skills` | string[] | yes | Target-required skills **still** uncovered after peer selection (may be `[]`) |
| `initial_missing_skills` | string[] | yes | Target-required skills the **user alone** lacks (audit/UI honesty) |
| `peers` | `Peer[]` | yes | 0–3; ordered by `gain` desc, then name, then id |
| `gains` | object | yes | `{ "<peer_id>": <number> }` for gap-filler peers only |
| `message` | string | yes | `"Team coverage complete."` or `"<n> skill(s) still missing: …"` |
| `meta` | object | yes | `{computed_at, weights, limit, sample_content}` |

`Peer`: `{id, name, summary|null, year|null, department|null, skills[], covers[], gain, contribution, reason, is_sample}`.
`contribution` is `"gap_filler"` (gain > 0, covers ≥1 still-missing required skill) or `"complementary"` (fills a 2-peer minimum with a non-target skill; `gain: 0`, never listed above gap-fillers).

### 5.7 `AssistantAnswer`

Matches `ai/models.py::AskResult.to_api()` exactly (the AI lane is already implemented against this shape).

| Field | Type | Req | Notes |
| --- | --- | ---: | --- |
| `answer_text` | string | yes | ≤1200 chars; every `YYYY-MM-DD` token must appear in `citations[].date` |
| `mode` | enum | yes | `live` (provider completion this turn), `cached` (reuse, 0 provider calls), `fallback` (no completion) |
| `citations` | `Citation[]` | yes | 0–8; `{type,id,name,date}` with `type ∈ deadline,event,opportunity,profile`; `date` is `YYYY-MM-DD` or null |
| `cards` | `Card[]` | yes | 0–3 linked rows derived server-side from citations; `{type,id,title,subtitle,score,reasons[]}` |
| `why_you` | string[] | yes | 0–3 profile/skill facts; empty for refusals |
| `meta.label` | string | yes | `"live answer"`, `"cached answer"` or `"offline answer"` (UI badge text) |
| `meta.fallback_reason` | string \| null | yes | Machine reason when `mode=fallback` (`no_api_key`, `timeout`, `rate_limited`, `invalid_output`, `forced_fallback`, …) |
| `meta.refusal` | boolean | yes | True for grounded refusals (no invented answer) |
| `meta.cached` | boolean | yes | True when a prior answer was reused |
| `meta.latency_ms` | integer | yes | Server-measured |
| `meta.provider_request_id` | string \| null | yes | Provider id only; never a key |
| `meta.model` / `meta.prompt_version` / `meta.tokens` | any | no | Diagnostics; clients may ignore |

### 5.8 `meta` for ranked/list responses

```json
{
  "computed_at": "2026-12-11T09:00:00Z",
  "total": 6,
  "returned": 6,
  "limit": 20,
  "offset": 0,
  "has_more": false,
  "filters": { "type": null, "include_past": false },
  "weights": {
    "ranked": {
      "skill_match_max": 50,
      "interest_match_max": 20,
      "deadline_proximity_max": 20,
      "profile_fit_max": 10,
      "proximity_horizon_days": 14,
      "interest_overlap_cap": 3
    },
    "urgency": {
      "type_weights": { "exam": 5, "application": 4, "assignment": 3, "registration": 2 },
      "load_per_open_item": 0.5,
      "load_cap": 20,
      "min_days_left": 0.25
    },
    "team": { "gain_formula": "newly_covered - 0.2 * redundant", "default_limit": 3, "max_limit": 3 }
  },
  "sample_content": true
}
```

`weights` is returned by `GET /api/dashboard`, `/api/events`, `/api/opportunities`, `/api/deadlines` and `/api/teams/suggest`, and is **identical** in all of them. It is the published data QA uses to hand-recompute scores (`ACCEPTANCE.md` §2.4/§2.5, T4).

---

## 6. Endpoint details

Each endpoint lists auth, request, success, errors and (for demo-critical routes) a complete example. Examples use seeded synthetic data and a fixed clock (`2026-12-11T09:00:00Z`) so numbers can be checked by hand.

### 6.1 `GET /health`

- **Auth:** none. **Priority:** D (G1, cold-start probe).
- **Purpose:** liveness/readiness; verifies DB connectivity; used by Render health check and the frontend "waking up" banner.
- **Request:** no body, no params. `Cache-Control: no-store`.

**200 — healthy**

```json
{
  "status": "ok",
  "db": true,
  "version": "0.1.0",
  "commit": "abc1234",
  "time": "2026-12-11T09:00:00Z",
  "api_version": "1",
  "llm": { "configured": true, "mode": "auto" }
}
```

**503 — DB unreachable** (keeps the architecture shape and adds the error envelope; `ACCEPTANCE.md` AC-G-06 stays satisfied)

```json
{
  "status": "degraded",
  "db": false,
  "version": "0.1.0",
  "commit": "abc1234",
  "time": "2026-12-11T09:00:00Z",
  "api_version": "1",
  "llm": { "configured": true, "mode": "auto" },
  "error": { "code": "DB_UNAVAILABLE", "message": "Database check failed.", "details": {}, "request_id": "b0b6c1f0c2a34c8e" }
}
```

- `llm.configured` is a boolean only. Never return key prefixes, provider URLs with credentials, or provider error text.
- DB probe timeout 5 s; do not let `/health` hang longer than 6 s.

### 6.2 `POST /api/auth/register`

- **Auth:** none. **Priority:** D (AC-C0-01/06, G2).
- **Effect:** creates `users` + empty `profiles` in one transaction, returns a signed token. No email verification (out of scope).

**Request**

| Field | Type | Req | Rules |
| --- | --- | ---: | --- |
| `name` | string | yes | trimmed, 1–80 chars, no control chars |
| `email` | string | yes | trimmed, lower-cased, ≤254, `^[^@\s]+@[^@\s]+\.[^@\s]+$`; unique across `lower(email)` |
| `password` | string | yes | 8–128 chars, not whitespace-only |

```json
{ "name": "Fresh QA", "email": "fresh.qa+run17@campus.example.edu", "password": "DemoPass!123" }
```

**201 Created**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiI0ZjJh...placeholder.signature",
  "token_type": "bearer",
  "expires_in": 86400,
  "user": {
    "id": "4f2a9c31-6b7d-4e21-8c55-1a2b3c4d5e6f",
    "name": "Fresh QA",
    "email": "fresh.qa+run17@campus.example.edu",
    "year": null,
    "department": null,
    "bio": null,
    "skills": [],
    "interests": [],
    "is_demo": false,
    "created_at": "2026-12-11T09:00:00Z"
  }
}
```

`Set-Cookie` is not used. Token is returned in the body only.

**409 — duplicate email**

```json
{ "error": { "code": "EMAIL_TAKEN", "message": "That email is already registered. Try signing in.", "details": {}, "request_id": "b0b6c1f0c2a34c8e" } }
```

**422 — validation**

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please check the highlighted fields.",
    "details": { "fields": [
      { "field": "password", "issue": "too_short", "message": "Use at least 8 characters." },
      { "field": "email", "issue": "invalid_format", "message": "Enter a valid email address." }
    ] },
    "request_id": "b0b6c1f0c2a34c8e"
  }
}
```

- No partial account row on validation failure; duplicate detection is the DB unique index, not a pre-check race.
- Registration is **not** idempotent: a retry with the same email returns 409 (client should log in instead).

### 6.3 `POST /api/auth/login`

- **Auth:** none. **Priority:** D (AC-C0-02).
- **Request:** `{ "email": string, "password": string }` — same email/password rules, no `name`.

```json
{ "email": "aarav.demo@campus.example.edu", "password": "DemoPass!123" }
```

**200 OK** — same envelope as register (`access_token`, `token_type`, `expires_in`, `user`); `user.skills`/`interests` are fully populated.

**401 — wrong password or unknown email (identical body)**

```json
{ "error": { "code": "INVALID_CREDENTIALS", "message": "Incorrect email or password.", "details": {}, "request_id": "b0b6c1f0c2a34c8e" } }
```

- Never reveal whether the email exists. Never log the submitted password.
- 429 on the hard cap (§10) with `Retry-After`.

### 6.4 `GET /api/me`

- **Auth:** bearer. **Priority:** D (AC-C0-03/05, G3).
- **Response 200:** a flat `UserProfile` (§5.1), **not** wrapped in `user` — the frontend `AuthContext` reads this shape directly.

```json
{
  "id": "7b1f7d0e-3a52-4f5b-9a10-2f4c1d8e9a01",
  "name": "Aarav Mehta",
  "email": "aarav.demo@campus.example.edu",
  "year": 3,
  "department": "CSE",
  "bio": null,
  "skills": ["Communication", "Data Analysis", "Python", "SQL"],
  "interests": ["ai", "hackathons", "internships"],
  "is_demo": true,
  "created_at": "2026-12-01T08:00:00Z"
}
```

**401** `UNAUTHORIZED` for missing/tampered/expired token (AC-C0-03).

### 6.5 `PUT /api/me/profile`

- **Auth:** bearer. **Priority:** R (used by the profile save button; the demo one-click uses §6.6).
- **Semantics:** declarative update. Every provided collection **replaces** the stored collection; omitted fields are unchanged. One transaction across `users` and `profiles` + join tables. Idempotent: applying the same body twice yields the same profile.

**Request** (at least one field required; unknown fields → 422)

| Field | Type | Req | Rules |
| --- | --- | ---: | --- |
| `name` | string | no | 1–80 chars |
| `year` | integer \| null | no | 1–8, or `null` to clear |
| `department` | string \| null | no | ≤40 chars |
| `bio` | string \| null | no | ≤280 chars |
| `skills` | string[] | no | ≤50 items; each 1–64 chars; canonicalized (aliases accepted, e.g. `reactjs` → `React`); unknown → 422 `UNKNOWN_SKILL`; duplicates collapse |
| `interests` | string[] | no | ≤20 items; each 1–40 chars; normalized (trim, lower-case, spaces→`-`); duplicates collapse |

```json
{
  "year": 3,
  "department": "CSE",
  "skills": ["Python", "SQL", "reactjs", "Flutter"],
  "interests": ["Hackathons", "ai"]
}
```

**200 OK** — updated flat `UserProfile`. Note canonicalization + ordering: `skills` returns `["Flutter","Python","React","SQL"]`, `interests` returns `["ai","hackathons"]`.

**422 — unknown skill**

```json
{
  "error": {
    "code": "UNKNOWN_SKILL",
    "message": "Some skills are not in the campus catalogue.",
    "details": { "skills": ["Kotlin"], "hint": "Use GET /api/skills for canonical names." },
    "request_id": "b0b6c1f0c2a34c8e"
  }
}
```

### 6.6 `POST /api/me/skills`

- **Auth:** bearer. **Priority:** D (P1/G5 one-click add; AC-C2-04).
- **Why a single-skill route:** the demo adds exactly one skill with one click; this is the smallest write that proves re-ranking without a full profile round-trip.

**Request:** `{ "skill": string }`, 1–64 chars, alias-resolved.

```json
{ "skill": "Flutter" }
```

**200 OK** — updated flat `UserProfile` (the client refetches `/api/dashboard` afterwards).

```json
{
  "id": "7b1f7d0e-3a52-4f5b-9a10-2f4c1d8e9a01",
  "name": "Aarav Mehta",
  "email": "aarav.demo@campus.example.edu",
  "year": 3,
  "department": "CSE",
  "bio": null,
  "skills": ["Communication", "Data Analysis", "Flutter", "Python", "SQL"],
  "interests": ["ai", "hackathons", "internships"],
  "is_demo": true,
  "created_at": "2026-12-01T08:00:00Z"
}
```

- Idempotent via PK `(user_id, skill_id)`: adding an existing skill returns 200 with an unchanged profile.
- Aliases resolve first (`reactjs`, `react.js` → `React`; `js` → `JavaScript`; `py` → `Python`; `ui/ux`/`uiux` → `UI Design`; `ml` → `Machine Learning`; `nodejs` → `Node.js`).
- Unknown canonical skill → `422 UNKNOWN_SKILL`; blank/too long → `422 VALIDATION_ERROR`.

### 6.7 `DELETE /api/me/skills/{skill}`

- **Auth:** bearer. **Priority:** R (profile chip removal).
- **Path param:** URL-encoded canonical name or alias, e.g. `/api/me/skills/UI%20Design`.
- **Response 200:** updated flat `UserProfile`. Idempotent: removing a skill the user does not have returns 200 unchanged.
- **Errors:** 401; 422 `UNKNOWN_SKILL` if the value is not in the catalogue, or `VALIDATION_ERROR` if blank/too long.

### 6.8 `GET /api/skills`

- **Auth:** bearer. **Priority:** R (profile typeahead; prevents UI/backend canonical drift, AC-C4-04).
- **Response 200:** canonical catalogue, sorted by `canonical_name`.

```json
{
  "items": [
    { "id": "5c1e0a52-1d43-4a6b-9f10-0a1b2c3d4e01", "canonical_name": "Communication", "category": "soft", "is_sample": true },
    { "id": "5c1e0a52-1d43-4a6b-9f10-0a1b2c3d4e02", "canonical_name": "Data Analysis", "category": "data", "is_sample": true },
    { "id": "5c1e0a52-1d43-4a6b-9f10-0a1b2c3d4e03", "canonical_name": "Flutter", "category": "frontend", "is_sample": true }
  ],
  "meta": { "count": 14, "sample_content": true }
}
```

- No aliases returned; aliases are accepted on input only. `Cache-Control: private, max-age=300`.

---

## 6. Endpoint details (continued)

### 6.9 `GET /api/dashboard`

- **Auth:** bearer. **Priority:** D (AC-C1-01, demo steps 2–6, G5).
- **Purpose:** one aggregate read so the dashboard renders from one payload with one `computed_at`. All scores/urgency are computed in the same request (`app/scoring/`), no stored snapshots.
- **Response 200:** exactly the keys below. Deadlines: **all open rows** (max 50) sorted by `urgency.value` desc. Events/opportunities: top 5 each by `score` desc. `team_asks`: up to 2 derived competition targets with a skill gap (computed, no table; may be `[]`).

```json
{
  "user": {
    "id": "7b1f7d0e-3a52-4f5b-9a10-2f4c1d8e9a01",
    "name": "Aarav Mehta",
    "email": "aarav.demo@campus.example.edu",
    "year": 3,
    "department": "CSE",
    "bio": null,
    "skills": ["Communication", "Data Analysis", "Python", "SQL"],
    "interests": ["ai", "hackathons", "internships"],
    "is_demo": true,
    "created_at": "2026-12-01T08:00:00Z"
  },
  "deadlines": [
    {
      "id": "d1a00000-0000-4000-8000-000000000002",
      "entity": "deadline",
      "title": "Exam: Operating Systems Midterm",
      "type": "exam",
      "due_at": "2026-12-14T13:30:00Z",
      "status": "open",
      "course_code": null,
      "notes": null,
      "source_type": "seed",
      "source_id": null,
      "source": null,
      "is_sample": true,
      "urgency": {
        "value": 18.19,
        "components": { "days_left": 3.19, "type_weight": 5, "load": 2.5, "open_items": 5 },
        "computed_at": "2026-12-11T09:00:00Z"
      },
      "reasons": ["3.19 days left", "Exam weight 5", "5 open items"]
    },
    {
      "id": "d1a00000-0000-4000-8000-000000000004",
      "entity": "deadline",
      "title": "Registration: AI Workshop Seat",
      "type": "registration",
      "due_at": "2026-12-12T18:00:00Z",
      "status": "open",
      "course_code": null,
      "notes": null,
      "source_type": "event",
      "source_id": "e1a00000-0000-4000-8000-000000000011",
      "source": { "type": "event", "id": "e1a00000-0000-4000-8000-000000000011", "title": "AI/ML Workshop" },
      "is_sample": true,
      "urgency": {
        "value": 17.05,
        "components": { "days_left": 1.38, "type_weight": 2, "load": 2.5, "open_items": 5 },
        "computed_at": "2026-12-11T09:00:00Z"
      },
      "reasons": ["1.38 days left", "Registration weight 2", "5 open items"]
    }
  ],
  "events": [
    {
      "id": "e1a00000-0000-4000-8000-000000000001",
      "entity": "event",
      "type": "hackathon",
      "event_type": "hackathon",
      "title": "Campus Flutter Buildathon",
      "description": "48-hour mobile build sprint. Sample content.",
      "location": "Innovation Lab",
      "starts_at": "2026-12-19T09:00:00Z",
      "ends_at": "2026-12-21T18:00:00Z",
      "registration_deadline": "2026-12-15T23:59:00Z",
      "organizer": "Mobile Dev Club",
      "tags": ["hackathons", "mobile-dev"],
      "required_skills": ["Flutter", "Git"],
      "is_sample": true,
      "score": 45.78,
      "components": { "skill_match": 0, "interest_match": 6.67, "deadline_proximity": 15.44, "profile_fit": 0 },
      "reasons": ["Hackathons is in your interests", "Registration closes in 4.63 days"],
      "is_registered": false,
      "registration": null
    }
  ],
  "opportunities": [
    {
      "id": "0b1a0000-0000-4000-8000-000000000002",
      "entity": "opportunity",
      "kind": "internship",
      "type": "internship",
      "title": "Flutter Mobile Intern",
      "description": "Sample internship for a mobile team.",
      "organization": "Campus Labs (sample)",
      "deadline_at": "2026-12-20T23:59:00Z",
      "url": "https://example.invalid/opp-flutter-intern",
      "tags": ["internships", "mobile-dev"],
      "required_skills": ["Flutter", "UI Design"],
      "is_sample": true,
      "score": 12.92,
      "components": { "skill_match": 0, "interest_match": 6.67, "deadline_proximity": 6.25, "profile_fit": 0 },
      "reasons": ["Internships is in your interests", "Deadline in 9.62 days"],
      "is_tracked": false,
      "tracking": null
    }
  ],
  "team_asks": [
    {
      "target_id": "0b1a0000-0000-4000-8000-000000000005",
      "target_type": "opportunity",
      "title": "Product Design Challenge",
      "score": 38.1,
      "missing_skills": ["UI Design", "Public Speaking"],
      "reason": "2 skills missing for this competition"
    }
  ],
  "counts": { "deadlines_open": 5, "events_ranked": 6, "opportunities_ranked": 6, "registrations": 1 },
  "meta": {
    "computed_at": "2026-12-11T09:00:00Z",
    "limits": { "deadlines": 50, "events": 5, "opportunities": 5, "team_asks": 2 },
    "weights": {
      "ranked": { "skill_match_max": 50, "interest_match_max": 20, "deadline_proximity_max": 20, "profile_fit_max": 10, "proximity_horizon_days": 14, "interest_overlap_cap": 3 },
      "urgency": { "type_weights": { "exam": 5, "application": 4, "assignment": 3, "registration": 2 }, "load_per_open_item": 0.5, "load_cap": 20, "min_days_left": 0.25 },
      "team": { "gain_formula": "newly_covered - 0.2 * redundant", "default_limit": 3, "max_limit": 3 }
    },
    "sample_content": true
  }
}
```

- `team_asks[]` is a convenience projection for the "team ask" content type in AC-C1-01; it is computed from competition opportunities + the team gap algorithm. If the backend cannot compute it within budget, return `[]` — deadlines + events + opportunities still satisfy "≥3 of 4 types".
- 401 missing/invalid token; 503 `SERVICE_UNAVAILABLE` when the DB read fails (no partial 200 with fake data).
- `meta.weights` must be byte-for-byte the same object as §5.8 so QA can recompute top-1 from any surface.

### 6.10 `GET /api/deadlines`

- **Auth:** bearer. **Priority:** D (C1, AC-C1-02/03/06/09).
- **Query params**

| Param | Type | Default | Rules |
| --- | --- | --- | --- |
| `status` | enum | `open` | `open`, `done`, `cancelled`, `all` |
| `type` | enum | none | `assignment`, `exam`, `application`, `registration` |
| `limit` | integer | 20 | 1–50 |
| `offset` | integer | 0 | 0–1000 |

- **Order:** `urgency.value` desc, then `due_at` asc, then `id` asc. Urgency is computed for every returned row from the **same** `now` and the user's full open-item count (filters do not change `components.open_items`).
- **Response 200**

```json
{
  "items": [
    {
      "id": "d1a00000-0000-4000-8000-000000000002",
      "entity": "deadline",
      "title": "Exam: Operating Systems Midterm",
      "type": "exam",
      "due_at": "2026-12-14T13:30:00Z",
      "status": "open",
      "course_code": null,
      "notes": null,
      "source_type": "seed",
      "source_id": null,
      "source": null,
      "is_sample": true,
      "urgency": {
        "value": 18.19,
        "components": { "days_left": 3.19, "type_weight": 5, "load": 2.5, "open_items": 5 },
        "computed_at": "2026-12-11T09:00:00Z"
      },
      "reasons": ["3.19 days left", "Exam weight 5", "5 open items"]
    }
  ],
  "meta": {
    "computed_at": "2026-12-11T09:00:00Z",
    "total": 5,
    "returned": 1,
    "limit": 20,
    "offset": 0,
    "has_more": true,
    "filters": { "status": "open", "type": "exam" },
    "weights": { "identical to §5.8": true },
    "sample_content": true
  }
}
```

*(In a real response `meta.weights` is the full §5.8 object; abbreviated here only to keep the example short.)*

- Empty state: `{"items":[],"meta":{...total:0...}}` — 200, never 404 (AC-C1-09).
- 422 for invalid enum/range; 401; 503 on DB failure.

### 6.11 `PATCH /api/deadlines/{id}`

- **Auth:** bearer. **Priority:** R (proves urgency recomputes on read for P10/AC-C1-06; also lets a user close an item, which changes `load`).
- **Path:** `{id}` UUID; invalid format → 422; valid but not owned → `404 DEADLINE_NOT_FOUND` (no existence leak).
- **Request:** at least one of the fields below; unknown fields → 422. `source_type`/`source_id` are immutable.

| Field | Type | Rules |
| --- | --- | --- |
| `title` | string | 1–200 chars |
| `type` | enum | `assignment`, `exam`, `application`, `registration` |
| `due_at` | timestamp | ISO-8601 UTC; may be in the past (overdue) |
| `status` | enum | `open`, `done`, `cancelled` |
| `course_code` | string \| null | ≤20 chars |
| `notes` | string \| null | ≤1000 chars |

```json
{ "due_at": "2026-12-13T09:00:00Z" }
```

- **200 OK:** the updated `DeadlineItem` with urgency recomputed at this request's `computed_at`.

```json
{
  "id": "d1a00000-0000-4000-8000-000000000002",
  "entity": "deadline",
  "title": "Exam: Operating Systems Midterm",
  "type": "exam",
  "due_at": "2026-12-13T09:00:00Z",
  "status": "open",
  "course_code": null,
  "notes": null,
  "source_type": "seed",
  "source_id": null,
  "source": null,
  "is_sample": true,
  "urgency": {
    "value": 27.6,
    "components": { "days_left": 1.99, "type_weight": 5, "load": 2.5, "open_items": 5 },
    "computed_at": "2026-12-11T09:00:00Z"
  },
  "reasons": ["1.99 days left", "Exam weight 5", "5 open items"]
}
```

- Concurrency: last write wins (single-owner demo). No ETag/If-Match in v1.
- 401, 404, 422.

### 6.12 `GET /api/events`

- **Auth:** bearer. **Priority:** D (C2, AC-C2-01/03/04).
- **Query params:** `type` (event_type enum), `include_past` (bool, default `false`; excludes `starts_at < now`), `limit` (1–50, default 20), `offset` (0–1000).
- **Ranking:** score computed for the **full** candidate set, sorted desc (§7.1), then sliced. `meta.total` is the candidate count, so `has_more` is meaningful.
- **Response 200**

```json
{
  "items": [
    {
      "id": "e1a00000-0000-4000-8000-000000000001",
      "entity": "event",
      "type": "hackathon",
      "event_type": "hackathon",
      "title": "Campus Flutter Buildathon",
      "description": "48-hour mobile build sprint. Sample content.",
      "location": "Innovation Lab",
      "starts_at": "2026-12-19T09:00:00Z",
      "ends_at": "2026-12-21T18:00:00Z",
      "registration_deadline": "2026-12-15T23:59:00Z",
      "organizer": "Mobile Dev Club",
      "tags": ["hackathons", "mobile-dev"],
      "required_skills": ["Flutter", "Git"],
      "is_sample": true,
      "score": 82.11,
      "components": { "skill_match": 50, "interest_match": 6.67, "deadline_proximity": 15.44, "profile_fit": 10 },
      "reasons": ["Matches Flutter and Git in your skills", "Hackathons is in your interests", "Registration closes in 4.63 days"],
      "is_registered": false,
      "registration": null
    },
    {
      "id": "e1a00000-0000-4000-8000-000000000011",
      "entity": "event",
      "type": "workshop",
      "event_type": "workshop",
      "title": "AI/ML Workshop",
      "description": "Hands-on intro workshop. Sample content.",
      "location": "Auditorium A",
      "starts_at": "2026-12-18T14:00:00Z",
      "ends_at": null,
      "registration_deadline": "2026-12-17T23:59:00Z",
      "organizer": "AI Club",
      "tags": ["ai", "ml"],
      "required_skills": ["Machine Learning", "Python"],
      "is_sample": true,
      "score": 45.78,
      "components": { "skill_match": 25, "interest_match": 6.67, "deadline_proximity": 9.11, "profile_fit": 5 },
      "reasons": ["Matches Python in your skills", "AI is in your interests", "Registration closes in 6.62 days"],
      "is_registered": false,
      "registration": null
    }
  ],
  "meta": {
    "computed_at": "2026-12-11T09:00:00Z",
    "total": 6,
    "returned": 2,
    "limit": 20,
    "offset": 0,
    "has_more": true,
    "filters": { "type": null, "include_past": false },
    "weights": { "identical to §5.8": true },
    "sample_content": true
  }
}
```

- Empty state 200 with `items: []` and `total: 0`. 422 invalid filter; 401; 503.

### 6.13 `POST /api/events/{id}/register`

- **Auth:** bearer. **Priority:** D (AC-C1-08, AC-C2-08; G3).
- **Effect (one transaction):**
  1. Validate the event exists, else `404 EVENT_NOT_FOUND`.
  2. If `registration_deadline` is set and `< now`, `409 REGISTRATION_CLOSED` (S-06 behaviour, enforced).
  3. `INSERT INTO registrations(user_id,'event',id,'registered') ON CONFLICT DO NOTHING` (unique `user_id,source_type,source_id`).
  4. Ensure exactly one deadline row: `title = "Registration: <event.title>"`, `type='registration'`, `due_at = registration_deadline ?? starts_at`, `source_type='event'`, `source_id=id`, `status='open'`, `is_sample=event.is_sample` (partial unique index).
  5. Return the current state, regardless of whether this call inserted or reused rows.
- **Request:** no body. (An empty JSON object is also accepted; any other body fields → 422.)
- **200 OK — first call**

```json
{
  "registration": {
    "id": "8a9b0c1d-2e3f-4a5b-8c6d-7e8f9a0b1c2d",
    "source_type": "event",
    "source_id": "e1a00000-0000-4000-8000-000000000001",
    "status": "registered",
    "created_at": "2026-12-11T09:00:00Z"
  },
  "deadline": {
    "id": "d1a00000-0000-4000-8000-000000000013",
    "entity": "deadline",
    "title": "Registration: Campus Flutter Buildathon",
    "type": "registration",
    "due_at": "2026-12-15T23:59:00Z",
    "status": "open",
    "course_code": null,
    "notes": null,
    "source_type": "event",
    "source_id": "e1a00000-0000-4000-8000-000000000001",
    "source": { "type": "event", "id": "e1a00000-0000-4000-8000-000000000001", "title": "Campus Flutter Buildathon" },
    "is_sample": true,
    "urgency": {
      "value": 7.32,
      "components": { "days_left": 4.63, "type_weight": 2, "load": 3.0, "open_items": 6 },
      "computed_at": "2026-12-11T09:00:00Z"
    },
    "reasons": ["4.63 days left", "Registration weight 2", "6 open items"]
  },
  "created": true,
  "already_registered": false,
  "event": { "id": "e1a00000-0000-4000-8000-000000000001", "title": "Campus Flutter Buildathon", "is_registered": true }
}
```

- **200 OK — repeat / double click:** identical body with `"created": false, "already_registered": true`, same `registration.id`, same deadline row, **no new rows** (AC-C2-08). The UI treats this as success ("Already registered").
- **409 — closed**

```json
{ "error": { "code": "REGISTRATION_CLOSED", "message": "Registration closed on 2026-12-10T23:59:00Z.", "details": { "registration_deadline": "2026-12-10T23:59:00Z" }, "request_id": "b0b6c1f0c2a34c8e" } }
```

- 401, 404, 409, 422 (invalid UUID), 503. No 500 on repeat; idempotency is enforced by the DB, not by a read-then-write check.

### 6.14 `GET /api/opportunities`

- **Auth:** bearer. **Priority:** D (C2, AC-C2-02/06).
- **Query params:** `kind` (`internship`, `competition`, `scholarship`, `project`), `include_past` (bool, default `false`; excludes `deadline_at < now`), `limit` (1–50, default 20), `offset` (0–1000).
- **Order:** `score` desc (§7.1), then earlier relevant date, then id. Same `components`/`reasons` contract as events.
- **Response 200**

```json
{
  "items": [
    {
      "id": "0b1a0000-0000-4000-8000-000000000003",
      "entity": "opportunity",
      "kind": "internship",
      "type": "internship",
      "title": "Backend Python Intern",
      "description": "Sample backend internship.",
      "organization": "Campus Labs (sample)",
      "deadline_at": "2026-12-18T23:59:00Z",
      "url": "https://example.invalid/opp-backend-intern",
      "tags": ["internships", "backend"],
      "required_skills": ["FastAPI", "Python", "SQL"],
      "is_sample": true,
      "score": 54.11,
      "components": { "skill_match": 33.33, "interest_match": 6.67, "deadline_proximity": 9.11, "profile_fit": 5 },
      "reasons": ["Matches Python and SQL in your skills", "Internships is in your interests", "Deadline in 7.62 days"],
      "is_tracked": false,
      "tracking": null
    },
    {
      "id": "0b1a0000-0000-4000-8000-000000000002",
      "entity": "opportunity",
      "kind": "internship",
      "type": "internship",
      "title": "Flutter Mobile Intern",
      "description": "Sample internship for a mobile team.",
      "organization": "Campus Labs (sample)",
      "deadline_at": "2026-12-20T23:59:00Z",
      "url": "https://example.invalid/opp-flutter-intern",
      "tags": ["internships", "mobile-dev"],
      "required_skills": ["Flutter", "UI Design"],
      "is_sample": true,
      "score": 42.92,
      "components": { "skill_match": 25, "interest_match": 6.67, "deadline_proximity": 6.25, "profile_fit": 5 },
      "reasons": ["Matches Flutter in your skills", "Internships is in your interests", "Deadline in 9.62 days"],
      "is_tracked": false,
      "tracking": null
    }
  ],
  "meta": {
    "computed_at": "2026-12-11T09:00:00Z",
    "total": 6,
    "returned": 2,
    "limit": 20,
    "offset": 0,
    "has_more": true,
    "filters": { "kind": null, "include_past": false },
    "weights": { "identical to §5.8": true },
    "sample_content": true
  }
}
```

### 6.15 `POST /api/opportunities/{id}/track`

- **Auth:** bearer. **Priority:** D (AC-C2-09, G3).
- **Effect (one transaction):** same pattern as §6.13, with `status='tracked'` and a deadline row `title = "Application: <opp.title>"`, `type='application'`, `due_at = deadline_at`, `source_type='opportunity'`.
- **409 `NO_DEADLINE_TO_TRACK`** when `deadline_at` is null (refuses to invent a date — grounding honesty; see `ACCEPTANCE.md` §2.2).
- **Request:** no body.

**200 OK — first call**

```json
{
  "registration": {
    "id": "8a9b0c1d-2e3f-4a5b-8c6d-7e8f9a0b1c3e",
    "source_type": "opportunity",
    "source_id": "0b1a0000-0000-4000-8000-000000000002",
    "status": "tracked",
    "created_at": "2026-12-11T09:00:00Z"
  },
  "deadline": {
    "id": "d1a00000-0000-4000-8000-000000000014",
    "entity": "deadline",
    "title": "Application: Flutter Mobile Intern",
    "type": "application",
    "due_at": "2026-12-20T23:59:00Z",
    "status": "open",
    "course_code": null,
    "notes": null,
    "source_type": "opportunity",
    "source_id": "0b1a0000-0000-4000-8000-000000000002",
    "source": { "type": "opportunity", "id": "0b1a0000-0000-4000-8000-000000000002", "title": "Flutter Mobile Intern" },
    "is_sample": true,
    "urgency": {
      "value": 7.66,
      "components": { "days_left": 9.62, "type_weight": 4, "load": 3.5, "open_items": 7 },
      "computed_at": "2026-12-11T09:00:00Z"
    },
    "reasons": ["9.62 days left", "Application weight 4", "7 open items"]
  },
  "created": true,
  "already_tracked": false,
  "opportunity": { "id": "0b1a0000-0000-4000-8000-000000000002", "title": "Flutter Mobile Intern", "is_tracked": true }
}
```

- Repeat: `"created": false, "already_tracked": true`, no duplicate rows (`AC-C2-09`). `registration.status` uses `tracked` for opportunities (DB check allows it).
- 401, 404 `OPPORTUNITY_NOT_FOUND`, 409 `NO_DEADLINE_TO_TRACK`, 422, 503.

<!-- PART4 -->
