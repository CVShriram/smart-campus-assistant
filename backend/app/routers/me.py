from __future__ import annotations
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from ..db import get_db
from ..auth import get_current_user
from .. import models
from ..schemas import ProfileUpdateIn, SkillAddIn
from ..repo import user_profile_dict, resolve_skill, get_profile
from ..utils import norm_interest
from ..errors import err

router = APIRouter(prefix="/api", tags=["me"])

@router.get("/me")
def me(request: Request, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    return user_profile_dict(db, user)

@router.put("/me/profile")
def update_profile(payload: ProfileUpdateIn, request: Request, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    rid = request.state.request_id
    data = payload.model_dump(exclude_unset=True)
    if not data:
        return err("VALIDATION_ERROR","Please check the highlighted fields.", status=422,
                   details={"fields":[{"field":"body","issue":"required","message":"Provide at least one field to update."}]}, request_id=rid)
    profile = get_profile(db, user.id)
    if not profile:
        profile = models.Profile(user_id=user.id)
        db.add(profile)
        db.flush()
    if "name" in data and data["name"] is not None:
        user.name = data["name"].strip()
    if "year" in data:
        profile.year = data["year"]
    if "department" in data:
        profile.department = data["department"]
    if "bio" in data:
        profile.bio = data["bio"]
    # replace skills if provided
    if "skills" in data and data["skills"] is not None:
        resolved = []
        unknown = []
        seen = set()
        for raw in data["skills"]:
            skill = resolve_skill(db, raw)
            if not skill:
                unknown.append(raw.strip())
                continue
            if skill.id in seen:
                continue
            seen.add(skill.id)
            resolved.append(skill)
        if unknown:
            return err("UNKNOWN_SKILL","Some skills are not in the campus catalogue.", status=422,
                       details={"skills": unknown, "hint":"Use GET /api/skills for canonical names."}, request_id=rid)
        # replace
        db.query(models.UserSkill).filter(models.UserSkill.user_id == user.id).delete()
        for s in resolved:
            db.add(models.UserSkill(user_id=user.id, skill_id=s.id))
    # replace interests if provided
    if "interests" in data and data["interests"] is not None:
        normalized = []
        seen = set()
        for raw in data["interests"]:
            n = norm_interest(raw)
            if not n or n in seen:
                continue
            seen.add(n)
            normalized.append(n)
        db.query(models.UserInterest).filter(models.UserInterest.user_id == user.id).delete()
        for it in normalized:
            db.add(models.UserInterest(user_id=user.id, interest=it))
    db.add(user); db.add(profile)
    db.commit()
    db.refresh(user)
    return user_profile_dict(db, user)

@router.post("/me/skills")
def add_skill(payload: SkillAddIn, request: Request, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    rid = request.state.request_id
    skill = resolve_skill(db, payload.skill)
    if not skill:
        # could be unknown or invalid; distinguish empty/long handled by schema
        return err("UNKNOWN_SKILL","Some skills are not in the campus catalogue.", status=422,
                   details={"skills":[payload.skill.strip()], "hint":"Use GET /api/skills for canonical names."}, request_id=rid)
    existing = db.get(models.UserSkill, {"user_id": user.id, "skill_id": skill.id})
    if not existing:
        db.add(models.UserSkill(user_id=user.id, skill_id=skill.id))
        db.commit()
    return user_profile_dict(db, user)

@router.delete("/me/skills/{skill}")
def remove_skill(skill: str, request: Request, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    rid = request.state.request_id
    raw = (skill or "").strip()
    if not raw or len(raw) > 64:
        return err("VALIDATION_ERROR","Please check the highlighted fields.", status=422,
                   details={"fields":[{"field":"skill","issue":"invalid","message":"Skill must be 1-64 characters."}]}, request_id=rid)
    resolved = resolve_skill(db, raw)
    if not resolved:
        return err("UNKNOWN_SKILL","Some skills are not in the campus catalogue.", status=422,
                   details={"skills":[raw], "hint":"Use GET /api/skills for canonical names."}, request_id=rid)
    db.query(models.UserSkill).filter(models.UserSkill.user_id==user.id, models.UserSkill.skill_id==resolved.id).delete()
    db.commit()
    return user_profile_dict(db, user)
