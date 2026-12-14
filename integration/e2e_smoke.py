#!/usr/bin/env python3
"""End-to-end smoke test for the Smart Campus Assistant demo path.

Runs against a *running* FastAPI backend (stdlib only: urllib, json, argparse).
It exercises the contract path the React app is supposed to drive:

    health -> register -> login -> GET /api/me
      -> profile edit (skills + interests) -> dashboard re-rank proof
      -> POST /api/assistant/ask (live OR labelled fallback)
      -> GET /api/events + register (auto deadline, idempotent)
      -> deadline complete (PATCH) -> GET /api/opportunities + track (idempotent)
      -> GET /api/teams/suggest -> error-envelope spot checks

Exit codes: 0 all checks passed, 1 assertion/transport failure, 2 blocked
(environment prerequisite missing, e.g. DB unreachable or empty seed).

Never prints tokens or passwords. Logs HTTP method/path/status + X-Request-ID.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

PASS = "PASS"
FAIL = "FAIL"
SKIP = "SKIP"
BLOCKED = "BLOCKED"

UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
REDACT_KEYS = {"access_token", "password", "token", "authorization", "password_hash"}

_MISSING = object()

# urllib honours system proxy settings by default; on Windows that can trigger WPAD
# discovery (~2s per request) and make a 3ms API look slow in the smoke report.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #
def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def run_id() -> str:
    return utcnow().strftime("%Y%m%dT%H%M%SZ").lower() + "-" + "".join(
        random.choice("0123456789abcdef") for _ in range(4)
    )


def iso_parse(value: str | None) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def redact(value: Any, depth: int = 0) -> Any:
    """Return a copy safe to print (no tokens/passwords)."""
    if depth > 6:
        return "..."
    if isinstance(value, dict):
        return {
            k: "<redacted>" if k.lower() in REDACT_KEYS else redact(v, depth + 1)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact(v, depth + 1) for v in value[:5]]
    return value


def snippet(value: Any, limit: int = 320) -> str:
    try:
        text = json.dumps(redact(value), ensure_ascii=False)
    except (TypeError, ValueError):
        text = str(value)
    return text if len(text) <= limit else text[:limit] + "..."


class CheckError(AssertionError):
    """A real contract/behaviour failure."""


class Blocked(RuntimeError):
    """Environment prerequisite missing - not a product defect."""


class TransportError(RuntimeError):
    """Could not complete an HTTP call (connection refused, timeout, TLS)."""


def need(cond: bool, message: str) -> None:
    if not cond:
        raise CheckError(message)


def need_keys(obj: Any, keys: list[str], label: str) -> None:
    need(isinstance(obj, dict), f"{label}: expected an object, got {type(obj).__name__}")
    missing = [k for k in keys if k not in obj]
    need(not missing, f"{label}: missing key(s) {missing}; got {sorted(obj.keys())}")


def need_uuid(value: Any, label: str) -> None:
    need(isinstance(value, str) and bool(UUID_RE.match(value)), f"{label}: not a UUID ({value!r})")


# --------------------------------------------------------------------------- #
# HTTP client
# --------------------------------------------------------------------------- #
@dataclass
class Response:
    method: str
    path: str
    status: int
    body: Any
    text: str
    headers: dict[str, str]
    elapsed_ms: int

    @property
    def request_id(self) -> str | None:
        return self.headers.get("x-request-id")


class Api:
    """Thin typed wrapper: bounded retries for idempotent GETs, hard timeouts always."""

    def __init__(self, base_url: str, timeout: float = 30.0, verbose: bool = False) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.verbose = verbose
        self.calls = 0

    def call(
        self,
        method: str,
        path: str,
        *,
        token: str | None = None,
        body: Any = _MISSING,
        timeout: float | None = None,
        retries: int | None = None,
        raw_body: bytes | None = None,
        content_type: str | None = None,
    ) -> Response:
        method = method.upper()
        display = path.split("?")[0]
        if retries is None:
            retries = 2 if method in ("GET", "HEAD") else 1
        attempt = 0
        while True:
            attempt += 1
            try:
                resp = self._once(
                    method,
                    path,
                    token=token,
                    body=body,
                    timeout=timeout,
                    raw_body=raw_body,
                    content_type=content_type,
                )
            except TransportError:
                if attempt < retries:
                    time.sleep(0.3 * attempt)
                    continue
                raise
            retryable = resp.status in (429, 500, 502, 503, 504)
            if retryable and attempt < retries:
                delay = 0.5 * attempt
                retry_after = resp.headers.get("retry-after")
                if retry_after:
                    try:
                        delay = min(max(float(retry_after), 0.0), 2.0)
                    except ValueError:
                        pass
                print(f"    .. {method} {display} -> {resp.status}; retry {attempt}/{retries - 1} in {delay:.1f}s")
                time.sleep(delay)
                continue
            return resp

    def _once(
        self,
        method: str,
        path: str,
        *,
        token: str | None,
        body: Any,
        timeout: float | None,
        raw_body: bytes | None,
        content_type: str | None,
    ) -> Response:
        url = self.base_url + (path if path.startswith("/") else "/" + path)
        headers = {"Accept": "application/json", "User-Agent": "sca-e2e-smoke/1.0"}
        data: bytes | None = None
        if raw_body is not None:
            data = raw_body
            headers["Content-Type"] = content_type or "application/octet-stream"
        elif body is not _MISSING:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"

        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        started = time.perf_counter()
        try:
            # Disable system proxies: auto-detect (WPAD) can add ~2s per request on Windows,
            # which would be measured as false app latency.
            with _OPENER.open(req, timeout=timeout or self.timeout) as raw:
                status = raw.status
                hdrs = {k.lower(): v for k, v in raw.headers.items()}
                payload = raw.read()
        except urllib.error.HTTPError as exc:
            status = exc.code
            hdrs = {k.lower(): v for k, v in (exc.headers or {}).items()}
            payload = exc.read()
        except (urllib.error.URLError, socket.timeout, TimeoutError, ssl.SSLError, ConnectionError) as exc:
            reason = getattr(exc, "reason", exc)
            raise TransportError(f"{method} {path} failed: {reason}") from exc

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        text = payload.decode("utf-8", errors="replace")
        try:
            parsed: Any = json.loads(text) if text.strip() else None
        except json.JSONDecodeError:
            parsed = text
        self.calls += 1
        rid = hdrs.get("x-request-id", "-")
        print(f"    -> {method} {path.split('?')[0]} {status} ({elapsed_ms} ms, rid={rid})")
        if self.verbose:
            print(f"       body: {snippet(parsed)}")
        return Response(method, path, status, parsed, text, hdrs, elapsed_ms)


# --------------------------------------------------------------------------- #
# report + step runner
# --------------------------------------------------------------------------- #
@dataclass
class StepResult:
    status: str
    name: str
    detail: str = ""
    seconds: float = 0.0


@dataclass
class Report:
    rows: list[StepResult] = field(default_factory=list)
    http_calls: int = 0

    def counts(self) -> dict[str, int]:
        out = {PASS: 0, FAIL: 0, SKIP: 0, BLOCKED: 0}
        for row in self.rows:
            out[row.status] = out.get(row.status, 0) + 1
        return out


def run_step(report: Report, name: str, fn: Callable[[], str], *, critical: bool = False) -> bool:
    print(f"\n[{len(report.rows) + 1:02d}] {name}")
    started = time.perf_counter()
    try:
        detail = fn() or ""
        status = PASS
    except Blocked as exc:
        status, detail = BLOCKED, str(exc)
    except CheckError as exc:
        status, detail = FAIL, str(exc)
    except TransportError as exc:
        status, detail = FAIL, str(exc)
    except Exception as exc:  # noqa: BLE001 - report unexpected harness errors clearly
        status, detail = FAIL, f"unexpected {type(exc).__name__}: {exc}"
    elapsed = time.perf_counter() - started
    report.rows.append(StepResult(status, name, detail, elapsed))
    print(f"  {status}" + (f" - {detail}" if detail else "") + f"  [{elapsed:.2f}s]")
    return status == PASS


# --------------------------------------------------------------------------- #
# shared state
# --------------------------------------------------------------------------- #
@dataclass
class Ctx:
    api: Api
    run: str
    email: str
    password: str
    name: str
    token: str | None = None
    user_id: str | None = None
    baseline: dict[str, dict[str, Any]] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)
    opportunities: list[dict[str, Any]] = field(default_factory=list)
    known_titles: set[str] = field(default_factory=set)
    registered_event_id: str | None = None
    registration_deadline_id: str | None = None
    tracked_opportunity_id: str | None = None
    tracking_deadline_id: str | None = None


def auth_headers(ctx: Ctx) -> str:
    need(bool(ctx.token), "no access token available (login step did not run)")
    return ctx.token  # type: ignore[return-value]


def envelope_code(resp: Response) -> str | None:
    if isinstance(resp.body, dict) and isinstance(resp.body.get("error"), dict):
        return resp.body["error"].get("code")
    return None


def need_error(resp: Response, status: int, code: str, label: str) -> None:
    need(
        resp.status == status,
        f"{label}: expected HTTP {status} {code}, got {resp.status} body={snippet(resp.body)}",
    )
    need(
        envelope_code(resp) == code,
        f"{label}: expected error.code={code!r}, got {envelope_code(resp)!r} body={snippet(resp.body)}",
    )
    err = resp.body["error"]
    need(isinstance(err.get("message"), str) and err["message"], f"{label}: missing human message")
    need(isinstance(err.get("details"), dict), f"{label}: error.details must be an object")
    need(bool(err.get("request_id")), f"{label}: error.request_id missing")
    need(
        resp.headers.get("x-request-id") == err.get("request_id"),
        f"{label}: error.request_id != X-Request-ID header",
    )


def ranked_index(items: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for pos, item in enumerate(items):
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            out[item["id"]] = {
                "id": item["id"],
                "title": item.get("title"),
                "score": item.get("score"),
                "rank": pos + 1,
                "required_skills": item.get("required_skills") or [],
                "reasons": item.get("reasons") or [],
            }
    return out


# --------------------------------------------------------------------------- #
# steps
# --------------------------------------------------------------------------- #
def step_health(ctx: Ctx) -> str:
    resp = ctx.api.call("GET", "/health")
    if resp.status == 503:
        code = envelope_code(resp)
        raise Blocked(
            "backend is up but the database is not reachable "
            f"(HTTP 503 code={code}). Set DATABASE_URL to a migrated+seeded Postgres and restart uvicorn. "
            f"body={snippet(resp.body)}"
        )
    need(resp.status == 200, f"/health: expected 200, got {resp.status} body={snippet(resp.body)}")
    body = resp.body
    need_keys(body, ["status", "db", "version", "api_version", "llm"], "/health")
    need(body["status"] == "ok", f"/health status={body.get('status')!r} (expected 'ok')")
    need(body["db"] is True, f"/health db={body.get('db')!r} - DB probe failed")
    need(body["api_version"] == "1", f"/health api_version={body.get('api_version')!r} (expected '1')")
    need(resp.headers.get("x-api-version") == "1", "response header X-API-Version missing/!= 1")
    need(resp.headers.get("cache-control") == "no-store", "/health must be Cache-Control: no-store")
    llm = body.get("llm") or {}
    return (
        f"db=true version={body.get('version')} llm.configured={llm.get('configured')} "
        f"mode={llm.get('mode')} (llm off => assistant must answer in labelled fallback mode)"
    )


def step_register(ctx: Ctx) -> str:
    body = {"name": ctx.name, "email": ctx.email, "password": ctx.password}
    resp = ctx.api.call("POST", "/api/auth/register", body=body)
    need(resp.status == 201, f"register: expected 201, got {resp.status} body={snippet(resp.body)}")
    need_keys(resp.body, ["access_token", "token_type", "expires_in", "user"], "register")
    need(resp.body["token_type"] == "bearer", f"register.token_type={resp.body['token_type']!r}")
    need(isinstance(resp.body["expires_in"], int) and resp.body["expires_in"] > 0, "register.expires_in invalid")
    user = resp.body["user"]
    need_keys(user, ["id", "name", "email", "year", "department", "bio", "skills", "interests", "is_demo", "created_at"], "register.user")
    need_uuid(user["id"], "register.user.id")
    need(user["email"] == ctx.email, f"register.user.email={user['email']!r} (expected lower-cased {ctx.email!r})")
    need(user["skills"] == [], f"fresh user must start with no skills, got {user['skills']}")
    need(user["interests"] == [], f"fresh user must start with no interests, got {user['interests']}")
    need(user["is_demo"] is False, f"registered user is_demo={user['is_demo']!r} (expected false)")

    dup = ctx.api.call("POST", "/api/auth/register", body=body)
    need_error(dup, 409, "EMAIL_TAKEN", "duplicate register")

    weak = ctx.api.call(
        "POST",
        "/api/auth/register",
        body={"name": "X", "email": f"weak.{ctx.run}@campus.example.edu", "password": "1"},
    )
    need_error(weak, 422, "VALIDATION_ERROR", "short-password register")
    fields = weak.body["error"]["details"].get("fields") or []
    need(any(f.get("field") == "password" for f in fields), f"422 details.fields must name 'password', got {fields}")

    ctx.user_id = user["id"]
    ctx.token = resp.body["access_token"]
    return f"201 created user {user['id']} (duplicate=409 EMAIL_TAKEN, weak password=422)"


def step_login(ctx: Ctx) -> str:
    resp = ctx.api.call("POST", "/api/auth/login", body={"email": ctx.email, "password": ctx.password})
    need(resp.status == 200, f"login: expected 200, got {resp.status} body={snippet(resp.body)}")
    need_keys(resp.body, ["access_token", "token_type", "expires_in", "user"], "login")
    need(resp.body["user"]["id"] == ctx.user_id, "login returned a different user id than register")
    ctx.token = resp.body["access_token"]

    bad = ctx.api.call("POST", "/api/auth/login", body={"email": ctx.email, "password": ctx.password + "-wrong"})
    need_error(bad, 401, "INVALID_CREDENTIALS", "wrong-password login")
    need("access_token" not in json.dumps(bad.body), "failed login must not return a token")
    return "200 token for registered user; wrong password = 401 INVALID_CREDENTIALS (no account oracle)"


def step_me(ctx: Ctx) -> str:
    token = auth_headers(ctx)
    resp = ctx.api.call("GET", "/api/me", token=token)
    need(resp.status == 200, f"/api/me: expected 200, got {resp.status} body={snippet(resp.body)}")
    me = resp.body
    need_keys(me, ["id", "name", "email", "year", "department", "bio", "skills", "interests", "is_demo", "created_at"], "/api/me")
    need(me["id"] == ctx.user_id, "/api/me returned a different id than the JWT subject")
    need(me["email"] == ctx.email, f"/api/me email={me['email']!r}")
    need(isinstance(me["skills"], list) and isinstance(me["interests"], list), "/api/me skills/interests must be arrays")
    need(resp.headers.get("cache-control") == "no-store", "authenticated response must be Cache-Control: no-store")
    need(bool(resp.request_id), "response missing X-Request-ID header")

    anon = ctx.api.call("GET", "/api/me")
    need_error(anon, 401, "UNAUTHORIZED", "unauthenticated /api/me")
    need(
        "bearer" in (anon.headers.get("www-authenticate") or "").lower(),
        "401 must send WWW-Authenticate: Bearer",
    )
    tampered = ctx.api.call("GET", "/api/me", token=token[:-3] + "xyz")
    need_error(tampered, 401, "UNAUTHORIZED", "tampered token")
    return "flat UserProfile shape OK; no token = 401 UNAUTHORIZED + WWW-Authenticate; tampered token = 401"


def step_baseline(ctx: Ctx) -> str:
    token = auth_headers(ctx)
    ev = ctx.api.call("GET", "/api/events?limit=50", token=token)
    op = ctx.api.call("GET", "/api/opportunities?limit=50", token=token)
    dl = ctx.api.call("GET", "/api/deadlines?status=all&limit=50", token=token)
    for name, resp in (("events", ev), ("opportunities", op), ("deadlines", dl)):
        need(resp.status == 200, f"GET /api/{name}: expected 200, got {resp.status} body={snippet(resp.body)}")
        need_keys(resp.body, ["items", "meta"], f"/api/{name}")
        need(isinstance(resp.body["items"], list), f"/api/{name}.items must be an array")
        meta = resp.body["meta"]
        need_keys(meta, ["computed_at", "total", "returned", "limit", "offset", "has_more", "filters", "weights", "sample_content"], f"/api/{name}.meta")
        need_keys(meta["weights"], ["ranked", "urgency", "team"], f"/api/{name}.meta.weights")
    need(ev.body["items"], "events list is empty: seeded catalogue missing or all rows in the past - reseed (see integration/README.md)")
    need(op.body["items"], "opportunities list is empty: seeded catalogue missing or all rows in the past - reseed")
    need(dl.body["items"] == [], f"fresh user must own no deadlines, got {len(dl.body['items'])}")
    need(ev.body["meta"]["weights"] == op.body["meta"]["weights"], "weights bundle differs between /api/events and /api/opportunities")
    need(ev.body["meta"]["weights"] == dl.body["meta"]["weights"], "weights bundle differs between /api/events and /api/deadlines")

    ctx.events = ev.body["items"]
    ctx.opportunities = op.body["items"]
    ctx.baseline = ranked_index(ctx.events + ctx.opportunities)
    for row in ctx.events + ctx.opportunities:
        if row.get("title"):
            ctx.known_titles.add(row["title"])
    return (
        f"{len(ctx.events)} events, {len(ctx.opportunities)} opportunities ranked; "
        f"weights identical across 3 list endpoints; empty deadlines = 200 (not 404)"
    )


def step_profile_edit(ctx: Ctx) -> str:
    token = auth_headers(ctx)

    add = ctx.api.call("POST", "/api/me/skills", token=token, body={"skill": "Flutter"})
    need(add.status == 200, f"POST /api/me/skills: expected 200, got {add.status} body={snippet(add.body)}")
    need_keys(add.body, ["skills", "interests", "id"], "POST /api/me/skills")
    need("Flutter" in add.body["skills"], f"Flutter not added, got {add.body['skills']}")
    need(add.body["skills"] == sorted(add.body["skills"]), f"skills must be alphabetical, got {add.body['skills']}")

    update = ctx.api.call(
        "PUT",
        "/api/me/profile",
        token=token,
        body={
            "year": 3,
            "department": "CSE",
            "bio": "Integration smoke profile.",
            "skills": ["Python", "SQL", "reactjs", "Flutter", "Git"],
            "interests": ["Hackathons", "ai"],
        },
    )
    need(update.status == 200, f"PUT /api/me/profile: expected 200, got {update.status} body={snippet(update.body)}")
    prof = update.body
    need_keys(prof, ["id", "name", "email", "year", "department", "bio", "skills", "interests", "is_demo", "created_at"], "PUT /api/me/profile")
    need(prof["year"] == 3 and prof["department"] == "CSE", f"year/department not persisted: {prof['year']!r}/{prof['department']!r}")
    need("React" in prof["skills"], f"alias reactjs was not canonicalized to React: {prof['skills']}")
    need(prof["skills"] == sorted(prof["skills"]), f"skills must be alphabetical: {prof['skills']}")
    need(len(prof["skills"]) == len(set(prof["skills"])), f"skills must be deduped: {prof['skills']}")
    need(prof["interests"] == ["ai", "hackathons"], f"interests must be normalized+sorted, got {prof['interests']}")

    unknown = ctx.api.call("PUT", "/api/me/profile", token=token, body={"skills": ["Kotlin"]})
    need_error(unknown, 422, "UNKNOWN_SKILL", "unknown skill")
    need(
        "Kotlin" in (unknown.body["error"]["details"].get("skills") or []),
        f"UNKNOWN_SKILL details must list 'Kotlin', got {snippet(unknown.body)}",
    )

    extra = ctx.api.call("PUT", "/api/me/profile", token=token, body={"nickname": "ace"})
    need_error(extra, 422, "VALIDATION_ERROR", "unknown body field")
    fields = extra.body["error"]["details"].get("fields") or []
    need(any(f.get("issue") == "unknown_field" for f in fields), f"unknown field must be flagged unknown_field, got {fields}")

    blank = ctx.api.call("POST", "/api/me/skills", token=token, body={"skill": ""})
    need_error(blank, 422, "VALIDATION_ERROR", "blank skill")

    ctx.known_titles.add(prof["name"])
    return "Flutter added via POST /api/me/skills; PUT /api/me/profile persisted skills+interests (reactjs->React); unknown skill/field/blank = 422"


def step_rerank(ctx: Ctx) -> str:
    token = auth_headers(ctx)
    dash = ctx.api.call("GET", "/api/dashboard", token=token)
    need(dash.status == 200, f"GET /api/dashboard: expected 200, got {dash.status} body={snippet(dash.body)}")
    body = dash.body
    need_keys(body, ["user", "deadlines", "events", "opportunities", "team_asks", "counts", "meta"], "/api/dashboard")
    need_keys(body["counts"], ["deadlines_open", "events_ranked", "opportunities_ranked", "registrations"], "/api/dashboard.counts")
    need_keys(body["meta"], ["computed_at", "limits", "weights", "sample_content"], "/api/dashboard.meta")
    need("Flutter" in (body["user"].get("skills") or []), f"dashboard.user.skills does not include Flutter: {body['user'].get('skills')}")
    need(len(body["events"]) <= 5, f"dashboard.events must be top 5, got {len(body['events'])}")
    need(len(body["opportunities"]) <= 5, f"dashboard.opportunities must be top 5, got {len(body['opportunities'])}")
    need(len(body["team_asks"]) <= 2, f"dashboard.team_asks must be <= 2, got {len(body['team_asks'])}")

    after = ranked_index(body["events"] + body["opportunities"])
    changed: list[str] = []
    moved_up: list[str] = []
    for item_id, now_item in after.items():
        before = ctx.baseline.get(item_id)
        if not before or not isinstance(now_item["score"], (int, float)) or not isinstance(before["score"], (int, float)):
            continue
        delta = round(now_item["score"] - before["score"], 2)
        if delta >= 0.5:
            changed.append(f"{now_item['title']}: {before['score']} -> {now_item['score']} (+{delta})")
        if now_item["rank"] < before["rank"]:
            moved_up.append(f"{now_item['title']}: rank {before['rank']} -> {now_item['rank']}")
    need(changed, "profile edit did not raise any ranked score by >=0.5 (ranking is not profile-driven)")

    flutter_changed = [c for c in changed if "flutter" in c.lower()]
    need(
        bool(flutter_changed),
        "no Flutter-relevant item score increased after adding Flutter - the demo re-rank proof fails. "
        f"Score changes seen: {changed[:6]}",
    )

    event_ids = {e["id"] for e in ctx.events}
    baseline_top_events = min(
        (v for v in ctx.baseline.values() if v["id"] in event_ids),
        key=lambda r: r["rank"],
        default=None,
    )
    after_top_events = body["events"][0]["id"] if body["events"] else None
    top1_changed = bool(baseline_top_events and after_top_events and baseline_top_events["id"] != after_top_events)
    need(
        top1_changed or moved_up,
        "no top-1 change and no rank improvements after the profile edit - re-rank is not visible",
    )

    # Same ranking module: dashboard slices must carry the same scores as the list endpoints.
    ev = ctx.api.call("GET", "/api/events?limit=50", token=token)
    op = ctx.api.call("GET", "/api/opportunities?limit=50", token=token)
    need(ev.status == 200 and op.status == 200, "list endpoints failed after profile edit")
    list_scores = {i["id"]: i["score"] for i in ev.body["items"] + op.body["items"] if isinstance(i.get("id"), str)}
    mismatched = [
        f"{i['title']}: dashboard={i['score']} list={list_scores.get(i['id'])}"
        for i in body["events"] + body["opportunities"]
        if isinstance(i.get("score"), (int, float)) and abs(i["score"] - list_scores.get(i["id"], -999)) > 0.01
    ]
    need(not mismatched, f"dashboard score != list endpoint score for {mismatched[:3]} (not one ranking module)")
    need(
        body["meta"]["weights"] == ev.body["meta"]["weights"] == op.body["meta"]["weights"],
        "dashboard meta.weights differs from list endpoints",
    )
    ctx.events = ev.body["items"]
    ctx.opportunities = op.body["items"]

    summary = "; ".join(changed[:3])
    rank_note = "; ".join(moved_up[:2]) or (
        f"top-1 changed: {baseline_top_events['title'] if baseline_top_events else '?'} -> "
        f"{body['events'][0]['title'] if body['events'] else '?'}"
    )
    return f"{len(changed)} score increase(s) [{summary}]; {rank_note}; dashboard scores == list scores"


def step_assistant(ctx: Ctx) -> str:
    token = auth_headers(ctx)
    resp = ctx.api.call(
        "POST",
        "/api/assistant/ask",
        token=token,
        body={"question": "What should I focus on this week?"},
        timeout=max(ctx.api.timeout, 60.0),
        retries=1,
    )
    need(resp.status == 200, f"POST /api/assistant/ask: expected 200, got {resp.status} body={snippet(resp.body)}")
    ans = resp.body
    need_keys(ans, ["answer_text", "mode", "citations", "cards", "why_you", "meta"], "/api/assistant/ask")
    need(isinstance(ans["answer_text"], str) and ans["answer_text"].strip(), "answer_text is empty")
    need(len(ans["answer_text"]) <= 1200, f"answer_text exceeds 1200 chars ({len(ans['answer_text'])})")
    need(ans["mode"] in ("live", "cached", "fallback"), f"mode={ans['mode']!r} not in live|cached|fallback")
    for key in ("citations", "cards", "why_you"):
        need(isinstance(ans[key], list), f"{key} must be an array, got {type(ans[key]).__name__}")
    meta = ans["meta"]
    need_keys(meta, ["label", "fallback_reason", "refusal", "cached", "latency_ms", "provider_request_id"], "assistant.meta")
    need(meta["label"] in ("live answer", "cached answer", "offline answer"), f"meta.label={meta['label']!r} invalid")
    need(isinstance(meta["refusal"], bool), "meta.refusal must be a boolean")
    need(isinstance(meta["latency_ms"], int), "meta.latency_ms must be an integer")
    need(meta["provider_request_id"] is None or isinstance(meta["provider_request_id"], str), "meta.provider_request_id must be string|null")

    expected_label = {"live": "live answer", "cached": "cached answer", "fallback": "offline answer"}[ans["mode"]]
    need(meta["label"] == expected_label, f"mode={ans['mode']} must pair with meta.label={expected_label!r}, got {meta['label']!r}")
    if ans["mode"] == "fallback":
        need(meta["fallback_reason"], "fallback mode must set meta.fallback_reason")
    if ans["mode"] == "cached":
        need(meta["cached"] is True, "cached mode must set meta.cached=true")

    for cit in ans["citations"]:
        need_keys(cit, ["type", "id", "name", "date"], "assistant.citations[]")
        need(cit["type"] in ("deadline", "event", "opportunity", "profile"), f"citation.type={cit['type']!r} invalid")
        need(isinstance(cit["name"], str) and cit["name"], "citation.name must be a non-empty string")
        if cit.get("date") is not None:
            need(bool(re.match(r"^\d{4}-\d{2}-\d{2}$", cit["date"])), f"citation.date={cit['date']!r} not YYYY-MM-DD")

    if ans["mode"] in ("live", "cached") and ans["citations"]:
        cited = {c["name"] for c in ans["citations"] if c.get("type") != "profile"}
        known = {t for t in ctx.known_titles if t}
        need(cited & known, f"no citation names a real row from earlier calls; cited={sorted(cited)[:4]}")
        dates_in_text = set(DATE_RE.findall(ans["answer_text"]))
        citation_dates = {c.get("date") for c in ans["citations"] if c.get("date")}
        invented = dates_in_text - citation_dates
        need(not invented, f"answer_text contains dates absent from citations (fabrication risk): {sorted(invented)}")

    empty = ctx.api.call("POST", "/api/assistant/ask", token=token, body={"question": ""})
    need_error(empty, 422, "VALIDATION_ERROR", "empty assistant question")

    llm = "live" if ans["mode"] != "fallback" else f"fallback({meta['fallback_reason']})"
    return (
        f"mode={ans['mode']} label={meta['label']!r} citations={len(ans['citations'])} cards={len(ans['cards'])} "
        f"latency={meta['latency_ms']}ms llm={llm}; empty question=422"
    )


def step_event_register(ctx: Ctx) -> str:
    token = auth_headers(ctx)
    now = utcnow()
    candidates = [e for e in ctx.events if isinstance(e.get("id"), str) and not e.get("is_registered")]
    open_candidates = [e for e in candidates if (iso_parse(e.get("registration_deadline")) or now + timedelta(days=1)) > now]
    need(open_candidates, "no event with an open registration window found - reseed with a current SEED_REFERENCE_NOW")
    event = open_candidates[0]
    ctx.registered_event_id = event["id"]

    first = ctx.api.call("POST", f"/api/events/{event['id']}/register", token=token, body={})
    need(first.status == 200, f"event register: expected 200, got {first.status} body={snippet(first.body)}")
    need_keys(first.body, ["registration", "deadline", "created", "already_registered", "event"], "event register")
    reg, deadline = first.body["registration"], first.body["deadline"]
    need_keys(reg, ["id", "source_type", "source_id", "status", "created_at"], "event register.registration")
    need(reg["status"] == "registered", f"registration.status={reg['status']!r}")
    need(reg["source_id"] == event["id"], "registration.source_id mismatch")
    need(deadline["entity"] == "deadline", "register response deadline.entity != 'deadline'")
    need(deadline["type"] == "registration", f"auto deadline type={deadline['type']!r} (expected 'registration')")
    need(deadline["source_type"] == "event" and deadline["source_id"] == event["id"], "auto deadline source mismatch")
    need(deadline["title"].startswith("Registration: "), f"deadline title={deadline['title']!r} must start with 'Registration: '")
    need(deadline["status"] == "open", f"auto deadline status={deadline['status']!r}")
    need(isinstance(deadline["urgency"]["value"], (int, float)) and deadline["urgency"]["value"] > 0, "auto deadline urgency.value missing")
    need(1 <= len(deadline.get("reasons") or []) <= 3, f"deadline reasons must be 1-3, got {deadline.get('reasons')}")
    need(first.body["created"] is True and first.body["already_registered"] is False, "first registration must report created=true")
    ctx.registration_deadline_id = deadline["id"]
    ctx.known_titles.add(deadline["title"])

    second = ctx.api.call("POST", f"/api/events/{event['id']}/register", token=token, body={})
    need(second.status == 200, f"repeat register: expected 200 (idempotent), got {second.status} body={snippet(second.body)}")
    need(second.body["created"] is False and second.body["already_registered"] is True, "repeat register must report created=false/already_registered=true")
    need(second.body["registration"]["id"] == reg["id"], "repeat register created a second registration row")
    need(second.body["deadline"]["id"] == deadline["id"], "repeat register created a second deadline row")

    missing = ctx.api.call("POST", "/api/events/00000000-0000-4000-8000-999999999999/register", token=token, body={})
    need_error(missing, 404, "EVENT_NOT_FOUND", "register unknown event")
    return (
        f"registered '{event['title']}' -> deadline '{deadline['title']}' (urgency {deadline['urgency']['value']}); "
        "repeat call idempotent (same registration+deadline ids); unknown id = 404 EVENT_NOT_FOUND"
    )


def step_deadline_complete(ctx: Ctx) -> str:
    token = auth_headers(ctx)
    need(bool(ctx.registration_deadline_id), "no auto-created deadline from the event registration step")
    deadline_id = ctx.registration_deadline_id

    listing = ctx.api.call("GET", "/api/deadlines?status=open&limit=50", token=token)
    need(listing.status == 200, f"GET /api/deadlines: expected 200, got {listing.status}")
    row = next((i for i in listing.body["items"] if i.get("id") == deadline_id), None)
    need(row is not None, "auto-created deadline does not appear in GET /api/deadlines?status=open")
    need_keys(row["urgency"], ["value", "components", "computed_at"], "deadline.urgency")
    need_keys(row["urgency"]["components"], ["days_left", "type_weight", "load", "open_items"], "deadline.urgency.components")
    need(1 <= len(row.get("reasons") or []) <= 3, f"deadline reasons must be 1-3: {row.get('reasons')}")

    done = ctx.api.call("PATCH", f"/api/deadlines/{deadline_id}", token=token, body={"status": "done"})
    need(done.status == 200, f"PATCH /api/deadlines/{{id}}: expected 200, got {done.status} body={snippet(done.body)}")
    need(done.body["status"] == "done", f"patched deadline status={done.body['status']!r}")
    need(isinstance(done.body["urgency"]["value"], (int, float)), "PATCH response urgency.value missing (must recompute on read)")

    done_list = ctx.api.call("GET", "/api/deadlines?status=done&limit=50", token=token)
    open_list = ctx.api.call("GET", "/api/deadlines?status=open&limit=50", token=token)
    need(any(i["id"] == deadline_id for i in done_list.body["items"]), "completed deadline missing from status=done list")
    need(all(i["id"] != deadline_id for i in open_list.body["items"]), "completed deadline still appears in status=open list")

    unknown = ctx.api.call("PATCH", "/api/deadlines/11111111-1111-4111-8111-111111111111", token=token, body={"status": "done"})
    need_error(unknown, 404, "DEADLINE_NOT_FOUND", "patch unknown deadline")
    invalid = ctx.api.call("PATCH", "/api/deadlines/not-a-uuid", token=token, body={"status": "done"})
    need_error(invalid, 422, "VALIDATION_ERROR", "patch invalid deadline id")
    return (
        "deadline created through the register seam, visible with urgency components, completed via PATCH "
        "(status=done in done list, gone from open); unknown id=404, bad uuid=422. "
        "NOTE: POST /api/deadlines does not exist in contract v1 (manual create = S-03 out of scope)"
    )


def step_opportunity_track(ctx: Ctx) -> str:
    token = auth_headers(ctx)
    opps = [o for o in ctx.opportunities if isinstance(o.get("id"), str) and o.get("deadline_at")]
    need(opps, "no opportunity with a deadline_at found - track requires a real deadline (409 NO_DEADLINE_TO_TRACK otherwise)")
    opp = opps[0]
    ctx.tracked_opportunity_id = opp["id"]

    first = ctx.api.call("POST", f"/api/opportunities/{opp['id']}/track", token=token, body={})
    need(first.status == 200, f"opportunity track: expected 200, got {first.status} body={snippet(first.body)}")
    need_keys(first.body, ["registration", "deadline", "created", "already_tracked", "opportunity"], "opportunity track")
    reg, deadline = first.body["registration"], first.body["deadline"]
    need(reg["status"] == "tracked", f"tracking status={reg['status']!r} (expected 'tracked')")
    need(deadline["type"] == "application", f"auto deadline type={deadline['type']!r} (expected 'application')")
    need(deadline["title"].startswith("Application: "), f"deadline title={deadline['title']!r} must start with 'Application: '")
    need(deadline["source_type"] == "opportunity", "auto deadline source_type must be 'opportunity'")
    need(first.body["created"] is True, "first track must report created=true")
    ctx.tracking_deadline_id = deadline["id"]
    ctx.known_titles.add(deadline["title"])

    second = ctx.api.call("POST", f"/api/opportunities/{opp['id']}/track", token=token, body={})
    need(second.status == 200, f"repeat track: expected 200, got {second.status}")
    need(second.body["already_tracked"] is True and second.body["created"] is False, "repeat track must report already_tracked=true")
    need(second.body["registration"]["id"] == reg["id"], "repeat track created a second tracking row")
    need(second.body["deadline"]["id"] == deadline["id"], "repeat track created a second deadline row")

    unknown = ctx.api.call("POST", "/api/opportunities/11111111-1111-4111-8111-111111111111/track", token=token, body={})
    need_error(unknown, 404, "OPPORTUNITY_NOT_FOUND", "track unknown opportunity")
    return (
        f"tracked '{opp['title']}' -> deadline '{deadline['title']}'; repeat idempotent; "
        "unknown id = 404 OPPORTUNITY_NOT_FOUND"
    )


def step_team(ctx: Ctx) -> str:
    token = auth_headers(ctx)
    target = next((o for o in ctx.opportunities if o.get("kind") == "competition"), None)
    target_type = "opportunity"
    if target is None:
        target = ctx.events[0] if ctx.events else None
        target_type = "event"
    need(target is not None, "no event/opportunity available as a team target")

    qs = urllib.parse.urlencode({"target_id": target["id"], "target_type": target_type})
    resp = ctx.api.call("GET", f"/api/teams/suggest?{qs}", token=token)
    need(resp.status == 200, f"GET /api/teams/suggest: expected 200, got {resp.status} body={snippet(resp.body)}")
    body = resp.body
    need_keys(
        body,
        ["target", "user", "team", "covered_skills", "missing_skills", "initial_missing_skills", "peers", "gains", "message", "meta"],
        "/api/teams/suggest",
    )
    need_keys(body["target"], ["id", "entity", "title", "required_skills"], "teams.target")
    need_keys(body["user"], ["skills"], "teams.user")
    need_keys(body["team"], ["skills"], "teams.team")
    need_keys(body["meta"], ["computed_at", "weights", "limit", "sample_content"], "teams.meta")
    need(isinstance(body["peers"], list) and len(body["peers"]) <= 3, f"peers must be 0-3, got {len(body['peers'])}")
    required = set(body["target"]["required_skills"])
    covered = set(body["covered_skills"])
    missing = set(body["missing_skills"])
    need(missing <= required, f"missing_skills not a subset of target.required_skills: {sorted(missing - required)}")
    need(not (missing & covered), f"a skill listed both covered and missing: {sorted(missing & covered)}")
    need(set(body["team"]["skills"]) >= covered, "team.skills must include every covered skill")
    for peer in body["peers"]:
        need_keys(peer, ["id", "name", "summary", "year", "department", "skills", "covers", "gain", "contribution", "reason", "is_sample"], "teams.peers[]")
        need(peer["contribution"] in ("gap_filler", "complementary"), f"peer.contribution={peer['contribution']!r} invalid")
        need(isinstance(peer["gain"], (int, float)), "peer.gain must be numeric")
        need(isinstance(peer["reason"], str) and peer["reason"], "peer.reason must be a non-empty string")
        need(set(peer["covers"]) <= required, f"peer covers skills outside the target: {sorted(set(peer['covers']) - required)}")
    if body["missing_skills"]:
        need(
            body["message"] == f"{len(body['missing_skills'])} skill(s) still missing: " + ", ".join(body["missing_skills"]),
            f"unexpected teams.message={body['message']!r}",
        )
    else:
        need(body["message"] == "Team coverage complete.", f"unexpected teams.message={body['message']!r}")

    unknown = ctx.api.call("GET", "/api/teams/suggest?target_id=11111111-1111-4111-8111-111111111111", token=token)
    need_error(unknown, 404, "TEAM_TARGET_NOT_FOUND", "team target unknown")
    no_param = ctx.api.call("GET", "/api/teams/suggest", token=token)
    need_error(no_param, 422, "VALIDATION_ERROR", "team suggest without target_id")

    gaps = ", ".join(body["missing_skills"]) or "none"
    return (
        f"target='{body['target']['title']}' peers={len(body['peers'])} covered={len(covered)} "
        f"missing={gaps}; unknown target=404, no target_id=422"
    )


def step_error_contract(ctx: Ctx) -> str:
    token = auth_headers(ctx)
    unknown = ctx.api.call("GET", "/api/does-not-exist", token=token)
    need_error(unknown, 404, "NOT_FOUND", "unknown route")

    bad_enum = ctx.api.call("GET", "/api/events?type=bogus", token=token)
    need_error(bad_enum, 422, "VALIDATION_ERROR", "invalid event type filter")

    no_store = ctx.api.call("GET", "/api/dashboard", token=token)
    need(no_store.status == 200, f"/api/dashboard: expected 200, got {no_store.status}")
    need(no_store.headers.get("cache-control") == "no-store", "authenticated /api responses must be no-store")
    need(no_store.headers.get("x-api-version") == "1", "missing X-API-Version header")
    need(no_store.body["meta"]["sample_content"] is True, "dashboard meta.sample_content must be true (synthetic data labelling)")

    wrong_verb = ctx.api.call("PUT", "/health", body={})
    need_error(wrong_verb, 405, "METHOD_NOT_ALLOWED", "PUT /health")
    allowed = wrong_verb.body["error"]["details"].get("allowed") or []
    need("GET" in allowed, f"405 details.allowed must list GET, got {allowed}")

    wrong_type = ctx.api.call(
        "POST",
        "/api/auth/login",
        raw_body=b'{"email":"x@y.z","password":"abcdefgh"}',
        content_type="text/plain",
    )
    need_error(wrong_type, 415, "UNSUPPORTED_MEDIA_TYPE", "non-JSON body")

    skills = ctx.api.call("GET", "/api/skills", token=token)
    need(skills.status == 200, f"GET /api/skills: expected 200, got {skills.status}")
    need_keys(skills.body, ["items", "meta"], "/api/skills")
    names = [s.get("canonical_name") for s in skills.body["items"]]
    need(len(names) >= 12, f"canonical skill catalogue too small: {len(names)}")
    need(names == sorted(names), "skill catalogue must be sorted by canonical_name")
    need(skills.headers.get("cache-control", "").startswith("private"), "/api/skills must be Cache-Control: private, max-age=300")
    return (
        f"error envelope + request-id echo verified for 404/422/405/415; skill catalogue has {len(names)} canonical names "
        "(>=12 required) and is sorted"
    )


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Smart Campus Assistant demo-path E2E smoke test")
    parser.add_argument("--base-url", default=os.environ.get("API_BASE_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--timeout", type=float, default=float(os.environ.get("E2E_TIMEOUT_SECONDS", "30")))
    parser.add_argument("--email", default=os.environ.get("E2E_EMAIL", ""))
    parser.add_argument("--password", default=os.environ.get("E2E_PASSWORD", "DemoPass!123"))
    parser.add_argument("--verbose", action="store_true", default=os.environ.get("E2E_VERBOSE") == "1")
    args = parser.parse_args(argv)

    run = run_id()
    email = (args.email or f"fresh.qa+{run}@campus.example.edu").lower()
    ctx = Ctx(
        api=Api(args.base_url, timeout=args.timeout, verbose=args.verbose),
        run=run,
        email=email,
        password=args.password,
        name=f"Fresh QA {run[-4:]}",
    )

    print("Smart Campus Assistant - E2E demo-path smoke")
    print(f"  target      : {args.base_url}")
    print(f"  run id      : {run}")
    print(f"  test user   : {email}")
    print(f"  timeout     : {args.timeout:.0f}s per call (idempotent GETs retried once on 429/5xx)")
    print("  secrets     : never printed (tokens redacted, status codes + X-Request-ID only)")

    report = Report()
    steps: list[tuple[str, Callable[[Ctx], str], bool]] = [
        ("GET /health (liveness + DB + API version)", step_health, True),
        ("POST /api/auth/register (201 + validation + duplicate)", step_register, True),
        ("POST /api/auth/login (200 + invalid credentials)", step_login, True),
        ("GET /api/me (profile shape + 401 guards)", step_me, True),
        ("Baseline ranked payloads (events/opportunities/deadlines)", step_baseline, True),
        ("Profile edit: skills + interests (contract routes)", step_profile_edit, True),
        ("Dashboard re-rank after profile edit (same user)", step_rerank, True),
        ("POST /api/assistant/ask (live or labelled fallback)", step_assistant, False),
        ("GET /api/events + POST register (auto deadline, idempotent)", step_event_register, False),
        ("Deadline lifecycle: list -> PATCH done -> 404/422", step_deadline_complete, False),
        ("GET /api/opportunities + POST track (auto deadline, idempotent)", step_opportunity_track, False),
        ("GET /api/teams/suggest (missing-skill team)", step_team, False),
        ("Error envelope + header spot checks", step_error_contract, False),
    ]

    halted = False
    for name, fn, critical in steps:
        if halted:
            report.rows.append(StepResult(SKIP, name, "skipped: an earlier critical step failed"))
            print(f"\n[{len(report.rows):02d}] {name}\n  SKIP - earlier critical step failed")
            continue
        ok = run_step(report, name, lambda fn=fn: fn(ctx))
        if not ok and critical:
            halted = True

    report.http_calls = ctx.api.calls
    counts = report.counts()
    print("\n" + "=" * 78)
    print("SUMMARY")
    print("=" * 78)
    for row in report.rows:
        line = f"  {row.status:<8} {row.name}"
        if row.detail and row.status != PASS:
            line += f"\n           {row.detail}"
        print(line)
    print("-" * 78)
    print(
        f"  steps: {len(report.rows)}  passed={counts[PASS]} failed={counts[FAIL]} "
        f"blocked={counts[BLOCKED]} skipped={counts[SKIP]}  http_calls={report.http_calls}"
    )

    if counts[FAIL]:
        print("\nRESULT: FAIL")
        print("  Re-run with --verbose for response bodies; check `integration/README.md` troubleshooting.")
        return 1
    if counts[BLOCKED]:
        print("\nRESULT: BLOCKED (environment prerequisite missing - not a product verdict)")
        return 2
    if counts[SKIP]:
        print("\nRESULT: FAIL (steps skipped after a critical failure)")
        return 1
    print("\nRESULT: PASS - demo path works end to end against this backend.")
    return 0


if __name__ == "__main__":
    sys.exit(main())






