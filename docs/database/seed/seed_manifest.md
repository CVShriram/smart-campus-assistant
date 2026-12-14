# Seed Manifest — Smart Campus Assistant

> Owner: database-engineer (Task 4.2)  
> Purpose: deterministic, non-PII seed data that supports all demo-critical acceptance checks (G2-G5, P1-P10, C0-C4).

## Rules
- All data is synthetic. No real names tied to real students, no real emails/phones, no secrets.
- Idempotent upserts by natural keys (email, normalized skill name, fixed catalogue slugs/UUIDs).
- Seed password comes from `SEED_DEMO_PASSWORD` env var; never committed.
- Fixed reference time for deterministic relative deadlines: `SEED_REFERENCE_NOW=2026-12-11T00:00:00Z` (configurable).

## Demo users (synthetic)

| Key | Name | Email | Skills (initial) | Interests | Notes |
|---|---|---|---|---|---|
| aarav | Aarav Mehta | aarav.demo@campus.example.edu | Python, SQL, Data Analysis, Communication | internships, hackathons, ai | Main demo persona; **no Flutter initially** (P1). Has >=5 deadlines across 4 types + 1 prior registration. |
| noor | Noor Khan | noor.demo@campus.example.edu | JavaScript, React, UI Design | design, web-dev | Disjoint rows for cross-user isolation (AC-C3-07). |
| coverall | Coverall Singh | coverall.demo@campus.example.edu | Flutter, UI Design, FastAPI, Git, Python, SQL, React, Communication | hackathons, mobile-dev | Covers scripted competition required skills (AC-C4-06). |
| fresh_qa | (created by test) | unique per run | none | none | Not seeded. |

## Canonical skills (>=12) + aliases

Skills: Python, SQL, Data Analysis, Communication, Flutter, React, JavaScript, UI Design, Machine Learning, FastAPI, Git, Public Speaking, Node.js, Docker (14).

Aliases (normalized -> canonical): `reactjs`->React, `react.js`->React, `js`->JavaScript, `py`->Python, `uiux`/`ui-ux`->UI Design, `ml`->Machine Learning, `nodejs`->Node.js.

## Catalogue (>=12 total, all `is_sample=true`)

### Events (>=6)
| Slug | Title | Type | Required skills | Tags | P1 role |
|---|---|---|---|---|---|
| evt-flutter-buildathon | Campus Flutter Buildathon | hackathon | Flutter, Git | mobile-dev,hackathons | **Flutter-only win #1** (event) |
| evt-ai-ml-workshop | AI/ML Workshop | workshop | Python, Machine Learning | ai,ml | relevant to Aarav |
| evt-web-react-sprint | React Frontend Sprint | workshop | React, JavaScript | web-dev | |
| evt-data-career-seminar | Data Careers Seminar | seminar | SQL, Communication | internships,data | |
| evt-hacknight | Campus HackNight | hackathon | Git, Python | hackathons | |
| evt-design-jam | UI Design Jam | club | UI Design | design | |

### Opportunities (>=6, covers 4 kinds)
| Slug | Title | Kind | Required skills | Tags | P1 role |
|---|---|---|---|---|---|
| opp-flutter-intern | Flutter Mobile Intern | internship | Flutter, UI Design | mobile-dev,internships | **Flutter-only win #2** (opportunity) |
| opp-backend-intern | Backend Python Intern | internship | Python, FastAPI, SQL | internships,backend | |
| opp-ml-scholarship | AI Research Scholarship | scholarship | Python, Machine Learning | ai,scholarships | |
| opp-campus-app-project | Campus App Project | project | React, Node.js, Git | projects,web-dev | |
| opp-product-design-competition | Product Design Challenge | competition | UI Design, Communication | design,competitions | scripted team target |
| opp-data-analytics-intern | Data Analytics Intern | internship | SQL, Data Analysis | internships,data | |

## P1 rerank proof (deterministic)

Persona: Aarav (initial skills exclude Flutter).

| Item | Without Flutter | With Flutter (after `POST /api/me/skills {skill:"Flutter"}`) | Why |
|---|---:|---:|---|
| evt-flutter-buildathon | rank > 1 (skill_match 0 for Flutter req) | top-1/top-3 with delta >=1.0; reason names Flutter | only required skill added is Flutter + existing Git gives full match |
| opp-flutter-intern | rank > 1 | top-1/top-3 with delta >=1.0; reason names Flutter | Flutter skill_match increases from 0 to max component |

Seed assertion (backend/QA): compute ranking for Aarav before and after inserting `user_skills(Aarav, Flutter)`; assert both items improve as above.

## Aarav deadlines (>=5, all 4 types)

| Title | Type | Due (relative to SEED_REFERENCE_NOW) | Source |
|---|---|---:|---|
| Assignment: DBMS ER Diagram | assignment | +2 days 17:00Z | seed/manual |
| Exam: Operating Systems Midterm | exam | +3 days 13:30Z | seed (used by AC-C3-06) |
| Application: Summer Internship Form | application | +5 days 23:59Z | seed |
| Registration: AI Workshop Seat | registration | +1 day 18:00Z | seeded prior registration |
| Exam: Networks Quiz | exam | +10 days 09:00Z | seed (P10 reorder test) |

Aarav prior registration: registered for `evt-ai-ml-workshop` (creates matching registration + deadline row).

## Noor deadlines (disjoint, for AC-C3-07)
- Exam: Calculus II (+4 days)
- Assignment: Physics Lab Report (+2 days)
- Application: Research Fellowship (+7 days)

## Personas (>=8 synthetic)

| Name | Skills | Notes |
|---|---|---|
| Priya Nair | React, UI Design, JavaScript | frontend/design |
| Rohan Das | Node.js, FastAPI, Git | backend |
| Sana Iqbal | Flutter, UI Design, Git | mobile (gap-filler after edit scenarios) |
| Dev Kapoor | Machine Learning, Python, SQL | ML/data |
| Meera Joshi | Public Speaking, Communication, Data Analysis | soft skills |
| Kabir Sen | Git, Docker, SQL, Python | infra/data |
| Isha Verma | JavaScript, React, Node.js | web |
| Arjun Patel | Data Analysis, SQL, Python | analytics |

No real identities. `is_sample=true`.

## Team formation scripted case
Target: `opp-product-design-competition` (requires UI Design, Communication). Aarav initially has Communication but lacks UI Design. Suggested peers should include Priya/Meera with `missing_skills` naming remaining gaps honestly. For `coverall`, missing_skills must be empty (AC-C4-06). 

## Seed acceptance checks (QA/backend)
- Counts: users>=3 seeded, skills>=12, personas>=8, events>=6, opportunities>=6 (total >=12), Aarav deadlines>=5 covering 4 types.
- P1: two Flutter-only-win items move up after Flutter added.
- Idempotency: running seed twice does not duplicate rows (unique keys).
- Privacy: grep seed files for real-looking PII patterns; only `@campus.example.edu` emails.