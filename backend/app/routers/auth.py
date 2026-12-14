from __future__ import annotations
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from ..db import get_db
from .. import models
from ..schemas import RegisterIn, LoginIn
from ..auth import hash_password, verify_password, create_access_token
from ..repo import get_user_by_email, user_profile_dict
from ..utils import norm_email, valid_email
from ..errors import err
from ..ratelimit import SlidingWindowLimiter, _client_ip, _client_key

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Brute-force guard (SEC-04): 10 login attempts per IP+email per minute, 5 registrations per
# IP per minute. Demo-scale, in-process; see backend/app/ratelimit.py for the caveat.
login_limiter = SlidingWindowLimiter(limit=10, window_seconds=60)
register_limiter = SlidingWindowLimiter(limit=5, window_seconds=60)

def _rate_limit(limiter: SlidingWindowLimiter, key: str, rid: str):
    allowed, retry_after = limiter.check(key)
    if allowed:
        return None
    resp = err(
        "RATE_LIMITED",
        "Too many attempts. Please wait and try again.",
        status=429,
        details={"retry_after_seconds": int(retry_after) + 1},
        request_id=rid,
    )
    resp.headers["Retry-After"] = str(int(retry_after) + 1)
    return resp

@router.post("/register", status_code=201)
def register(payload: RegisterIn, request: Request, db: Session = Depends(get_db)):
    rid = request.state.request_id
    email = norm_email(payload.email)
    limited = _rate_limit(register_limiter, _client_ip(request), rid)
    if limited is not None:
        return limited
    if not valid_email(email):
        return err("VALIDATION_ERROR","Please check the highlighted fields.", status=422,
                   details={"fields":[{"field":"email","issue":"invalid_format","message":"Enter a valid email address."}]}, request_id=rid)
    # check existing (case-insensitive)
    existing = get_user_by_email(db, email)
    if existing:
        return err("EMAIL_TAKEN","That email is already registered. Try signing in.", status=409, request_id=rid)
    user = models.User(email=email, name=payload.name.strip(), password_hash=hash_password(payload.password), is_demo=False)
    db.add(user)
    try:
        db.flush()  # get user.id
        profile = models.Profile(user_id=user.id)
        db.add(profile)
        db.commit()
    except IntegrityError:
        db.rollback()
        return err("EMAIL_TAKEN","That email is already registered. Try signing in.", status=409, request_id=rid)
    db.refresh(user)
    token, expires_in = create_access_token(user.id)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": expires_in,
        "user": user_profile_dict(db, user),
    }

@router.post("/login")
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)):
    rid = request.state.request_id
    email = norm_email(payload.email)
    limited = _rate_limit(login_limiter, _client_key(request, email), rid)
    if limited is not None:
        return limited
    if not valid_email(email):
        # don't reveal; but invalid format is validation
        return err("VALIDATION_ERROR","Please check the highlighted fields.", status=422,
                   details={"fields":[{"field":"email","issue":"invalid_format","message":"Enter a valid email address."}]}, request_id=rid)
    user = get_user_by_email(db, email)
    if not user or not verify_password(payload.password, user.password_hash):
        return err("INVALID_CREDENTIALS","Incorrect email or password.", status=401, request_id=rid)
    token, expires_in = create_access_token(user.id)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": expires_in,
        "user": user_profile_dict(db, user),
    }
