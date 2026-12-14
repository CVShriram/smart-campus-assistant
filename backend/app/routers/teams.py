from __future__ import annotations
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Request, Query
from sqlalchemy.orm import Session
from ..db import get_db
from ..auth import get_current_user
from .. import models
from ..repo import get_user_skills, list_personas_with_skills, get_event, get_opportunity, get_event_required_skills, get_opportunity_required_skills
from ..scoring.engine import team_suggestions, WEIGHTS_BUNDLE
from ..utils import iso_z, parse_uuid
from ..errors import err

router = APIRouter(prefix="/api/teams", tags=["teams"])

@router.get("/suggest")
def suggest(request: Request,
            target_id: str = Query(...),
            target_type: str | None = Query(None),
            db: Session = Depends(get_db),
            user: models.User = Depends(get_current_user)):
    rid = request.state.request_id
    tid = parse_uuid(target_id)
    if not tid:
        return err("VALIDATION_ERROR","Please check the highlighted fields.", status=422, details={"fields":[{"field":"target_id","issue":"invalid_format","message":"Invalid target id."}]}, request_id=rid)
    if target_type not in (None, 'event', 'opportunity'):
        return err("VALIDATION_ERROR","Please check the highlighted fields.", status=422, details={"fields":[{"field":"target_type","issue":"invalid_enum","message":"target_type must be 'event' or 'opportunity'."}]}, request_id=rid)
    # find target in events/opportunities
    target = None
    if target_type in (None, 'event'):
        ev = get_event(db, tid)
        if ev:
            req = get_event_required_skills(db, [ev.id]).get(ev.id, [])
            target = {"id": str(ev.id), "entity": "event", "title": ev.title, "required_skills": req}
    if target is None and target_type in (None, 'opportunity'):
        op = get_opportunity(db, tid)
        if op:
            req = get_opportunity_required_skills(db, [op.id]).get(op.id, [])
            target = {"id": str(op.id), "entity": "opportunity", "title": op.title, "required_skills": req}
    if target is None:
        # if target_type was specified but wrong type, still TEAM_TARGET_NOT_FOUND
        return err("TEAM_TARGET_NOT_FOUND","Target not found.", status=404, details={"target_id": str(tid)}, request_id=rid)

    user_skills = set(get_user_skills(db, user.id))
    personas = list_personas_with_skills(db)
    result = team_suggestions(target=target, user_skills=user_skills, personas=personas, limit=3)
    now = datetime.now(timezone.utc)
    result["meta"]["computed_at"] = iso_z(now)
    result["meta"]["weights"] = WEIGHTS_BUNDLE["team"]
    # also include full weights bundle for consistency? contract says weights identical shape in these endpoints
    # but team response schema in 5.6 shows meta.weights as team weights; keep as team-specific plus consistent format.
    return result
