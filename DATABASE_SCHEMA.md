# Database Schema — Smart Campus Assistant

> Owner: `database-engineer` (Task 4.2)  
> Status: **proposed schema spec (ready for S4 contract freeze / S5 implementation)**  
> Date: 2026-12-11 (UTC)  
> Inputs: `ARCHITECTURE.md`, `PROJECT_BRIEF.md`, `DECISIONS.md` (D-002), `docs/product/acceptance/ACCEPTANCE.md`, `docs/analysis/research/RESEARCH.md`, `API_CONTRACTS.md` (stub — field names aligned to Architecture/Acceptance until S4 freezes).  
> Scope: schema + migrations + seed + retention/privacy + commands. No application code.

## 1. Engine decision

| Choice | Decision | Rationale |
| --- | --- | --- |
| **Primary engine** | **PostgreSQL 16 on Neon (managed)** | Required by D-002; persistent (unlike Render Postgres 30-day expiry, R-69/70); supports UUID, timestamptz, JSONB, partial/GIN indexes, CHECK constraints, transactional DDL; free tier fits demo scale (<=200 catalogue rows, <=50 users). TLS required. |
| Driver/ORM (implementation hint) | SQLAlchemy 2.x / SQLModel + psycopg (sync) or asyncpg (async) | Matches FastAPI stack in ARCHITECTURE; migrations via Alembic. (ORM choice is backend-owned; schema below is engine-level truth.) |
| Local dev fallback | SQLite (file) **or** local Postgres via Docker | Only for offline dev. Production target remains Neon Postgres. SQLite fallback requires dropping ENUM/JSONB-specific features; document as `DEFERRED` migration parity risk. |
| Rejected alternatives | Render Postgres (expires 30d, disqualifying for persistence G3), MongoDB/second datastore (unneeded complexity, no join integrity for ranking), Redis (no background worker/cron needed; in-memory cache is enough per D-002), pgvector/embeddings (200-row demo; deterministic scoring sufficient per ARCHITECTURE §15). |

**Scale assumption:** <=50 users, <=200 catalogue rows, <=10 writes/user, <=20 LLM calls/demo. All demo-critical reads are small indexed lookups + bounded catalogue scans (<200 rows) scored in app/SQL. No sharding/partitioning.

## 2. Entity relationship overview

```mermaid
erDiagram
  USERS ||--|| PROFILES : "has (1:1)"
  USERS ||--o{ USER_SKILLS : has
  SKILLS ||--o{ USER_SKILLS : "referenced by"
  USERS ||--o{ USER_INTERESTS : has
  USERS ||--o{ REGISTRATIONS : makes
  USERS ||--o{ DEADLINES : owns
  USERS ||--o{ ASSISTANT_REQUEST_CACHE : has

  EVENTS ||--o{ EVENT_REQUIRED_SKILLS : requires
  SKILLS ||--o{ EVENT_REQUIRED_SKILLS : "referenced by"
  OPPORTUNITIES ||--o{ OPPORTUNITY_REQUIRED_SKILLS : requires
  SKILLS ||--o{ OPPORTUNITY_REQUIRED_SKILLS : "referenced by"

  EVENTS ||--o{ REGISTRATIONS : "source (polymorphic)"
  OPPORTUNITIES ||--o{ REGISTRATIONS : "source (polymorphic)"
  EVENTS ||--o{ DEADLINES : "source (polymorphic)"
  OPPORTUNITIES ||--o{ DEADLINES : "source (polymorphic)"

  PERSONAS ||--o{ PERSONA_SKILLS : has
  SKILLS ||--o{ PERSONA_SKILLS : "referenced by"
```

**Relationship notes (explicit):**
- `users -> profiles`: 1:1. Profile is the scoring context owner.
- `users -> user_skills -> skills`: many-to-many via join table; canonical `skills` prevents React/ReactJS drift (AC-C4-04).
- `events/opportunities -> *_required_skills -> skills`: many-to-many; required skills drive deterministic ranking and team gap coverage.
- `registrations` and `deadlines` use a **polymorphic source** (`source_type`, `source_id`) because a deadline/registration can originate from an event or an opportunity (and manual deadlines are stretch). Polymorphic FK cannot be enforced by a single SQL FK; integrity is enforced by CHECK + application/service validation + unique constraint. (See §4.)
- `personas` are seeded synthetic peers for team formation only; they are **not** login users and have no auth rows.

## 3. Tables (columns, types, constraints)

Conventions: all timestamps `timestamptz` stored UTC; IDs `uuid` (app-generated UUIDv4 or `gen_random_uuid()`); strings `text` unless a bound is useful; enums implemented as `text` + CHECK for migration simplicity (can become native PG enums later). No real PII.

### 3.1 `users` (auth identity)

