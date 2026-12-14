from __future__ import annotations
import uuid
import os
from datetime import datetime, timezone
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy import text

from .config import get_settings
from .errors import http_exception_handler, validation_exception_handler, unhandled_exception_handler, err
from .db import get_engine

# settings may be missing at import time in some environments; validate lazily but fail clearly on first request/startup.
_settings = None
_settings_error = None
try:
    _settings = get_settings()
except Exception as e:
    _settings_error = str(e)

_PROD = bool(_settings and _settings.app_env.lower() in ("production", "prod"))

app = FastAPI(
    title="Smart Campus Assistant API",
    version="0.1.0",
    docs_url=None if _PROD else "/docs",
    redoc_url=None,
    openapi_url=None if _PROD else "/openapi.json",
)

# CORS (origins come only from settings - see config.get_settings)
origins = list(_settings.cors_origins) if _settings else ["http://localhost:5173"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID","X-API-Version","Retry-After"],
)

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
}

@app.middleware("http")
async def add_request_context(request: Request, call_next):
    rid = request.headers.get("X-Request-ID")
    if not rid or not (8 <= len(rid) <= 64) or not all(c.isalnum() or c in '._-' for c in rid):
        rid = uuid.uuid4().hex[:16]
    request.state.request_id = rid

    def decorate(resp):
        resp.headers["X-Request-ID"] = rid
        resp.headers["X-API-Version"] = "1"
        for key, value in _SECURITY_HEADERS.items():
            resp.headers.setdefault(key, value)
        if _PROD:
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        if request.url.path.startswith("/api/") and "cache-control" not in (k.lower() for k in resp.headers.keys()):
            resp.headers["Cache-Control"] = "no-store"
        if request.url.path == "/health":
            resp.headers["Cache-Control"] = "no-store"
        return resp

    # body size guard (Content-Length) - best effort
    cl = request.headers.get("content-length")
    if cl:
        try:
            if int(cl) > 65536:
                return decorate(err("PAYLOAD_TOO_LARGE", "Request body too large.", status=413, details={"max_bytes":65536}, request_id=rid))
        except Exception:
            pass
    # content-type guard for bodies
    if request.method in ("POST","PUT","PATCH"):
        ct = (request.headers.get("content-type") or "").lower()
        if request.headers.get("content-length") not in (None, "0") and ct and not ct.startswith("application/json"):
            return decorate(err("UNSUPPORTED_MEDIA_TYPE", "Unsupported media type.", status=415, details={"expected":"application/json"}, request_id=rid))
    response = await call_next(request)
    return decorate(response)

app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

@app.get("/health")
async def health(request: Request):
    rid = getattr(request.state, "request_id", "")
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
    if _settings_error:
        payload = {
            "status": "degraded", "db": False, "version": os.getenv("APP_VERSION","0.1.0"),
            "commit": os.getenv("APP_COMMIT","local"), "time": now, "api_version": "1",
            "llm": {"configured": bool(os.getenv("GROQ_API_KEY")), "mode": os.getenv("AI_MODE","auto")},
            "error": {"code":"DB_UNAVAILABLE","message":"Database check failed.","details":{},"request_id": rid}
        }
        return JSONResponse(status_code=503, content=payload)
    db_ok = False
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    base = {
        "status": "ok" if db_ok else "degraded",
        "db": db_ok,
        "version": _settings.app_version if _settings else os.getenv("APP_VERSION","0.1.0"),
        "commit": _settings.app_commit if _settings else os.getenv("APP_COMMIT","local"),
        "time": now,
        "api_version": "1",
        "llm": {"configured": bool(os.getenv("GROQ_API_KEY")), "mode": os.getenv("AI_MODE","auto")},
    }
    if db_ok:
        return base
    base["error"] = {"code":"DB_UNAVAILABLE","message":"Database check failed.","details":{},"request_id": rid}
    return JSONResponse(status_code=503, content=base)

# routers
from .routers import auth as auth_router
from .routers import me as me_router
from .routers import skills as skills_router
from .routers import dashboard as dashboard_router
from .routers import deadlines as deadlines_router
from .routers import events as events_router
from .routers import opportunities as opportunities_router
from .routers import teams as teams_router
from .routers import assistant as assistant_router

app.include_router(auth_router.router)
app.include_router(me_router.router)
app.include_router(skills_router.router)
app.include_router(dashboard_router.router)
app.include_router(deadlines_router.router)
app.include_router(events_router.router)
app.include_router(opportunities_router.router)
app.include_router(teams_router.router)
app.include_router(assistant_router.router)
