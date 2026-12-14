from __future__ import annotations
import os, uuid
from datetime import datetime, timedelta, timezone
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from .config import get_settings
from .db import get_engine
from .auth import hash_password
from . import models

# Deterministic IDs (stable for demos/tests)
def _u(n: int) -> uuid.UUID:
    return uuid.UUID(f"00000000-0000-4000-8000-{n:012d}")

SKILL_IDS = {
    "Python": _u(101), "SQL": _u(102), "Data Analysis": _u(103), "Communication": _u(104),
    "Flutter": _u(105), "React": _u(106), "JavaScript": _u(107), "UI Design": _u(108),
    "Machine Learning": _u(109), "FastAPI": _u(110), "Git": _u(111), "Public Speaking": _u(112),
    "Node.js": _u(113), "Docker": _u(114),
}
SKILL_CATEGORIES = {
    "Python":"backend","SQL":"data","Data Analysis":"data","Communication":"soft","Flutter":"frontend","React":"frontend",
    "JavaScript":"frontend","UI Design":"design","Machine Learning":"data","FastAPI":"backend","Git":"tools","Public Speaking":"soft",
    "Node.js":"backend","Docker":"tools"
}
ALIASES = {
    "reactjs":"React","react.js":"React","js":"JavaScript","py":"Python","uiux":"UI Design","ui-ux":"UI Design","ml":"Machine Learning","nodejs":"Node.js"
}

PERSONAS = [
    {"id":_u(201),"name":"Priya Nair","summary":"Frontend and design enthusiast.","year":3,"department":"CSE","skills":["React","UI Design","JavaScript"]},
    {"id":_u(202),"name":"Rohan Das","summary":"Backend builder.","year":4,"department":"CSE","skills":["Node.js","FastAPI","Git"]},
    {"id":_u(203),"name":"Sana Iqbal","summary":"Mobile dev who loves clean UI.","year":3,"department":"IT","skills":["Flutter","UI Design","Git"]},
    {"id":_u(204),"name":"Dev Kapoor","summary":"ML and data tinkerer.","year":4,"department":"CSE","skills":["Machine Learning","Python","SQL"]},
    {"id":_u(205),"name":"Meera Joshi","summary":"Confident presenter and analyst.","year":2,"department":"ECE","skills":["Public Speaking","Communication","Data Analysis"]},
    {"id":_u(206),"name":"Kabir Sen","summary":"Infra and data pragmatist.","year":4,"department":"CSE","skills":["Git","Docker","SQL","Python"]},
    {"id":_u(207),"name":"Isha Verma","summary":"Full-stack web developer.","year":3,"department":"IT","skills":["JavaScript","React","Node.js"]},
    {"id":_u(208),"name":"Arjun Patel","summary":"Analytics focused.","year":2,"department":"CSE","skills":["Data Analysis","SQL","Python"]},
]

EVENTS = [
    {"id":_u(301),"title":"Campus Flutter Buildathon","event_type":"hackathon","description":"48-hour mobile build sprint. Sample content.","location":"Innovation Lab","starts_offset_days":8,"ends_offset_days":10,"reg_deadline_offset_days":4,"organizer":"Mobile Dev Club","tags":["hackathons","mobile-dev"],"skills":["Flutter","Git"]},
    {"id":_u(302),"title":"AI/ML Workshop","event_type":"workshop","description":"Hands-on intro workshop. Sample content.","location":"Auditorium A","starts_offset_days":7,"ends_offset_days":7,"reg_deadline_offset_days":6,"organizer":"AI Club","tags":["ai","ml"],"skills":["Machine Learning","Python"]},
    {"id":_u(303),"title":"React Frontend Sprint","event_type":"workshop","description":"Build a React UI in a day. Sample content.","location":"Lab 2","starts_offset_days":9,"ends_offset_days":9,"reg_deadline_offset_days":7,"organizer":"Web Club","tags":["web-dev","frontend"],"skills":["React","JavaScript"]},
    {"id":_u(304),"title":"Data Careers Seminar","event_type":"seminar","description":"Careers in data. Sample content.","location":"Seminar Hall","starts_offset_days":5,"ends_offset_days":5,"reg_deadline_offset_days":3,"organizer":"Placement Cell","tags":["internships","data"],"skills":["SQL","Communication"]},
    {"id":_u(305),"title":"Campus HackNight","event_type":"hackathon","description":"Overnight hack session. Sample content.","location":"Main Hall","starts_offset_days":12,"ends_offset_days":13,"reg_deadline_offset_days":9,"organizer":"CS Club","tags":["hackathons"],"skills":["Git","Python"]},
    {"id":_u(306),"title":"UI Design Jam","event_type":"club","description":"Design jam for campus apps. Sample content.","location":"Design Studio","starts_offset_days":6,"ends_offset_days":6,"reg_deadline_offset_days":4,"organizer":"Design Club","tags":["design"],"skills":["UI Design"]},
]