| Column | Type | Null | Default | Constraints / Notes |
| --- | --- | --- | --- | --- |
| id | uuid | NO | `gen_random_uuid()` | PK |
| email | text | NO | — | UNIQUE (`users_email_uq`); stored lower-cased/trimmed by app; format validated by API |
| password_hash | text | NO | — | bcrypt/passlib hash only; never plaintext |
| name | text | NO | — | display name (synthetic for demo) |
| is_demo | boolean | NO | `false` | marks seeded demo accounts |
| created_at | timestamptz | NO | `now()` | |
| updated_at | timestamptz | NO | `now()` | updated by app/trigger (optional) |

**Delete behaviour:** deleting a user cascades to profile, skills, interests, registrations, deadlines, assistant cache (see FKs). Users are not deleted in demo; admin-only operation.

### 3.2 `profiles` (scoring context)

| Column | Type | Null | Default | Constraints / Notes |
| --- | --- | --- | --- | --- |
| user_id | uuid | NO | — | PK, FK -> `users(id)` ON DELETE CASCADE |
| year | smallint | YES | NULL | e.g. 1-6; CHECK `year BETWEEN 1 AND 8` when not null |
| department | text | YES | NULL | e.g. `CSE` |
| bio | text | YES | NULL | optional; not required for MVP |
| created_at | timestamptz | NO | `now()` | |
| updated_at | timestamptz | NO | `now()` | |

**Delete behaviour:** FK to users ON DELETE CASCADE.

### 3.3 `skills` (canonical skill catalogue)

| Column | Type | Null | Default | Constraints / Notes |
| --- | --- | --- | --- | --- |
| id | uuid | NO | `gen_random_uuid()` | PK |
| canonical_name | text | NO | — | UNIQUE (`skills_canonical_name_uq`); canonical display/value (e.g. `Flutter`, `React`, `Python`) |
| normalized_name | text | NO | — | UNIQUE (`skills_normalized_name_uq`); lowercased trimmed key used for dedupe (`reactjs` -> maps to canonical `React` via seed/alias rule; see §6) |
| category | text | YES | NULL | e.g. `frontend`, `backend`, `data`, `design`, `soft` |
| is_sample | boolean | NO | `true` | seeded sample content |
| created_at | timestamptz | NO | `now()` | |

**Delete behaviour:** RESTRICT delete if referenced by any join table (prevents orphaned scoring refs). Demo never deletes skills.

### 3.4 `skill_aliases` (normalization / AC-C4-04)

| Column | Type | Null | Default | Constraints / Notes |
| --- | --- | --- | --- | --- |
| alias_normalized | text | NO | — | PK; e.g. `reactjs`, `react.js` normalized to `reactjs` |
| skill_id | uuid | NO | — | FK -> `skills(id)` ON DELETE RESTRICT |
| created_at | timestamptz | NO | `now()` | |

Purpose: collapses ReactJS/React/react variants to one canonical skill row. Lookup used by profile-edit and seed import.

### 3.5 `user_skills` (profile skills; P1 edit)

| Column | Type | Null | Default | Constraints / Notes |
| --- | --- | --- | --- | --- |
| user_id | uuid | NO | — | FK -> `users(id)` ON DELETE CASCADE |
| skill_id | uuid | NO | — | FK -> `skills(id)` ON DELETE RESTRICT |
| proficiency | smallint | YES | NULL | optional 1-5; not required by MVP scoring |
| created_at | timestamptz | NO | `now()` | |

**Constraints:** PK/UNIQUE (`user_id`, `skill_id`) (`user_skills_user_skill_uq`). Idempotent add-skill (AC/P1).  
**Delete behaviour:** cascade when user deleted; restrict if skill referenced (should not happen).

### 3.6 `user_interests` (profile interests)

| Column | Type | Null | Default | Constraints / Notes |
| --- | --- | --- | --- | --- |
| user_id | uuid | NO | — | FK -> `users(id)` ON DELETE CASCADE |
| interest | text | NO | — | normalized lower-case token/phrase (e.g. `hackathons`, `mobile-dev`) |
| created_at | timestamptz | NO | `now()` | |

**Constraints:** PK/UNIQUE (`user_id`, `interest`). Simple table preferred over JSONB for indexing/overlap queries; JSONB mirror on profile is unnecessary.

### 3.7 `events` (catalogue)

| Column | Type | Null | Default | Constraints / Notes |
| --- | --- | --- | --- | --- |
| id | uuid | NO | `gen_random_uuid()` | PK |
| title | text | NO | — | |
| event_type | text | NO | — | CHECK in (`workshop`,`hackathon`,`seminar`,`club`,`career`,`competition`,`other`) |
| description | text | YES | NULL | sample text |
| location | text | YES | NULL | e.g. `Auditorium A` / `Online` |
| starts_at | timestamptz | NO | — | event start |
| ends_at | timestamptz | YES | NULL | |
| registration_deadline | timestamptz | YES | NULL | used for deadline/proximity scoring |
| organizer | text | YES | NULL | synthetic (e.g. `CS Club`) |
| tags | text[] | NO | `'{}'` | interest tags for overlap scoring |
| is_sample | boolean | NO | `true` | UI/README "sample content" |
| created_at | timestamptz | NO | `now()` | |

