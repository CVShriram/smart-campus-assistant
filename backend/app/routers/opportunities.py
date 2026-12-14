from __future__ import annotations
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Request, Query
from sqlalchemy.orm import Session
from ..db import get_db
from ..auth import get_current_user
from .. import models
from ..repo import list_opportunities, get_opportunity_required_skills, get_user_skills, get_user_interests, get_profile, list_user_registrations, get_registration, get_deadline_by_source
from ..scoring.engine import rank_opportunities, WEIGHTS_BUNDLE, compute_urgency
from ..utils import iso_z, parse_uuid, clamp_int
from ..errors import err

router = APIRouter(prefix="/api", tags=["opportunities"])

def _reg_info(reg):
    if not reg: return None
    return {"id": str(reg.id), "status": reg.status, "created_at": iso_z(reg.created_at)}

def _serialize(o: dict, reg) -> dict:
    return {
        "id": str(o["id"]),
        "entity": "opportunity",
        "kind": o["kind"],
        "type": o["kind"],
        "title": o["title"],
        "description": o.get("description"),
        "organization": o.get("organization"),
        "deadline_at": iso_z(o.get("deadline_at")),
        "url": o.get("url"),
        "tags": o.get("tags") or [],
        "required_skills": o.get("required_skills") or [],
        "is_sample": bool(o.get("is_sample", True)),
        "score": o["score"],
        "components": o["components"],
        "reasons": o["reasons"],
        "is_tracked": reg is not None,
        "tracking": _reg_info(reg),
    }

@router.get("/opportunities")
def get_opportunities(request: Request,
                      kind: str | None = Query(None),
                      include_past: bool = Query(False),
                      limit: int = Query(20),
                      offset: int = Query(0),
                      db: Session = Depends(get_db),
                      user: models.User = Depends(get_current_user)):
    rid = request.state.request_id
    allowed = {'internship','competition','scholarship','project'}
    if kind is not None and kind not in allowed:
        return err("VALIDATION_ERROR","Please check the highlighted fields.", status=422, details={"fields":[{"field":"kind","issue":"invalid","message":"Invalid kind."}]}, request_id=rid)
    limit = clamp_int(limit, 20, 1, 50)
    offset = clamp_int(offset, 0, 0, 1000)
    now = datetime.now(timezone.utc)
    opps = list_opportunities(db)
    if kind is not None:
        opps = [o for o in opps if o.kind == kind]
    if not include_past:
        opps = [o for o in opps if (o.deadline_at is None or o.deadline_at >= now)]
    skill_map = get_opportunity_required_skills(db, [o.id for o in opps])
    regs = list_user_registrations(db, user.id)
    reg_map = {(r.source_type, r.source_id): r for r in regs}
    user_skills = set(get_user_skills(db, user.id))
    user_interests = set(get_user_interests(db, user.id))
    profile = get_profile(db, user.id)
    profile_ctx = {"department": profile.department if profile else None, "year": profile.year if profile else None}
    rows = []
    for o in opps:
        rows.append({
            "id": o.id,
            "kind": o.kind,
            "title": o.title,
            "description": o.description,
            "organization": o.organization,
            "deadline_at": o.deadline_at,
            "url": o.url,
            "tags": o.tags or [],
            "required_skills": skill_map.get(o.id, []),
            "is_sample": o.is_sample,
        })
    ranked = rank_opportunities(rows, user_skills=user_skills, user_interests=user_interests, now=now, profile=profile_ctx)
    total = len(ranked)
    page = ranked[offset: offset+limit]
    items = [_serialize(o, reg_map.get(("opportunity", o["id"]))) for o in page]
    return {
        "items": items,
        "meta": {
            "computed_at": iso_z(now),
            "total": total,
            "returned": len(items),
            "limit": limit,
            "offset": offset,
            "has_more": (offset + len(items)) < total,
            "filters": {"kind": kind, "include_past": include_past},
            "weights": WEIGHTS_BUNDLE,
            "sample_content": True,
        }
    }

@router.post("/opportunities/{opp_id}/track")
def track_opportunity(opp_id: str, request: Request, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    rid = request.state.request_id
    oid = parse_uuid(opp_id)
    if not oid:
        return err("VALIDATION_ERROR","Please check the highlighted fields.", status=422, details={"fields":[{"field":"id","issue":"invalid_format","message":"Invalid opportunity id."}]}, request_id=rid)
    op = db.get(models.Opportunity, oid)
    if not op:
        return err("OPPORTUNITY_NOT_FOUND","Opportunity not found.", status=404, details={"opportunity_id": str(oid)}, request_id=rid)
    if op.deadline_at is None:
        return err("NO_DEADLINE_TO_TRACK","This opportunity has no deadline to track.", status=409, request_id=rid)
    now = datetime.now(timezone.utc)
    existing = get_registration(db, user.id, 'opportunity', oid)
    created = False
    if not existing:
        reg = models.Registration(user_id=user.id, source_type='opportunity', source_id=oid, status='tracked')
        db.add(reg)
        try:
            db.flush()
            existing = reg
            created = True
        except Exception:
            db.rollback()
            existing = get_registration(db, user.id, 'opportunity', oid)
            created = False
    deadline = get_deadline_by_source(db, user.id, 'opportunity', oid)
    if not deadline:
        deadline = models.Deadline(
            user_id=user.id,
            title=f"Application: {op.title}",
            type='application',
            due_at=op.deadline_at,
            source_type='opportunity',
            source_id=oid,
            status='open',
            is_sample=bool(op.is_sample),
        )
        db.add(deadline)
        try:
            db.flush()
        except Exception:
            db.rollback()
            deadline = get_deadline_by_source(db, user.id, 'opportunity', oid)
            existing = get_registration(db, user.id, 'opportunity', oid)
    db.commit()
    db.refresh(existing)
    db.refresh(deadline)
    rows = db.query(models.Deadline).filter(models.Deadline.user_id==user.id).all()
    open_items = sum(1 for d in rows if d.status == 'open')
    urg = compute_urgency(due_at=deadline.due_at, type_=deadline.type, open_items=open_items, now=now)
    deadline_payload = {
        "id": str(deadline.id),
        "entity": "deadline",
        "title": deadline.title,
        "type": deadline.type,
        "due_at": iso_z(deadline.due_at),
        "status": deadline.status,
        "course_code": deadline.course_code,
        "notes": deadline.notes,
        "source_type": deadline.source_type,
        "source_id": str(deadline.source_id) if deadline.source_id else None,
        "source": {"type":"opportunity","id": str(oid), "title": op.title},
        "is_sample": bool(deadline.is_sample),
        "urgency": {"value": urg["value"], "components": urg["components"], "computed_at": iso_z(urg["computed_at"])},
        "reasons": urg["reasons"],
    }
    return {
        "registration": {"id": str(existing.id), "source_type": "opportunity", "source_id": str(oid), "status": existing.status, "created_at": iso_z(existing.created_at)},
        "deadline": deadline_payload,
        "created": created,
        "already_tracked": (not created),
        "opportunity": {"id": str(op.id), "title": op.title, "is_tracked": True},
    }
