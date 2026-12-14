from __future__ import annotations
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from ..db import get_db
from ..auth import get_current_user
from .. import models
from ..repo import list_skills

router = APIRouter(prefix="/api", tags=["skills"])

@router.get("/skills")
def get_skills(request: Request, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    items = list_skills(db)
    from fastapi.responses import JSONResponse
    payload = {
        "items": [
            {"id": str(s.id), "canonical_name": s.canonical_name, "category": s.category, "is_sample": bool(s.is_sample)}
            for s in items
        ],
        "meta": {"count": len(items), "sample_content": True},
    }
    return JSONResponse(content=payload, headers={"Cache-Control": "private, max-age=300"})