### 3.8 `event_required_skills`

| Column | Type | Null | Default | Constraints / Notes |
| --- | --- | --- | --- | --- |
| event_id | uuid | NO | — | FK -> `events(id)` ON DELETE CASCADE |
| skill_id | uuid | NO | — | FK -> `skills(id)` ON DELETE RESTRICT |

**Constraints:** PK/UNIQUE (`event_id`, `skill_id`).

### 3.9 `opportunities` (catalogue)

| Column | Type | Null | Default | Constraints / Notes |
| --- | --- | --- | --- | --- |
| id | uuid | NO | `gen_random_uuid()` | PK |
| title | text | NO | — | |
| kind | text | NO | — | CHECK in (`internship`,`competition`,`scholarship`,`project`) (covers AC-C2-02) |
| description | text | YES | NULL | |
| organization | text | YES | NULL | synthetic |
| deadline_at | timestamptz | YES | NULL | application/registration deadline |
| url | text | YES | NULL | placeholder/synthetic; not required for demo |
| tags | text[] | NO | `'{}'` | |
| is_sample | boolean | NO | `true` | |
| created_at | timestamptz | NO | `now()` | |

### 3.10 `opportunity_required_skills`

| Column | Type | Null | Default | Constraints / Notes |
| --- | --- | --- | --- | --- |
| opportunity_id | uuid | NO | — | FK -> `opportunities(id)` ON DELETE CASCADE |
| skill_id | uuid | NO | — | FK -> `skills(id)` ON DELETE RESTRICT |

**Constraints:** PK/UNIQUE (`opportunity_id`, `skill_id`).

### 3.11 `registrations` (event/opportunity user action)

| Column | Type | Null | Default | Constraints / Notes |
| --- | --- | --- | --- | --- |
| id | uuid | NO | `gen_random_uuid()` | PK |
| user_id | uuid | NO | — | FK -> `users(id)` ON DELETE CASCADE |
| source_type | text | NO | — | CHECK in (`event`,`opportunity`) |
| source_id | uuid | NO | — | id of event/opportunity row (polymorphic; app validates existence) |
| status | text | NO | `'registered'` | CHECK in (`registered`,`tracked`,`cancelled`) |
| created_at | timestamptz | NO | `now()` | |

**Constraints:** UNIQUE (`user_id`, `source_type`, `source_id`) (`registrations_user_source_uq`) — enforces idempotent register/track (AC-C2-08/09, G3).  
**Delete behaviour:** cascade on user delete; source row deletion is **RESTRICT** at service level (demo does not delete catalogue rows). If catalogue deletion is ever added, service must clean up registrations first; no DB FK possible for polymorphic source.

### 3.12 `deadlines` (user-visible deadline manager rows)

| Column | Type | Null | Default | Constraints / Notes |
| --- | --- | --- | --- | --- |
| id | uuid | NO | `gen_random_uuid()` | PK |
| user_id | uuid | NO | — | FK -> `users(id)` ON DELETE CASCADE |
| title | text | NO | — | denormalized display title (stable for assistant citations) |
| type | text | NO | — | CHECK in (`assignment`,`exam`,`application`,`registration`) (all 4 represented; AC-C1-02) |
| due_at | timestamptz | NO | — | authoritative due datetime |
| source_type | text | YES | NULL | CHECK in (`event`,`opportunity`,`manual`,`seed`) when not null |
| source_id | uuid | YES | NULL | polymorphic source ref; null for manual/seed-only rows |
| status | text | NO | `'open'` | CHECK in (`open`,`done`,`cancelled`) |
| course_code | text | YES | NULL | optional context for assistant grounding |
| notes | text | YES | NULL | optional |
| is_sample | boolean | NO | `true` | seeded demo data marker |
| created_at | timestamptz | NO | `now()` | |
| updated_at | timestamptz | NO | `now()` | |

**Constraints:** UNIQUE (`user_id`, `source_type`, `source_id`) WHERE `source_type IS NOT NULL AND source_id IS NOT NULL` (`deadlines_user_source_uq`) — idempotent auto-created deadline from registration/track (AC-C1-08, AC-C2-08/09).  
**No `urgency` column:** urgency is computed on read per D-002/AC-C1-06 (`days_left * type_weight * load`, components returned). Storing urgency would violate "no cron/cached snapshot older than request".  
**Delete behaviour:** cascade on user delete.

### 3.13 `personas` (synthetic peers for team formation)

| Column | Type | Null | Default | Constraints / Notes |
| --- | --- | --- | --- | --- |
| id | uuid | NO | `gen_random_uuid()` | PK |
| name | text | NO | — | synthetic first name/display name |
| summary | text | YES | NULL | one-line synthetic bio |
| year | smallint | YES | NULL | |
| department | text | YES | NULL | |
| is_sample | boolean | NO | `true` | must be true for seeded rows |
| created_at | timestamptz | NO | `now()` | |

### 3.14 `persona_skills`