OPPORTUNITIES = [
    {"id":_u(401),"title":"Flutter Mobile Intern","kind":"internship","description":"Sample internship for a mobile team.","organization":"Campus Labs (sample)","deadline_offset_days":9,"url":"https://example.invalid/opp-flutter-intern","tags":["internships","mobile-dev"],"skills":["Flutter","UI Design"]},
    {"id":_u(402),"title":"Backend Python Intern","kind":"internship","description":"Sample backend internship.","organization":"Campus Labs (sample)","deadline_offset_days":7,"url":"https://example.invalid/opp-backend-intern","tags":["internships","backend"],"skills":["FastAPI","Python","SQL"]},
    {"id":_u(403),"title":"AI Research Scholarship","kind":"scholarship","description":"Sample scholarship.","organization":"University Research Office (sample)","deadline_offset_days":14,"url":"https://example.invalid/opp-ml-scholarship","tags":["ai","scholarships"],"skills":["Python","Machine Learning"]},
    {"id":_u(404),"title":"Campus App Project","kind":"project","description":"Sample project opportunity.","organization":"CS Department (sample)","deadline_offset_days":11,"url":"https://example.invalid/opp-campus-app-project","tags":["projects","web-dev"],"skills":["React","Node.js","Git"]},
    {"id":_u(405),"title":"Product Design Challenge","kind":"competition","description":"Sample design competition.","organization":"Innovation Cell (sample)","deadline_offset_days":8,"url":"https://example.invalid/opp-product-design-competition","tags":["design","competitions"],"skills":["UI Design","Communication"]},
    {"id":_u(406),"title":"Data Analytics Intern","kind":"internship","description":"Sample data internship.","organization":"Campus Labs (sample)","deadline_offset_days":10,"url":"https://example.invalid/opp-data-analytics-intern","tags":["internships","data"],"skills":["SQL","Data Analysis"]},
]

USERS = [
    {"id":_u(501),"name":"Aarav Mehta","email":"aarav.demo@campus.example.edu","is_demo":True,"year":3,"department":"CSE",
     "skills":["Python","SQL","Data Analysis","Communication"], "interests":["internships","hackathons","ai"]},
    {"id":_u(502),"name":"Noor Khan","email":"noor.demo@campus.example.edu","is_demo":True,"year":2,"department":"IT",
     "skills":["JavaScript","React","UI Design"], "interests":["design","web-dev"]},
    {"id":_u(503),"name":"Coverall Singh","email":"coverall.demo@campus.example.edu","is_demo":True,"year":4,"department":"CSE",
     "skills":["Flutter","UI Design","FastAPI","Git","Python","SQL","React","Communication"], "interests":["hackathons","mobile-dev"]},
]

# Aarav deadlines (5, all 4 types). reference from SEED_REFERENCE_NOW
AARAV_DEADLINES = [
    # Manually created deadlines have no external source; the schema's
    # deadlines_source_pair_chk requires source_type and source_id to be both
    # present or both NULL, so these use source_type=None (is_sample marks them).
    {"id":_u(601),"title":"Assignment: DBMS ER Diagram","type":"assignment","due_days":2,"due_hour":17,"source_type":None,"source_id":None,"status":"open"},
    {"id":_u(602),"title":"Exam: Operating Systems Midterm","type":"exam","due_days":3,"due_hour":13,"due_min":30,"source_type":None,"source_id":None,"status":"open"},
    {"id":_u(603),"title":"Application: Summer Internship Form","type":"application","due_days":5,"due_hour":23,"due_min":59,"source_type":None,"source_id":None,"status":"open"},
    {"id":_u(604),"title":"Registration: AI Workshop Seat","type":"registration","due_days":1,"due_hour":18,"source_type":"event","source_id":_u(302),"status":"open"},
    {"id":_u(605),"title":"Exam: Networks Quiz","type":"exam","due_days":10,"due_hour":9,"source_type":None,"source_id":None,"status":"open"},
]

NOOR_DEADLINES = [
    {"id":_u(701),"title":"Exam: Calculus II","type":"exam","due_days":4,"due_hour":10,"source_type":None,"source_id":None,"status":"open"},
    {"id":_u(702),"title":"Assignment: Physics Lab Report","type":"assignment","due_days":2,"due_hour":16,"source_type":None,"source_id":None,"status":"open"},
    {"id":_u(703),"title":"Application: Research Fellowship","type":"application","due_days":7,"due_hour":23,"due_min":59,"source_type":None,"source_id":None,"status":"open"},
]

