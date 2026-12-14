from __future__ import annotations
from datetime import datetime, timedelta, timezone
from uuid import UUID
import jwt
from jwt import InvalidTokenError
from passlib.context import CryptContext
from fastapi import Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from .config import get_settings
from .db import get_db
from . import models

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer = HTTPBearer(auto_error=False)

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(password: str, password_hash: str) -> bool:
    try:
        return pwd_context.verify(password, password_hash)
    except Exception:
        return False

def create_access_token(user_id: UUID) -> tuple[str, int]:
    s = get_settings()
    expires_minutes = s.access_token_expire_minutes
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=expires_minutes)
    payload = {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "typ": "access",
        "iss": "smart-campus-assistant",
    }
    token = jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)
    return token, expires_minutes * 60

def _auth_error():
    from fastapi import HTTPException
    raise HTTPException(status_code=401, detail={"code":"UNAUTHORIZED","message":"Authentication required.","details":{}})

def get_current_user(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> models.User:
    if creds is None or not creds.credentials:
        _auth_error()
    token = creds.credentials
    s = get_settings()
    try:
        payload = jwt.decode(
            token,
            s.jwt_secret,
            algorithms=[s.jwt_algorithm],
            options={"require": ["sub", "exp", "iat", "typ", "iss"]},
            issuer="smart-campus-assistant",
            leeway=30,
        )
        if payload.get("typ") != "access":
            _auth_error()
        sub = payload.get("sub")
        user_id = UUID(str(sub))
    except (InvalidTokenError, ValueError, TypeError):
        _auth_error()
    user = db.get(models.User, user_id)
    if not user:
        _auth_error()
    return user
