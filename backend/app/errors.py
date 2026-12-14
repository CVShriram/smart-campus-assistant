from __future__ import annotations
from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

def err(code: str, message: str, *, status: int, details: dict | None = None, request_id: str = ""):
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message, "details": details or {}, "request_id": request_id}},
    )

def get_request_id(request: Request) -> str:
    rid = getattr(request.state, "request_id", None)
    return rid or ""

async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    rid = get_request_id(request)
    detail = exc.detail
    # allow handlers to raise with dict detail {code,message,details}
    if isinstance(detail, dict) and "code" in detail:
        resp = err(detail["code"], detail.get("message","Error"), status=exc.status_code, details=detail.get("details"), request_id=rid)
        # RFC 9110: a 401 response must advertise the auth scheme (API_CONTRACTS.md).
        if exc.status_code == 401:
            resp.headers["WWW-Authenticate"] = "Bearer"
        return resp
    # map common statuses
    if exc.status_code == 404:
        return err("NOT_FOUND", "Not found.", status=404, request_id=rid)
    if exc.status_code == 405:
        allowed = None
        if exc.headers:
            # Header names are case-insensitive; Starlette may emit "Allow" or "allow".
            for name, value in exc.headers.items():
                if name.lower() == "allow":
                    allowed = value
                    break
        details = {"allowed": [a.strip() for a in allowed.split(",")] } if allowed else {}
        return err("METHOD_NOT_ALLOWED", "Method not allowed.", status=405, details=details, request_id=rid)
    if exc.status_code == 401:
        resp = err("UNAUTHORIZED", "Authentication required.", status=401, request_id=rid)
        resp.headers["WWW-Authenticate"] = "Bearer"
        return resp
    if exc.status_code == 415:
        return err("UNSUPPORTED_MEDIA_TYPE", "Unsupported media type.", status=415, details={"expected":"application/json"}, request_id=rid)
    if exc.status_code == 413:
        return err("PAYLOAD_TOO_LARGE", "Request body too large.", status=413, details={"max_bytes":65536}, request_id=rid)
    return err("BAD_REQUEST", str(detail) if isinstance(detail,str) else "Bad request.", status=exc.status_code, request_id=rid)

def _loc_to_field(loc) -> str:
    parts = [str(p) for p in loc if p not in ("body","query","path")]
    return ".".join(parts) if parts else "body"

async def validation_exception_handler(request: Request, exc: RequestValidationError):
    rid = get_request_id(request)
    # malformed JSON surfaces as a validation error with type json_invalid
    for e in exc.errors():
        if e.get('type') == 'json_invalid':
            return err("BAD_REQUEST", "Malformed JSON body.", status=400, details={}, request_id=rid)
    fields = []
    for e in exc.errors():
        # detect unknown field (extra_forbidden)
        etype = e.get("type","")
        issue = "invalid"
        if etype == "extra_forbidden":
            issue = "unknown_field"
        elif etype in ("missing",):
            issue = "required"
        elif "type_error" in etype or etype.startswith("string_type") or etype.startswith("int_") or etype.startswith("uuid_") or etype.startswith("bool_"):
            issue = "invalid_type"
        elif "too_short" in etype or "too_long" in etype or "greater_than" in etype or "less_than" in etype:
            issue = e.get("type","invalid")
        elif "value_error" in etype:
            issue = "invalid"
        msg = e.get("msg","Invalid value.")
        # make messages friendly
        if issue == "unknown_field":
            msg = "Unknown field."
        elif issue == "required":
            msg = "This field is required."
        # strip Pydantic's "Value error, " prefix
        if isinstance(msg, str) and msg.startswith("Value error, "):
            msg = msg[len("Value error, "):]
        fields.append({"field": _loc_to_field(e.get("loc",[])), "issue": issue, "message": msg})
    code = "VALIDATION_ERROR"
    message = "Please check the highlighted fields."
    return err(code, message, status=422, details={"fields": fields}, request_id=rid)

async def unhandled_exception_handler(request: Request, exc: Exception):
    rid = get_request_id(request)
    # never leak details
    return err("INTERNAL_ERROR", "Something went wrong.", status=500, details={}, request_id=rid)