# Aarav prior registration to AI/ML Workshop
AARAV_REGISTRATIONS = [
    {"id":_u(801),"source_type":"event","source_id":_u(302),"status":"registered"},
]


def _ref_now(settings) -> datetime:
    raw = settings.seed_reference_now
    try:
        dt = datetime.fromisoformat(raw.replace('Z','+00:00'))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return datetime(2026, 12, 11, 9, 0, 0, tzinfo=timezone.utc)


def _dt(ref: datetime, days: int, hour: int = 9, minute: int = 0) -> datetime:
    base = (ref.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=days))
    return base.replace(hour=hour, minute=minute, tzinfo=timezone.utc)


def ensure_schema(engine):
    # apply migration SQL if tables missing
    with engine.connect() as conn:
        exists = conn.execute(text("SELECT to_regclass('public.users')")).scalar()
    if exists:
        return False
    sql_path = os.path.join(os.path.dirname(__file__), '..', '..', 'docs', 'database', 'migrations', '001_initial_schema.sql')
    sql_path = os.path.abspath(sql_path)
    if not os.path.exists(sql_path):
        raise RuntimeError(f"Schema missing and migration file not found at {sql_path}. Apply docs/database/migrations/001_initial_schema.sql manually.")
    sql = open(sql_path, 'r', encoding='utf-8').read()
    # execute as a single script
    with engine.begin() as conn:
        conn.exec_driver_sql(sql)
    return True


def upsert_skill(db: Session, name: str):
    sid = SKILL_IDS[name]
    norm = name.lower()
    existing = db.get(models.Skill, sid)
    if existing:
        existing.canonical_name = name
        existing.normalized_name = norm
        existing.category = SKILL_CATEGORIES.get(name)
        existing.is_sample = True
        return existing
    s = models.Skill(id=sid, canonical_name=name, normalized_name=norm, category=SKILL_CATEGORIES.get(name), is_sample=True)
    db.add(s)
    return s


