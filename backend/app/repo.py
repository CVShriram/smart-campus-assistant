from __future__ import annotations
import uuid
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from . import models
from .utils import norm_email, iso_z

# ---------- users/profile ----------

def get_user_by_email(db: Session, email: str) -> models.User | None:
    return db.execute(select(models.User).where(func.lower(models.User.email) == norm_email(email))).scalar_one_or_none()

def get_user_by_id(db: Session, user_id: uuid.UUID) -> models.User | None:
    return db.get(models.User, user_id)

def get_profile(db: Session, user_id: uuid.UUID) -> models.Profile | None:
    return db.get(models.Profile, user_id)

def get_user_skills(db: Session, user_id: uuid.UUID) -> list[str]:
    rows = db.execute(
        select(models.Skill.canonical_name)
        .join(models.UserSkill, models.UserSkill.skill_id == models.Skill.id)
        .where(models.UserSkill.user_id == user_id)
        .order_by(models.Skill.canonical_name.asc())
    ).all()
    return [r[0] for r in rows]

def get_user_interests(db: Session, user_id: uuid.UUID) -> list[str]:
    rows = db.execute(
        select(models.UserInterest.interest).where(models.UserInterest.user_id == user_id).order_by(models.UserInterest.interest.asc())
    ).all()
    return [r[0] for r in rows]

def user_profile_dict(db: Session, user: models.User) -> dict:
    profile = get_profile(db, user.id)
    return {
        "id": str(user.id),
        "name": user.name,
        "email": user.email,
        "year": profile.year if profile else None,
        "department": profile.department if profile else None,
        "bio": profile.bio if profile else None,
        "skills": get_user_skills(db, user.id),
        "interests": get_user_interests(db, user.id),
        "is_demo": bool(user.is_demo),
        "created_at": iso_z(user.created_at),
    }

# ---------- skills ----------

def list_skills(db: Session) -> list[models.Skill]:
    return list(db.execute(select(models.Skill).order_by(models.Skill.canonical_name.asc())).scalars().all())

def resolve_skill(db: Session, name: str) -> models.Skill | None:
    n = (name or "").strip().lower()
    if not n:
        return None
    # direct normalized match
    skill = db.execute(select(models.Skill).where(models.Skill.normalized_name == n)).scalar_one_or_none()
    if skill:
        return skill
    alias = db.get(models.SkillAlias, n)
    if alias:
        return db.get(models.Skill, alias.skill_id)
    # try common normalization: spaces/hyphens
    n2 = n.replace('.', '').replace('_', ' ').replace('-', ' ').strip()
    n2 = ' '.join(n2.split())
    if n2 != n:
        skill = db.execute(select(models.Skill).where(models.Skill.normalized_name == n2)).scalar_one_or_none()
        if skill:
            return skill
        alias = db.get(models.SkillAlias, n2)
        if alias:
            return db.get(models.Skill, alias.skill_id)
    return None

# ---------- catalogue ----------

def get_event_required_skills(db: Session, event_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
    if not event_ids:
        return {}
    rows = db.execute(
        select(models.EventRequiredSkill.event_id, models.Skill.canonical_name)
        .join(models.Skill, models.Skill.id == models.EventRequiredSkill.skill_id)
        .where(models.EventRequiredSkill.event_id.in_(event_ids))
        .order_by(models.Skill.canonical_name.asc())
    ).all()
    out: dict[uuid.UUID, list[str]] = {}
    for eid, name in rows:
        out.setdefault(eid, []).append(name)
    return out

def get_opportunity_required_skills(db: Session, opp_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
    if not opp_ids:
        return {}
    rows = db.execute(
        select(models.OpportunityRequiredSkill.opportunity_id, models.Skill.canonical_name)
        .join(models.Skill, models.Skill.id == models.OpportunityRequiredSkill.skill_id)
        .where(models.OpportunityRequiredSkill.opportunity_id.in_(opp_ids))
        .order_by(models.Skill.canonical_name.asc())
    ).all()
    out: dict[uuid.UUID, list[str]] = {}
    for oid, name in rows:
        out.setdefault(oid, []).append(name)
    return out

def list_events(db: Session) -> list[models.Event]:
    return list(db.execute(select(models.Event)).scalars().all())

def list_opportunities(db: Session) -> list[models.Opportunity]:
    return list(db.execute(select(models.Opportunity)).scalars().all())

def get_event(db: Session, event_id: uuid.UUID) -> models.Event | None:
    return db.get(models.Event, event_id)

def get_opportunity(db: Session, opp_id: uuid.UUID) -> models.Opportunity | None:
    return db.get(models.Opportunity, opp_id)

# ---------- registrations ----------

def get_registration(db: Session, user_id: uuid.UUID, source_type: str, source_id: uuid.UUID) -> models.Registration | None:
    return db.execute(select(models.Registration).where(
        models.Registration.user_id==user_id,
        models.Registration.source_type==source_type,
        models.Registration.source_id==source_id,
    )).scalar_one_or_none()

def list_user_registrations(db: Session, user_id: uuid.UUID) -> list[models.Registration]:
    return list(db.execute(select(models.Registration).where(models.Registration.user_id==user_id)).scalars().all())

# ---------- deadlines ----------

def list_deadlines_for_user(db: Session, user_id: uuid.UUID) -> list[models.Deadline]:
    return list(db.execute(select(models.Deadline).where(models.Deadline.user_id==user_id)).scalars().all())

def get_deadline(db: Session, deadline_id: uuid.UUID) -> models.Deadline | None:
    return db.get(models.Deadline, deadline_id)

def get_deadline_by_source(db: Session, user_id: uuid.UUID, source_type: str, source_id: uuid.UUID) -> models.Deadline | None:
    return db.execute(select(models.Deadline).where(
        models.Deadline.user_id==user_id,
        models.Deadline.source_type==source_type,
        models.Deadline.source_id==source_id,
    )).scalar_one_or_none()

# ---------- personas ----------

def list_personas_with_skills(db: Session) -> list[dict]:
    personas = list(db.execute(select(models.Persona)).scalars().all())
    if not personas:
        return []
    ids = [p.id for p in personas]
    rows = db.execute(
        select(models.PersonaSkill.persona_id, models.Skill.canonical_name)
        .join(models.Skill, models.Skill.id == models.PersonaSkill.skill_id)
        .where(models.PersonaSkill.persona_id.in_(ids))
        .order_by(models.Skill.canonical_name.asc())
    ).all()
    skill_map: dict[uuid.UUID, list[str]] = {}
    for pid, name in rows:
        skill_map.setdefault(pid, []).append(name)
    out = []
    for p in personas:
        out.append({
            "id": str(p.id),
            "name": p.name,
            "summary": p.summary,
            "year": p.year,
            "department": p.department,
            "skills": skill_map.get(p.id, []),
            "is_sample": p.is_sample,
        })
    return out
