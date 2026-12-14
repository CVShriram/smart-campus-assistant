<!-- HACKFORGE:WORKFLOW -->
# HACKFORGE project instructions

This project is run by the HACKFORGE orchestrator (`hackforge`).

- Problem: College students struggle with scattered academic schedules, opportunities, collaboration and campus updates across WhatsApp/email/websites/notice boards. Build an AI-powered Smart Campus Assistant (web or mobile) as a single intelligent platform. MVP must include: (1) AI Student Assistant for natural-language Q&A about academics/events/deadlines/opportunities with personalized responses based on student info; (2) Smart Event Discovery with recommendations based on interests/skills and event registration; (3) Team Formation AI that recommends teammates by complementary skills and identifies missing skills; (4) Smart Deadline Manager tracking assignments/exams/applications/registrations with reminders and urgency prioritization; (5) Opportunity Matching for internships/competitions/scholarships/projects matched to skills/interests. Tech: React/React Native, FastAPI/Node.js, PostgreSQL, LLM API, JWT, Vercel+Render. Constraints: 24h hackathon, working MVP (not just UI), no hardcoded recommendations, at least one AI feature genuinely works, data persists in DB, users can register and use app, must deploy. Deliverables: working app, GitHub repo, 3-min demo.
- Read `PROJECT_STATE.md`, `PROJECT_BRIEF.md` and the relevant design document before editing.
- Never edit a file outside your task's declared write scope.
- Claim work before editing: `hackforge claim <task> --agent <agent-id>`.
- Finish with evidence: `hackforge complete <task> --agent <agent-id> --evidence "<real result>"`.
- Report failures with `hackforge fail <task> --agent <agent-id> --reason "<observed error>"`.
- Never claim tests passed without pasting real command output into `TEST_REPORT.md`.
- Update `PROJECT_STATE.md` and `ROADMAP.md` after each milestone.
- Ask before deployment to production, publishing, force-pushing, or deleting data.