| Column | Type | Null | Default | Constraints / Notes |
| --- | --- | --- | --- | --- |
| persona_id | uuid | NO | — | FK -> `personas(id)` ON DELETE CASCADE |
| skill_id | uuid | NO | — | FK -> `skills(id)` ON DELETE RESTRICT |

**Constraints:** PK/UNIQUE (`persona_id`, `skill_id`).

### 3.15 `assistant_request_cache` (optional but recommended per F2/P5)

| Column | Type | Null | Default | Constraints / Notes |
| --- | --- | --- | --- | --- |
| id | uuid | NO | `gen_random_uuid()` | PK |
| user_id | uuid | NO | — | FK -> `users(id)` ON DELETE CASCADE |
| question_hash | text | NO | — | SHA-256 of normalized(question)+user_id+context_version |
| question_text | text | NO | — | original question (demo-only; see privacy) |
| response_json | jsonb | NO | — | stored response shape `{answer_text,mode,citations,cards}` |
| mode | text | NO | — | CHECK in (`live`,`fallback`,`cached`) |
| provider_request_id | text | YES | NULL | for G4 evidence; never secrets |
| created_at | timestamptz | NO | `now()` | |
| expires_at | timestamptz | NO | — | short TTL (e.g. 10-30 min) |

**Constraints:** UNIQUE (`user_id`, `question_hash`) (`assistant_cache_user_hash_uq`).  
**Delete behaviour:** cascade on user delete; expired rows can be deleted by app on read/write (no cron required). This table is safe to drop if S6 chooses pure in-memory cache; schema keeps it optional.

### 3.16 `refresh_tokens` (DEFERRED / optional)

Not required for MVP (stateless JWT per ARCHITECTURE §10). If added later: store token hash, user_id FK cascade, expires_at, revoked_at. **DEFERRED**.

## 4. Constraints and integrity rules

| Rule | Enforcement |
| --- | --- |
| Email unique, case-insensitive in practice | unique index on `lower(email)` (preferred) or app-normalized unique column; both acceptable — migration uses `UNIQUE(email)` plus app normalization; add functional unique index in migration 001. |
| One profile per user | `profiles.user_id` is PK + FK. |
| No duplicate skill per user | unique (`user_id`,`skill_id`). |
| Canonical skills unique | unique `normalized_name` and `canonical_name`. |
| Idempotent register/track | unique (`user_id`,`source_type`,`source_id`) on `registrations`. |
| Idempotent auto-deadline from source | partial unique (`user_id`,`source_type`,`source_id`) on `deadlines` where source fields not null. |
| Valid source types | CHECK constraints. Polymorphic source existence validated in service layer (and by transaction that reads source row before insert). |
| Valid deadline/event kinds | CHECK constraints match acceptance (4 deadline types; 4 opportunity kinds). |
| Score/urgency not stored as truth | no urgency/score snapshot columns except optional cache payload. |
| FK delete behaviour summary | `users` -> child rows: CASCADE. `skills` referenced by join tables: RESTRICT. `events/opportunities` -> required-skill joins: CASCADE. Catalogue source rows: no DB cascade to polymorphic registrations/deadlines (service-managed; demo does not delete catalogue). |

## 5. Indexes (mapped to named query patterns)

Only indexes that support a named demo-critical query pattern. No speculative indexing.

