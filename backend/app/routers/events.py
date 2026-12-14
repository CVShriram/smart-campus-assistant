from __future__ import annotations
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Request, Query
from sqlalchemy.orm import Session
from ..db import get_db
from ..auth import get_current_user
from .. import models
from ..repo import list_events, get_event_required_skills, get_user_skills, get_user_interests, get_profile, list_user_registrations, get_registration, get_deadline_by_source
from ..scoring.engine import rank_events, WEIGHTS_BUNDLE, compute_urgency
from ..utils import iso_z, parse_uuid, clamp_int
from ..errors import err

router = APIRouter(prefix="/api", tags=["events"])

def _reg_info(reg: models.Registration | None):
    if not reg: return None
    return {"id": str(reg.id), "status": reg.status, "created_at": iso_z(reg.created_at)}


def _serialize_event(e: dict, reg: models.Registration | None) -> dict:
    return {
        "id": str(e["id"]),
        "entity": "event",
        "type": e["event_type"],
        "event_type": e["event_type"],
        "title": e["title"],
        "description": e.get("description"),
        "location": e.get("location"),
        "starts_at": iso_z(e["starts_at"]),
        "ends_at": iso_z(e.get("ends_at")),
        "registration_deadline": iso_z(e.get("registration_deadline")),
        "organizer": e.get("organizer"),
        "tags": e.get("tags") or [],
        "required_skills": e.get("required_skills") or [],
        "is_sample": bool(e.get("is_sample", True)),
        "score": e["score"],
        "components": e["components"],
        "reasons": e["reasons"],
        "is_registered": reg is not None,
        "registration": _reg_info(reg),
    }

@router.get("/events")
def get_events(request: Request,
               type: str | None = Query(None),
               include_past: bool = Query(False),
               limit: int = Query(20),
               offset: int = Query(0),
               db: Session = Depends(get_db),
               user: models.User = Depends(get_current_user)):
    rid = request.state.request_id
    allowed = {'workshop','hackathon','seminar','club','career','competition','other'}
    if type is not None and type not in allowed:
        return err("VALIDATION_ERROR","Please check the highlighted fields.", status=422, details={"fields":[{"field":"type","issue":"invalid","message":"Invalid event type."}]}, request_id=rid)
    # parse bool strictness: FastAPI handles, but be safe
    limit = clamp_int(limit, 20, 1, 50)
    offset = clamp_int(offset, 0, 0, 1000)
    now = datetime.now(timezone.utc)
    events = list_events(db)
    if type is not None:
        events = [e for e in events if e.event_type == type]
    if not include_past:
        events = [e for e in events if e.starts_at >= now]
    skill_map = get_event_required_skills(db, [e.id for e in events])
    regs = list_user_registrations(db, user.id)
    reg_map = {(r.source_type, r.source_id): r for r in regs}
    user_skills = set(get_user_skills(db, user.id))
    user_interests = set(get_user_interests(db, user.id))
    profile = get_profile(db, user.id)
    profile_ctx = {"department": profile.department if profile else None, "year": profile.year if profile else None}
    rows = []
    for e in events:
        rows.append({
            "id": e.id,
            "event_type": e.event_type,
            "title": e.title,
            "description": e.description,
            "location": e.location,
            "starts_at": e.starts_at,
            "ends_at": e.ends_at,
            "registration_deadline": e.registration_deadline,
            "organizer": e.organizer,
            "tags": e.tags or [],
            "required_skills": skill_map.get(e.id, []),
            "is_sample": e.is_sample,
        })
    ranked = rank_events(rows, user_skills=user_skills, user_interests=user_interests, now=now, profile=profile_ctx)
    total = len(ranked)
    page = ranked[offset: offset+limit]
    items = [_serialize_event(e, reg_map.get(("event", e["id"]))) for e in page]
    return {
        "items": items,
        "meta": {
            "computed_at": iso_z(now),
            "total": total,
            "returned": len(items),
            "limit": limit,
            "offset": offset,
            "has_more": (offset + len(items)) < total,
            "filters": {"type": type, "include_past": include_past},
            "weights": WEIGHTS_BUNDLE,
            "sample_content": True,
        }
    }

@router.post("/events/{event_id}/register")
def register_event(event_id: str, request: Request, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    rid = request.state.request_id
    eid = parse_uuid(event_id)
    if not eid:
        return err("VALIDATION_ERROR","Please check the highlighted fields.", status=422, details={"fields":[{"field":"id","issue":"invalid_format","message":"Invalid event id."}]}, request_id=rid)
    ev = db.get(models.Event, eid)
    if not ev:
        return err("EVENT_NOT_FOUND","Event not found.", status=404, details={"event_id": str(eid)}, request_id=rid)
    now = datetime.now(timezone.utc)
    if ev.registration_deadline and ev.registration_deadline < now:
        return err("REGISTRATION_CLOSED", f"Registration closed on {iso_z(ev.registration_deadline)}.", status=409, details={"registration_deadline": iso_z(ev.registration_deadline)}, request_id=rid)
    existing = get_registration(db, user.id, 'event', eid)
    created = False
    if not existing:
        reg = models.Registration(user_id=user.id, source_type='event', source_id=eid, status='registered')
        db.add(reg)
        try:
            db.flush()
            existing = reg
            created = True
        except Exception:
            db.rollback()
            existing = get_registration(db, user.id, 'event', eid)
            created = False
    # ensure deadline
    deadline = get_deadline_by_source(db, user.id, 'event', eid)
    if not deadline:
        due = ev.registration_deadline or ev.starts_at
        deadline = models.Deadline(
            user_id=user.id,
            title=f"Registration: {ev.title}",
            type='registration',
            due_at=due,
            source_type='event',
            source_id=eid,
            status='open',
            is_sample=bool(ev.is_sample),
        )
        db.add(deadline)
        try:
            db.flush()
        except Exception:
            db.rollback()
            deadline = get_deadline_by_source(db, user.id, 'event', eid)
            existing = get_registration(db, user.id, 'event', eid)
    if created:
        db.commit()
    else:
        # may have created deadline only; commit safe
        db.commit()
    db.refresh(existing)
    db.refresh(deadline)
    # compute urgency for response (after commit so load reflects new row)
    # count open items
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
        "source": {"type":"event","id": str(eid), "title": ev.title},
        "is_sample": bool(deadline.is_sample),
        "urgency": {"value": urg["value"], "components": urg["components"], "computed_at": iso_z(urg["computed_at"])},
        "reasons": urg["reasons"],
    }
    return {
        "registration": {"id": str(existing.id), "source_type": "event", "source_id": str(eid), "status": existing.status, "created_at": iso_z(existing.created_at)},
        "deadline": deadline_payload,
        "created": created,
        "already_registered": (not created),
        "event": {"id": str(ev.id), "title": ev.title, "is_registered": True},
    }