def seed():
    settings = get_settings()
    # SEC-11: never create demo users with the well-known default password in production.
    if settings.is_production and os.getenv("SEED_DEMO_PASSWORD", "").strip() == "":
        raise SystemExit(
            "Refusing to seed demo users in production without an explicit SEED_DEMO_PASSWORD."
        )
    engine = get_engine()
    created_schema = ensure_schema(engine)
    ref = _ref_now(settings)
    password_hash = hash_password(settings.seed_demo_password)

    with Session(engine, future=True) as db:
        # skills
        for name in SKILL_IDS:
            upsert_skill(db, name)
        db.flush()
        # aliases
        for alias, canonical in ALIASES.items():
            skill = db.get(models.Skill, SKILL_IDS[canonical])
            if not skill:
                continue
            existing = db.get(models.SkillAlias, alias)
            if existing:
                existing.skill_id = skill.id
            else:
                db.add(models.SkillAlias(alias_normalized=alias, skill_id=skill.id))
        db.flush()

        # personas
        for p in PERSONAS:
            persona = db.get(models.Persona, p["id"])
            if not persona:
                persona = models.Persona(id=p["id"], name=p["name"], summary=p["summary"], year=p["year"], department=p["department"], is_sample=True)
                db.add(persona)
                db.flush()
            else:
                persona.name=p["name"]; persona.summary=p["summary"]; persona.year=p["year"]; persona.department=p["department"]; persona.is_sample=True
            # replace skills
            db.query(models.PersonaSkill).filter(models.PersonaSkill.persona_id==persona.id).delete()
            for sname in p["skills"]:
                db.add(models.PersonaSkill(persona_id=persona.id, skill_id=SKILL_IDS[sname]))
        db.flush()

        # events
        for e in EVENTS:
            ev = db.get(models.Event, e["id"])
            fields = dict(
                title=e["title"], event_type=e["event_type"], description=e["description"], location=e["location"],
                starts_at=_dt(ref, e["starts_offset_days"], 9, 0),
                ends_at=_dt(ref, e["ends_offset_days"], 18, 0),
                registration_deadline=_dt(ref, e["reg_deadline_offset_days"], 23, 59),
                organizer=e["organizer"], tags=e["tags"], is_sample=True,
            )
            if not ev:
                ev = models.Event(id=e["id"], **fields)
                db.add(ev); db.flush()
            else:
                for k,v in fields.items(): setattr(ev,k,v)
            db.query(models.EventRequiredSkill).filter(models.EventRequiredSkill.event_id==ev.id).delete()
            for sname in e["skills"]:
                db.add(models.EventRequiredSkill(event_id=ev.id, skill_id=SKILL_IDS[sname]))
        db.flush()

        # opportunities
        for o in OPPORTUNITIES:
            op = db.get(models.Opportunity, o["id"])
            fields = dict(
                title=o["title"], kind=o["kind"], description=o["description"], organization=o["organization"],
                deadline_at=_dt(ref, o["deadline_offset_days"], 23, 59), url=o["url"], tags=o["tags"], is_sample=True,
            )
            if not op:
                op = models.Opportunity(id=o["id"], **fields)
                db.add(op); db.flush()
            else:
                for k,v in fields.items(): setattr(op,k,v)
            db.query(models.OpportunityRequiredSkill).filter(models.OpportunityRequiredSkill.opportunity_id==op.id).delete()
            for sname in o["skills"]:
                db.add(models.OpportunityRequiredSkill(opportunity_id=op.id, skill_id=SKILL_IDS[sname]))
        db.flush()

        # users
        for u in USERS:
            user = db.execute(select(models.User).where(models.User.id==u["id"])).scalar_one_or_none()
            if not user:
                user = db.get(models.User, u["id"])
            if not user:
                # also check by email for idempotency
                by_email = db.execute(select(models.User).where(models.User.email==u["email"])).scalar_one_or_none()
                if by_email:
                    user = by_email
                    user.name = u["name"]; user.is_demo = u["is_demo"]
                else:
                    user = models.User(id=u["id"], email=u["email"], name=u["name"], password_hash=password_hash, is_demo=u["is_demo"])
                    db.add(user)
                    db.flush()
            else:
                user.email=u["email"]; user.name=u["name"]; user.is_demo=u["is_demo"]
                # do not overwrite password hash if already set (keeps manual changes) - but for demo ensure known password
                user.password_hash = password_hash
            profile = db.get(models.Profile, user.id)
            if not profile:
                profile = models.Profile(user_id=user.id, year=u["year"], department=u["department"], bio=None)
                db.add(profile)
            else:
                profile.year=u["year"]; profile.department=u["department"]
            # skills
            db.query(models.UserSkill).filter(models.UserSkill.user_id==user.id).delete()
            for sname in u["skills"]:
                db.add(models.UserSkill(user_id=user.id, skill_id=SKILL_IDS[sname]))
            # interests
            db.query(models.UserInterest).filter(models.UserInterest.user_id==user.id).delete()
            for it in u["interests"]:
                db.add(models.UserInterest(user_id=user.id, interest=it))
        db.flush()

        # Aarav registrations
        aarav_id = _u(501)
        for r in AARAV_REGISTRATIONS:
            existing = db.execute(select(models.Registration).where(models.Registration.user_id==aarav_id, models.Registration.source_type==r["source_type"], models.Registration.source_id==r["source_id"])).scalar_one_or_none()
            if not existing:
                db.add(models.Registration(id=r["id"], user_id=aarav_id, source_type=r["source_type"], source_id=r["source_id"], status=r["status"]))
        db.flush()

        # deadlines
        def upsert_deadline(user_id, d):
            existing = db.get(models.Deadline, d["id"])
            due = _dt(ref, d["due_days"], d.get("due_hour",9), d.get("due_min",0))
            fields = dict(user_id=user_id, title=d["title"], type=d["type"], due_at=due,
                          source_type=d["source_type"], source_id=d["source_id"], status=d["status"],
                          course_code=None, notes=None, is_sample=True)
            if existing:
                for k,v in fields.items(): setattr(existing,k,v)
            else:
                # also check unique source constraint
                if d["source_type"] and d["source_id"]:
                    other = db.execute(select(models.Deadline).where(models.Deadline.user_id==user_id, models.Deadline.source_type==d["source_type"], models.Deadline.source_id==d["source_id"])).scalar_one_or_none()
                    if other:
                        for k,v in fields.items(): setattr(other,k,v)
                        return
                db.add(models.Deadline(id=d["id"], **fields))

        for d in AARAV_DEADLINES:
            upsert_deadline(_u(501), d)
        for d in NOOR_DEADLINES:
            upsert_deadline(_u(502), d)

        db.commit()

    # print summary
    with Session(engine, future=True) as db:
        counts = {}
        for name, tbl in [("users",models.User),("skills",models.Skill),("personas",models.Persona),("events",models.Event),("opportunities",models.Opportunity),("deadlines",models.Deadline),("registrations",models.Registration)]:
            counts[name] = db.query(tbl).count()
    print("Seed complete.")
    print("Schema created:" , created_schema)
    for k,v in counts.items():
        print(f"  {k}: {v}")
    print("Demo password env: SEED_DEMO_PASSWORD (default used only for local dev)")


if __name__ == "__main__":
    try:
        seed()
    except Exception as e:
        print("SEED FAILED:", e)
        raise