| Table | Index / constraint | Type | Named query pattern it serves |
| --- | --- | --- | --- |
| `users` | `users_pkey(id)` | PK btree | Auth lookup by id (`GET /api/me`, JWT subject). |
| `users` | `users_email_lc_uq` on `lower(email)` | unique btree | Login/register lookup: `SELECT id,password_hash FROM users WHERE lower(email)=lower($1)`. |
| `profiles` | `profiles_pkey(user_id)` | PK btree | Profile fetch by current user. |
| `user_skills` | `user_skills_pkey(user_id, skill_id)` | PK btree | Profile skill set for scoring: `SELECT skill_id FROM user_skills WHERE user_id=$1`. |
| `user_skills` | `user_skills_skill_id_idx(skill_id)` | btree | Reverse lookup / FK support (admin/debug); small table but cheap. |
| `user_interests` | `user_interests_pkey(user_id, interest)` | PK btree | Interest overlap for scoring. |
| `skills` | `skills_normalized_name_uq` | unique btree | Skill normalization lookup on profile edit: `WHERE normalized_name=$1`. |
| `skill_aliases` | `skill_aliases_pkey(alias_normalized)` | PK btree | Alias resolution on add-skill (`ReactJS` -> canonical). |
| `events` | `events_pkey(id)` | PK btree | Event detail/register lookup. |
| `events` | `events_registration_deadline_idx(registration_deadline)` | btree | Upcoming-event scan / deadline proximity scoring (bounded by catalogue size; supports `WHERE registration_deadline >= now()-interval`). |
| `event_required_skills` | `event_required_skills_pkey(event_id, skill_id)` | PK btree | Required skills for event scoring: `WHERE event_id IN (...)`. |
| `event_required_skills` | `event_required_skills_skill_id_idx(skill_id)` | btree | Flutter-rerank proof / "which events require skill X" diagnostics. |
| `opportunities` | `opportunities_pkey(id)` | PK btree | Opportunity detail/track lookup. |
| `opportunities` | `opportunities_kind_deadline_idx(kind, deadline_at)` | btree | Filter/list by kind and upcoming deadline (AC-C2-02 kinds; dashboard). |
| `opportunity_required_skills` | `opportunity_required_skills_pkey(opportunity_id, skill_id)` | PK btree | Required skills for opportunity scoring. |
| `opportunity_required_skills` | `opportunity_required_skills_skill_id_idx(skill_id)` | btree | Flutter-rerank proof / diagnostics. |
| `registrations` | `registrations_pkey(id)` | PK btree | Row fetch. |
| `registrations` | `registrations_user_source_uq(user_id, source_type, source_id)` | unique btree | Idempotent register/track check (AC-C2-08/09): `INSERT ... ON CONFLICT DO NOTHING/RETURNING`. |
| `registrations` | `registrations_user_created_idx(user_id, created_at DESC)` | btree | "My registrations" / dashboard join. |
| `deadlines` | `deadlines_pkey(id)` | PK btree | Row fetch. |
| `deadlines` | `deadlines_user_due_idx(user_id, due_at ASC)` | btree | **Primary C1 query:** `SELECT * FROM deadlines WHERE user_id=$1 AND status='open' ORDER BY due_at ASC` then compute urgency in app. |
| `deadlines` | `deadlines_user_source_uq` partial | unique btree | Idempotent source deadline creation. |
| `deadlines` | `deadlines_user_status_due_idx(user_id, status, due_at)` | btree | Dashboard open-deadline query with status filter. (If redundant with `user_due_idx` at demo scale, keep only `user_status_due_idx`; implementation may collapse.) |
| `personas` | `personas_pkey(id)` | PK btree | Persona selection. |
| `persona_skills` | `persona_skills_pkey(persona_id, skill_id)` | PK btree | Team coverage computation: skills per persona. |
| `persona_skills` | `persona_skills_skill_id_idx(skill_id)` | btree | Reverse "which personas cover skill X" (team gap fill). |
| `assistant_request_cache` | `assistant_cache_user_hash_uq(user_id, question_hash)` | unique btree | Cache hit lookup (P5): exact normalized question per user. |
| `assistant_request_cache` | `assistant_cache_expires_idx(expires_at)` | btree | Opportunistic expired-row cleanup on read/write path. |

**Explicitly not indexed (demo scale, no query):** `events.title` full-text, `users.created_at`, JSON blobs (none), `deadlines.title`. Add only with a named query.

## 6. Seed data plan (deterministic, non-PII, demo-safe)

Seed is idempotent (`INSERT ... ON CONFLICT DO NOTHING/UPDATE` by natural key) and safe to run repeatedly (`python -m app.seed` or `psql -f`). All people are synthetic; all content labelled sample.

### 6.1 Seed identities (synthetic)

| Fixture | Email (synthetic) | Role | Purpose |
| --- | --- | --- | --- |
| Aarav Mehta | `aarav.demo@campus.example.edu` | demo student | Main demo persona (AC fixtures). Preloaded skills: Python, SQL, Data Analysis, Communication; interests: internships, hackathons, ai. Has deadlines across 4 types. |
| Noor Khan | `noor.demo@campus.example.edu` | demo student | Cross-user grounding isolation (AC-C3-07). Disjoint deadlines/opportunities. |
| Coverall Singh | `coverall.demo@campus.example.edu` | demo student | Team coverage-complete case (AC-C4-06); has all required skills for scripted competition. |
| fresh_qa | created by QA test run | test user | Not seeded; created during AC-C0-01. |

Seed password is set from `SEED_DEMO_PASSWORD` env var (default documented in `.env.example` only, e.g. `DemoPass!123` for local dev). Password hashes generated at seed time; no plaintext stored in repo.

### 6.2 Canonical skills (>=12)

Minimum set (12+): `Python`, `SQL`, `Data Analysis`, `Communication`, `Flutter`, `React`, `JavaScript`, `UI Design`, `Machine Learning`, `FastAPI`, `Git`, `Public Speaking`, `Node.js` (optional extra), `Docker` (optional).  
Aliases: `reactjs`/`react.js` -> `React`; `js` -> `JavaScript`; `py` -> `Python`; `ui/ux` -> `UI Design`; `ml` -> `Machine Learning`.

### 6.3 Catalogue (>=12 items total, events+opportunities)

At least 6 events + 6 opportunities (total >=12). All `is_sample=true`. Must include all 4 opportunity kinds: internship, competition, scholarship, project.

