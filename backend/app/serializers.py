from __future__ import annotations
from datetime import datetime

from sqlalchemy.orm import Session

from . import models
from .repo import get_event, get_opportunity
from .scoring.engine import compute_urgency
from .utils import iso_z


def deadline_source(db: Session, d: models.Deadline):
    if not d.source_type or not d.source_id:
        return None
    if d.source_type == "event":
        ev = get_event(db, d.source_id)
        return {"type": "event", "id": str(d.source_id), "title": ev.title if ev else None}
    if d.source_type == "opportunity":
        op = get_opportunity(db, d.source_id)
        return {"type": "opportunity", "id": str(d.source_id), "title": op.title if op else None}
    return {"type": d.source_type, "id": str(d.source_id), "title": None}


def serialize_deadline(db: Session, d: models.Deadline, *, now: datetime, open_items: int) -> dict:
    """Single source of truth for a deadline item on every API surface (CR-01)."""
    urg = compute_urgency(due_at=d.due_at, type_=d.type, open_items=open_items, now=now)
    return {
        "id": str(d.id),
        "entity": "deadline",
        "title": d.title,
        "type": d.type,
        "due_at": iso_z(d.due_at),
        "status": d.status,
        "course_code": d.course_code,
        "notes": d.notes,
        "source_type": d.source_type,
        "source_id": str(d.source_id) if d.source_id else None,
        "source": deadline_source(db, d),
        "is_sample": bool(d.is_sample),
        "urgency": {
            "value": urg["value"],
            "components": urg["components"],
            "computed_at": iso_z(urg["computed_at"]),
        },
        "reasons": urg["reasons"],
    }
