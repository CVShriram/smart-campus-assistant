from __future__ import annotations
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Request, Query
from sqlalchemy.orm import Session
from ..db import get_db
from ..auth import get_current_user
from .. import models
from ..repo import list_deadlines_for_user, get_deadline
from ..scoring.engine import WEIGHTS_BUNDLE
from ..serializers import serialize_deadline
from ..utils import iso_z, parse_uuid, clamp_int
from ..errors import err
from ..schemas import DeadlinePatchIn

router = APIRouter(prefix="/api", tags=["deadlines"])

@router.get("/deadlines")
def list_deadlines(request: Request,
                   status: str = Query('open'),
                   type: str | None = Query(None),
                   limit: int = Query(20),
                   offset: int = Query(0),
                   db: Session = Depends(get_db),
                   user: models.User = Depends(get_current_user)):
    rid = request.state.request_id
    allowed_status = {'open','done','cancelled','all'}
    allowed_type = {'assignment','exam','application','registration'}
    if status not in allowed_status:
        return err("VALIDATION_ERROR","Please check the highlighted fields.", status=422, details={"fields":[{"field":"status","issue":"invalid","message":"Invalid status."}]}, request_id=rid)
    if type is not None and type not in allowed_type:
        return err("VALIDATION_ERROR","Please check the highlighted fields.", status=422, details={"fields":[{"field":"type","issue":"invalid","message":"Invalid type."}]}, request_id=rid)
    limit = clamp_int(limit, 20, 1, 50)
    offset = clamp_int(offset, 0, 0, 1000)
    now = datetime.now(timezone.utc)
    rows = list_deadlines_for_user(db, user.id)
    open_items = sum(1 for d in rows if d.status == 'open')
    # apply filters
    filtered = []
    for d in rows:
        if status != 'all' and d.status != status:
            continue
        if type is not None and d.type != type:
            continue
        filtered.append(d)
    # compute urgency for ordering using full open_items count (per contract)
    items = [serialize_deadline(db, d, now=now, open_items=open_items) for d in filtered]
    items.sort(key=lambda x: (-x["urgency"]["value"], x["due_at"] or "", x["id"]))
    total = len(items)
    page = items[offset: offset+limit]
    return {
        "items": page,
        "meta": {
            "computed_at": iso_z(now),
            "total": total,
            "returned": len(page),
            "limit": limit,
            "offset": offset,
            "has_more": (offset + len(page)) < total,
            "filters": {"status": status, "type": type},
            "weights": WEIGHTS_BUNDLE,
            "sample_content": True,
        }
    }

@router.patch("/deadlines/{deadline_id}")
def patch_deadline(deadline_id: str, payload: DeadlinePatchIn, request: Request, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    rid = request.state.request_id
    did = parse_uuid(deadline_id)
    if not did:
        return err("VALIDATION_ERROR","Please check the highlighted fields.", status=422, details={"fields":[{"field":"id","issue":"invalid_format","message":"Invalid deadline id."}]}, request_id=rid)
    d = get_deadline(db, did)
    if not d or d.user_id != user.id:
        return err("DEADLINE_NOT_FOUND","Deadline not found.", status=404, details={"deadline_id": str(did)}, request_id=rid)
    data = payload.model_dump(exclude_unset=True)
    if not data:
        return err("VALIDATION_ERROR","Please check the highlighted fields.", status=422, details={"fields":[{"field":"body","issue":"required","message":"Provide at least one field to update."}]}, request_id=rid)
    for k,v in data.items():
        setattr(d, k, v)
    db.add(d)
    db.commit()
    db.refresh(d)
    now = datetime.now(timezone.utc)
    rows = list_deadlines_for_user(db, user.id)
    open_items = sum(1 for x in rows if x.status == 'open')
    return serialize_deadline(db, d, now=now, open_items=open_items)