**P1 "Flutter-only-win" requirement (critical):** include >=2 ranked items (across events/opportunities) that are **not** top-1 for Aarav before Flutter but become top-1 (or move into top-3 with visible score delta >=1.0 and Flutter named in reasons) after adding Flutter. Implementation rule:
- `E-FLUTTER-HACK`: "Campus Flutter Buildathon" (hackathon, requires Flutter + Git). No Flutter in Aarav's initial profile => lower skill_match; after Flutter add => skill_match jumps.
- `O-FLUTTER-INTERNSHIP`: "Flutter Mobile Intern" (internship, requires Flutter + UI Design). Same property.
- Both have `deadline_at/registration_deadline` near enough to be visible but not expired in demo window; seed script should set relative dates from `SEED_REFERENCE_NOW` (default fixed UTC date, e.g. `2026-12-11T00:00:00Z`) for determinism, or use fixed future dates in the demo month. **Command uses fixed reference date to be deterministic.**

A seed assertion script/check (for QA/backend) must confirm: for Aarav without Flutter, rank > 1 for these two; with Flutter, rank == 1 on their respective surfaces (or top-3 delta rule satisfied). This is documented in seed manifest.

### 6.4 Deadlines (>=5 for Aarav, all 4 types)

Aarav seeded deadlines (examples, fixed dates relative to seed reference):
- `Assignment: DBMS ER Diagram` — type `assignment`, due in 2 days.
- `Exam: Operating Systems Midterm` — type `exam`, due in 3 days (Thursday exam used by assistant prompt per AC-C3-06).
- `Application: Summer Internship Form` — type `application`, due in 5 days.
- `Registration: AI Workshop Seat` — type `registration`, due in 1 day.
- `Exam: Networks Quiz` — type `exam`, due in 10 days (used for P10 reorder test).

Noor gets disjoint deadlines/titles (e.g. `Exam: Calculus`, `Assignment: Physics Lab`) so AC-C3-07 cross-user isolation is testable.

### 6.5 Personas (>=8) and skill coverage (>=12)

8 synthetic personas with distinct skill mixes, e.g. Priya (React, UI Design), Rohan (Node.js, FastAPI), Sana (Flutter, UI Design), Dev (Machine Learning, Python), Meera (Public Speaking, Communication), Kabir (Git, Docker, SQL), Isha (JavaScript, React), Arjun (Data Analysis, SQL). 
- No real names/emails/phones; first names only, synthetic.
- Total distinct canonical skills across personas >=12.
- Team-formation target (scripted competition) requires e.g. `Flutter, UI Design, FastAPI, Git` — Aarav lacks Flutter/UI Design initially; suggestions should include Sana/Priya/Rohan-like personas and name missing skills.

### 6.6 Registrations / tracked rows

Aarav has >=1 prior registration (seeded) to satisfy fixture. Seed also creates the corresponding deadline row for that registration (same source_type/source_id) to keep data consistent.

### 6.7 Seed files (implementation deliverables for backend/database lane)

```text
docs/database/migrations/001_initial_schema.sql   # DDL (this spec)
docs/database/migrations/002_seed_demo.sql         # optional SQL seed (or python seed preferred)
docs/database/seed/seed_manifest.md                # human-readable manifest + P1 assertion
```

Python seed (`apps/api/app/seed.py`) is preferred for bcrypt hashing and relative-date control; SQL seed may be used for catalogue/reference rows only (no plaintext passwords).

## 7. Migration plan and order

**Strategy:** forward-only, versioned, idempotent where practical. No edits to applied migrations. Use Alembic in `apps/api` (recommended) or plain SQL files applied in order.

| Order | Migration | Purpose | Idempotent note |
| --- | --- | --- | --- |
| 001 | `001_initial_schema` | Create extensions (pgcrypto if needed), tables, checks, FKs, indexes | `CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS` where safe; prefer Alembic-managed non-IF-NOT-EXISTS for clarity. |
| 002 | `002_seed_reference_data` | Upsert canonical skills, aliases, personas, catalogue events/opportunities/required skills | Upsert by natural unique key (`normalized_name`, fixed UUID/slug). |
| 003 | `003_seed_demo_users` | Upsert demo users/profiles/user_skills/interests/deadlines/registrations | Upsert by email/source unique keys; hashes generated at runtime. May be run as app seed command, not pure SQL. |

**Migration rules:**
- One concern per migration; never mix destructive change with seed.
- Backward-compatible for demo: additive columns nullable/defaulted.
- Rollback: for Neon demo, restore by re-creating DB/branch or re-running seed on fresh DB; formal down migrations optional but Alembic `downgrade` may be provided.
- Pre-deploy check: `alembic upgrade head` on empty DB and on existing DB.
- Naming: `YYYYMMDD_HHMM_<slug>.py` (Alembic) or `00N_slug.sql` (SQL).

## 8. Data retention, privacy, and deletion

