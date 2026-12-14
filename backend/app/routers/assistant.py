from __future__ import annotations
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from ..db import get_db
from ..auth import get_current_user
from .. import models
from ..schemas import AssistantAskIn
from ..repo import (get_profile, get_user_skills, get_user_interests, list_deadlines_for_user,
                    list_events, list_opportunities, get_event_required_skills, get_opportunity_required_skills,
                    list_user_registrations)
from ..scoring.engine import compute_urgency, rank_events, rank_opportunities
from ..utils import iso_z

router = APIRouter(prefix="/api/assistant", tags=["assistant"])
logger = logging.getLogger("campus.assistant")

# Ensure repo root is on sys.path so `import ai` works when running from backend/
_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

def _load_ai():
    try:
        from ai import build_context, get_service
        from ai.models import ContextError
        return build_context, get_service, ContextError
    except Exception as e:
        return None, None, e

@router.post("/ask")
def ask(payload: AssistantAskIn, request: Request, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    rid = request.state.request_id
    build_context, get_service, ContextError = _load_ai()
    now = datetime.now(timezone.utc)
    if build_context is None:
        # AI module unavailable - return safe fallback-shaped response (no 500)
        logger.warning("assistant module unavailable: %s", type(ContextError).__name__,
                       extra={"request_id": rid})
        return {
            "answer_text": "I don't have the assistant module available right now.",
            "mode": "fallback",
            "citations": [],
            "cards": [],
            "why_you": [],
            "meta": {"label":"offline answer","fallback_reason":"internal_error","refusal":True,
                     "model":None,"prompt_version":"v1","latency_ms":0,"tokens":{},"cached":False,"provider_request_id":None}
        }

    profile = get_profile(db, user.id)
    skills = get_user_skills(db, user.id)
    interests = get_user_interests(db, user.id)
    # deadlines
    all_deadlines = list_deadlines_for_user(db, user.id)
    open_items = sum(1 for d in all_deadlines if d.status == 'open')
    deadline_rows = []
    for d in all_deadlines:
        if d.status not in ('open',): # include open only for context
            continue
        urg = compute_urgency(due_at=d.due_at, type_=d.type, open_items=open_items, now=now)
        deadline_rows.append({
            "id": str(d.id), "title": d.title, "type": d.type, "due_at": iso_z(d.due_at),
            "status": d.status, "source_type": d.source_type, "urgency": {"value": urg["value"]},
        })
    # ranked events/opps for context (top few)
    regs = list_user_registrations(db, user.id)
    reg_map = {(r.source_type, r.source_id): r for r in regs}
    events = list_events(db)
    ev_skill_map = get_event_required_skills(db, [e.id for e in events])
    ev_rows = []
    for e in events:
        ev_rows.append({"id":e.id,"event_type":e.event_type,"title":e.title,"starts_at":e.starts_at,"ends_at":e.ends_at,
                        "registration_deadline":e.registration_deadline,"tags":e.tags or [],"required_skills":ev_skill_map.get(e.id,[]),
                        "is_sample":e.is_sample})
    ranked_events = rank_events(ev_rows, user_skills=set(skills), user_interests=set(interests), now=now,
                                profile={"department": profile.department if profile else None, "year": profile.year if profile else None})
    event_ctx = []
    for e in ranked_events[:6]:
        event_ctx.append({
            "id": str(e["id"]), "title": e["title"], "type": e["event_type"],
            "starts_at": iso_z(e["starts_at"]), "registration_deadline": iso_z(e.get("registration_deadline")),
            "required_skills": e.get("required_skills", []), "score": e["score"], "reasons": e["reasons"],
            "is_registered": (("event", e["id"]) in reg_map),
        })
    opps = list_opportunities(db)
    opp_skill_map = get_opportunity_required_skills(db, [o.id for o in opps])
    op_rows = []
    for o in opps:
        op_rows.append({"id":o.id,"kind":o.kind,"title":o.title,"deadline_at":o.deadline_at,"tags":o.tags or [],
                        "required_skills":opp_skill_map.get(o.id,[]),"is_sample":o.is_sample})
    ranked_opps = rank_opportunities(op_rows, user_skills=set(skills), user_interests=set(interests), now=now,
                                     profile={"department": profile.department if profile else None, "year": profile.year if profile else None})
    opp_ctx = []
    for o in ranked_opps[:6]:
        opp_ctx.append({
            "id": str(o["id"]), "title": o["title"], "kind": o["kind"], "deadline_at": iso_z(o.get("deadline_at")),
            "required_skills": o.get("required_skills", []), "score": o["score"], "reasons": o["reasons"],
        })

    rows = {
        "now_utc": iso_z(now),
        "profile": {
            "user_id": str(user.id), "name": user.name, "year": profile.year if profile else None,
            "department": profile.department if profile else None, "skills": skills, "interests": interests,
        },
        "deadlines": deadline_rows,
        "events": event_ctx,
        "opportunities": opp_ctx,
    }
    try:
        context = build_context(rows)
    except Exception as exc:
        # ContextError or other -> safe fallback
        logger.warning("assistant context build failed: %s", type(exc).__name__,
                       extra={"request_id": rid})
        return {
            "answer_text": "I don't have enough campus data saved for you yet.",
            "mode": "fallback",
            "citations": [],
            "cards": [],
            "why_you": [],
            "meta": {"label":"offline answer","fallback_reason":"empty_context","refusal":True,
                     "model":None,"prompt_version":"v1","latency_ms":0,"tokens":{},"cached":False,"provider_request_id":None}
        }
    try:
        service = get_service()
        result = service.ask(str(user.id), payload.question, context)
        return result.to_api()
    except Exception as exc:
        logger.warning("assistant service failed: %s", type(exc).__name__,
                       extra={"request_id": rid})
        return {
            "answer_text": "I couldn't generate an answer right now.",
            "mode": "fallback",
            "citations": [],
            "cards": [],
            "why_you": [],
            "meta": {"label":"offline answer","fallback_reason":"internal_error","refusal":True,
                     "model":None,"prompt_version":"v1","latency_ms":0,"tokens":{},"cached":False,"provider_request_id":None}
        }
