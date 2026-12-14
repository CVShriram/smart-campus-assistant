from __future__ import annotations
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from ..db import get_db
from ..auth import get_current_user
from .. import models
from ..repo import (user_profile_dict, list_deadlines_for_user, list_events, list_opportunities,
                    get_event_required_skills, get_opportunity_required_skills, get_user_skills,
                    get_user_interests, get_profile, list_user_registrations,
                    list_personas_with_skills)
from ..scoring.engine import rank_events, rank_opportunities, WEIGHTS_BUNDLE, team_suggestions
from ..serializers import serialize_deadline
from ..utils import iso_z

router = APIRouter(prefix="/api", tags=["dashboard"])
logger = logging.getLogger("campus.dashboard")

@router.get("/dashboard")
def dashboard(request: Request, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    now = datetime.now(timezone.utc)
    profile = get_profile(db, user.id)
    profile_ctx = {"department": profile.department if profile else None, "year": profile.year if profile else None}
    user_skills = set(get_user_skills(db, user.id))
    user_interests = set(get_user_interests(db, user.id))
    regs = list_user_registrations(db, user.id)
    reg_map = {(r.source_type, r.source_id): r for r in regs}

    # deadlines (all open, max 50)
    all_deadlines = list_deadlines_for_user(db, user.id)
    open_items = sum(1 for d in all_deadlines if d.status == 'open')
    open_deadlines = [d for d in all_deadlines if d.status == 'open']
    deadline_items = [serialize_deadline(db, d, now=now, open_items=open_items) for d in open_deadlines]
    deadline_items.sort(key=lambda x: (-x["urgency"]["value"], x["due_at"] or "", x["id"]))
    deadline_items = deadline_items[:50]

    # events
    events = list_events(db)
    event_skill_map = get_event_required_skills(db, [e.id for e in events])
    event_rows = []
    for e in events:
        event_rows.append({
            "id": e.id, "event_type": e.event_type, "title": e.title, "description": e.description,
            "location": e.location, "starts_at": e.starts_at, "ends_at": e.ends_at,
            "registration_deadline": e.registration_deadline, "organizer": e.organizer,
            "tags": e.tags or [], "required_skills": event_skill_map.get(e.id, []), "is_sample": e.is_sample,
        })
    ranked_events = rank_events(event_rows, user_skills=user_skills, user_interests=user_interests, now=now, profile=profile_ctx)
    event_items = []
    for e in ranked_events[:5]:
        reg = reg_map.get(("event", e["id"]))
        event_items.append({
            "id": str(e["id"]), "entity":"event", "type": e["event_type"], "event_type": e["event_type"],
            "title": e["title"], "description": e.get("description"), "location": e.get("location"),
            "starts_at": iso_z(e["starts_at"]), "ends_at": iso_z(e.get("ends_at")),
            "registration_deadline": iso_z(e.get("registration_deadline")), "organizer": e.get("organizer"),
            "tags": e.get("tags") or [], "required_skills": e.get("required_skills") or [],
            "is_sample": bool(e.get("is_sample", True)), "score": e["score"], "components": e["components"], "reasons": e["reasons"],
            "is_registered": reg is not None,
            "registration": ({"id": str(reg.id), "status": reg.status, "created_at": iso_z(reg.created_at)} if reg else None),
        })

    # opportunities
    opps = list_opportunities(db)
    opp_skill_map = get_opportunity_required_skills(db, [o.id for o in opps])
    opp_rows = []
    for o in opps:
        opp_rows.append({
            "id": o.id, "kind": o.kind, "title": o.title, "description": o.description,
            "organization": o.organization, "deadline_at": o.deadline_at, "url": o.url,
            "tags": o.tags or [], "required_skills": opp_skill_map.get(o.id, []), "is_sample": o.is_sample,
        })
    ranked_opps = rank_opportunities(opp_rows, user_skills=user_skills, user_interests=user_interests, now=now, profile=profile_ctx)
    opp_items = []
    for o in ranked_opps[:5]:
        reg = reg_map.get(("opportunity", o["id"]))
        opp_items.append({
            "id": str(o["id"]), "entity":"opportunity", "kind": o["kind"], "type": o["kind"],
            "title": o["title"], "description": o.get("description"), "organization": o.get("organization"),
            "deadline_at": iso_z(o.get("deadline_at")), "url": o.get("url"),
            "tags": o.get("tags") or [], "required_skills": o.get("required_skills") or [],
            "is_sample": bool(o.get("is_sample", True)), "score": o["score"], "components": o["components"], "reasons": o["reasons"],
            "is_tracked": reg is not None,
            "tracking": ({"id": str(reg.id), "status": reg.status, "created_at": iso_z(reg.created_at)} if reg else None),
        })

    # team_asks: up to 2 competition opportunities with a skill gap
    team_asks = []
    try:
        personas = list_personas_with_skills(db)
        for o in ranked_opps:
            if o.get("kind") != "competition":
                continue
            target = {"id": str(o["id"]), "entity": "opportunity", "title": o["title"], "required_skills": o.get("required_skills", [])}
            sug = team_suggestions(target=target, user_skills=user_skills, personas=personas, limit=3)
            missing = sug.get("missing_skills", [])
            if missing:
                team_asks.append({
                    "target_id": str(o["id"]),
                    "target_type": "opportunity",
                    "title": o["title"],
                    "score": o["score"],
                    "missing_skills": missing,
                    "reason": f"{len(missing)} skill(s) missing for this competition",
                })
            if len(team_asks) >= 2:
                break
    except Exception as exc:  # keep the dashboard usable, but never silently
        logger.warning("team_asks generation failed: %s", type(exc).__name__,
                       extra={"request_id": getattr(request.state, "request_id", "")})
        team_asks = []

    return {
        "user": user_profile_dict(db, user),
        "deadlines": deadline_items,
        "events": event_items,
        "opportunities": opp_items,
        "team_asks": team_asks,
        "counts": {
            "deadlines_open": open_items,
            "events_ranked": len(ranked_events),
            "opportunities_ranked": len(ranked_opps),
            "registrations": len(regs),
        },
        "meta": {
            "computed_at": iso_z(now),
            "limits": {"deadlines": 50, "events": 5, "opportunities": 5, "team_asks": 2},
            "weights": WEIGHTS_BUNDLE,
            "sample_content": True,
        }
    }