| Area | Rule |
| --- | --- |
| PII stored | **Demo only:** name + email + password hash for user accounts. No real student records, no phone numbers, no addresses, no government IDs, no payment data. Seed/demo personas use synthetic names and `@campus.example.edu` emails. |
| Assistant data | `question_text` and `response_json` may contain only synthetic demo context. No real PII sent to Groq (ARCHITECTURE §5). Cache TTL 30 minutes max; clearable. |
| Secrets | Never stored in DB. API keys/JWT secret live in env vars only. Passwords bcrypt-hashed. |
| Retention (demo) | Demo DB may be reset at any time. User accounts/deadlines/registrations retained until DB reset or user deletion. Assistant cache expires after 30 min (or on session clear). Logs (app-level, not DB) retained per host defaults; no PII in logs. |
| Deletion path | User deletion: `DELETE FROM users WHERE id=$1` cascades to profiles, user_skills, user_interests, registrations, deadlines, assistant_request_cache. Catalogue/persona rows are shared sample content; not user-owned. For "forget me" demo: delete user row. |
| Backup | Neon automatic snapshots/point-in-time per plan (free tier limited) — acceptable for demo. Pre-demo backup = seed script can recreate baseline in <=5 min (AC-G-07). No manual DB backup required beyond Neon defaults. |
| Export | Not required for MVP. DEFERRED. |
| Access control | DB credentials server-side only (`DATABASE_URL` in Render env). No direct browser DB access. App enforces row ownership by `user_id` from JWT. |
| Data minimization | Only fields needed for scoring/grounding are stored. No raw LLM prompts/responses beyond optional short-lived cache. |

## 9. Demo-critical query patterns & expected latency

All on Neon Postgres, demo scale (<200 catalogue rows, <50 users). Expected warm latency < 50 ms per query; endpoint p95 < 1.5s budget is dominated by app/LLM, not DB.

| Query pattern | SQL shape (representative) | Index used | Expected |
| --- | --- | --- | --- |
| Login | `SELECT id,password_hash,name FROM users WHERE lower(email)=lower($1)` | `users_email_lc_uq` | <5 ms |
| Current profile | `SELECT u.*, p.* FROM users u JOIN profiles p ON p.user_id=u.id WHERE u.id=$1` + skills/interests | PKs | <10 ms |
| Dashboard deadlines | `SELECT * FROM deadlines WHERE user_id=$1 AND status='open' ORDER BY due_at ASC` | `deadlines_user_status_due_idx` | <10 ms |
| Ranked events | `SELECT e.*, array_agg(s.canonical_name) AS required_skills FROM events e LEFT JOIN event_required_skills ers ON ... LEFT JOIN skills s ... GROUP BY e.id` | PK/FK indexes | <20 ms (<=100 rows) |
| Ranked opportunities | same shape | PK/FK indexes | <20 ms |
| User skills for scoring | `SELECT s.id,s.canonical_name FROM user_skills us JOIN skills s ON s.id=us.skill_id WHERE us.user_id=$1` | `user_skills_pkey` | <5 ms |
| Register/track idempotent | `INSERT INTO registrations(...) VALUES(...) ON CONFLICT (user_id,source_type,source_id) DO NOTHING RETURNING` | `registrations_user_source_uq` | <10 ms |
| Create source deadline (tx with reg) | `INSERT INTO deadlines(...) ON CONFLICT (user_id,source_type,source_id) WHERE ... DO NOTHING RETURNING` | partial unique | <10 ms |
| Team suggestions | `SELECT p.id,p.name,s.canonical_name FROM personas p JOIN persona_skills ps ... JOIN skills s ...` + target event required skills | persona/skill indexes | <20 ms |
| Assistant context fetch | bounded selects: user deadlines (limit 20), top events/opps (limit 20), profile skills | indexes above | <30 ms total |
| Assistant cache hit | `SELECT response_json FROM assistant_request_cache WHERE user_id=$1 AND question_hash=$2 AND expires_at>now()` | `assistant_cache_user_hash_uq` | <5 ms |

**N+1 avoidance:** ranked endpoints fetch catalogue + required skills via join/aggregation or two bounded queries (`WHERE event_id = ANY($1)`) — never one query per card. Dashboard uses at most 4-6 bounded queries total.

## 10. Commands (copy-pasteable)

These commands assume the planned layout from `ARCHITECTURE.md` (`apps/api`). They are the intended operator commands; run them after backend scaffold exists.

### 10.1 Provision (Neon)

```powershell
# 1) Create Neon Postgres project/database in Neon console (free tier).
# 2) Copy connection string (psql) and set sslmode=require.
# 3) Set env var locally (do not commit):
$env:DATABASE_URL="postgresql+psycopg://<user>:<password>@<neon-host>/<db>?sslmode=require"
```

### 10.2 Local DB (fallback option for dev)

```powershell
# Optional local Postgres for offline dev
docker run --name sca-postgres -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=sca -p 5432:5432 -d postgres:16
$env:DATABASE_URL="postgresql+psycopg://postgres:postgres@localhost:5432/sca"
```

### 10.3 Create / migrate (Alembic, preferred)

```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Apply migrations to head (creates schema)
alembic upgrade head

# Verify current revision
alembic current

# Generate a NEW migration after model change (never edit applied migration)
alembic revision --autogenerate -m "describe_change"
alembic upgrade head
```

### 10.4 Create / migrate (plain SQL fallback)

```powershell
# From repo root, with psql installed and DATABASE_URL set to a psql-compatible URL
$env:PG_URL="postgresql://<user>:<password>@<neon-host>/<db>?sslmode=require"
psql $env:PG_URL -f docs/database/migrations/001_initial_schema.sql
# Seed reference/demo data via app command (preferred, hashes passwords):
cd apps/api; .\.venv\Scripts\Activate.ps1; python -m app.seed
```

### 10.5 Seed (idempotent)

```powershell
cd apps/api
.\.venv\Scripts\Activate.ps1
$env:DATABASE_URL="postgresql+psycopg://..."   # Neon or local
$env:SEED_DEMO_PASSWORD="DemoPass!123"          # local/demo only; set real secret in Render
python -m app.seed

# Expected: upserts skills, aliases, personas, events, opportunities, demo users/profiles/deadlines/registrations.
# Safe to run multiple times (idempotent upserts).
```

### 10.6 Reset demo data (safe local/dev only)

```powershell
# DESTRUCTIVE (local/dev only). Never run against shared/prod without explicit approval.
cd apps/api
.\.venv\Scripts\Activate.ps1
python -m app.seed --reset-demo   # planned flag: clears demo-user-owned rows and reseeds
# Fallback manual reset (local only):
# psql $env:PG_URL -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
# alembic upgrade head
# python -m app.seed
```

### 10.7 Verify schema (dry-run / inspection)

```powershell
# Verify tables exist
psql $env:PG_URL -c "\dt"

# Verify key constraints/indexes
psql $env:PG_URL -c "\d users"
psql $env:PG_URL -c "\d deadlines"
psql $env:PG_URL -c "SELECT conname, contype FROM pg_constraint WHERE conrelid = 'registrations'::regclass;"

# Verify seed counts (after seed)
psql $env:PG_URL -c "SELECT 'users' t,count(*) FROM users UNION ALL SELECT 'skills',count(*) FROM skills UNION ALL SELECT 'events',count(*) FROM events UNION ALL SELECT 'opportunities',count(*) FROM opportunities UNION ALL SELECT 'personas',count(*) FROM personas UNION ALL SELECT 'deadlines',count(*) FROM deadlines;"
```

## 11. Review notes / risks

- **Polymorphic source refs** (`registrations/deadlines.source_type+source_id`) have no DB FK to two parent tables; service layer must validate source exists in the same transaction. Accepted for MVP simplicity.
- **`load` component** (AC §2.5): defined as count of user's open deadline items at read time (`SELECT COUNT(*) FROM deadlines WHERE user_id=$1 AND status='open'`). No extra table needed; if product removes `load` from label, set to 0 in response (no schema change).
- **Assistant cache table** is optional; in-memory cache satisfies MVP. Table included so persistence/cache evidence is possible without schema churn.
- **No cron/scheduler tables** by design (D-002).
- **SQLite fallback** is dev-only; CHECK/array/JSONB differences require backend dialect handling. Production target is Neon Postgres.
- **Applied migrations are immutable.** Any post-apply fix = new migration.

## 12. Verification checklist (this deliverable)

- [x] Every MVP capability (C0-C4) has supporting entities: auth/users/profiles/skills, events/opportunities + required skills, registrations, deadlines, personas/persona_skills, assistant cache.
- [x] Every table has a primary key and explicit constraints/nullability/defaults.
- [x] Every relationship has explicit delete behaviour (CASCADE/RESTRICT/service-managed for polymorphic).
- [x] Every index maps to a named query pattern (no speculative indexes).
- [x] Migrations are forward-only, ordered, idempotent where practical; commands are copy-pasteable.
- [x] Seed data is deterministic, synthetic, no real PII, includes Flutter rerank proof items and required fixture coverage.
- [x] P1 demo supported: `user_skills` insert + ranked queries over `event/opportunity_required_skills` enable visible rerank after profile edit.
- [x] Urgency is computed on read (no stored urgency column), `computed_at` returned by API layer.
- [x] Privacy/retention/deletion rules cover user PII and assistant cache.
- [x] Schema supports demo-critical API responses without N+1 (bounded joins/ANY queries). 

## 13. Dry-run review (evidence)

- Reviewed against ARCHITECTURE.md §8 data model: all named entities present (`users, profiles, skills/user_skills, events/opportunities + required skills, registrations, deadlines, personas/persona_skills`) plus small support tables (`user_interests`, `skill_aliases`, `assistant_request_cache`).
- Reviewed against ACCEPTANCE.md fixtures: Aarav/Noor/coverall/fresh_qa supported; >=12 skills, >=8 personas, >=12 catalogue items, >=2 Flutter-only wins, 4 deadline types, 4 opportunity kinds, idempotent registration/track, 4/4 persistence.
- Reviewed against D-002: Neon Postgres, no cron, no stored urgency, one scoring spine reads DB rows, synthetic data only.
- Commands not executed in this task (no app scaffold/DB credentials in workspace); SQL/migration order reviewed for consistency. Implementation lane should run `alembic upgrade head` and `python -m app.seed` on first scaffold.