#!/usr/bin/env python3
"""Backend-route vs frontend-call contract audit (repeatable).

Two sources of truth:
  * backend: the FastAPI app object (actual registered routes)
  * frontend: string literals passed to `apiClient(...)` under frontend/src

Usage (from the repo root):

    python integration/audit_routes.py                 # static diff, exit 1 on mismatch
    python integration/audit_routes.py --json          # machine-readable dump
    python integration/audit_routes.py --probe http://localhost:8000
                                                       # live probe of the drifted calls

Exit codes: 0 = frontend calls all map to a backend route, 1 = mismatch found,
3 = could not import the backend app (deps missing).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BACKEND = REPO / "backend"
FRONTEND_SRC = REPO / "frontend" / "src"

PATH_LITERAL = re.compile(r"""(?P<q>['"`])(?P<path>/(?:api|health)[^'"`]*)(?P=q)""")
METHOD = re.compile(r"""method\s*:\s*['"](?P<m>GET|POST|PUT|PATCH|DELETE)['"]""")
LINE_COMMENT = re.compile(r"^\s*(//|\*|/\*)")


@dataclass(frozen=True)
class Call:
    method: str
    path: str
    file: str
    line: int

    @property
    def key(self) -> tuple[str, str]:
        return (self.method, norm(self.path))


def norm(path: str) -> str:
    """Collapse path params and template expressions to a single placeholder."""
    if "${" in path:
        head, rest = path.split("${", 1)
        close = rest.find("}")
        expr = rest[:close] if close >= 0 else rest
        tail = rest[close + 1:] if close >= 0 else ""
        if "?" in expr or "qs" in expr:
            # `${qs ? `?target_id=...` : ''}` is a query-string suffix -> drop it
            path = head
        else:
            # `${id}` / `${eventId}/register` -> `{p}` / `{p}/register`
            path = head + "{p}" + tail
    path = path.split("?", 1)[0]
    path = re.sub(r"\{[^}]*\}", "{p}", path)
    path = re.sub(r"/{2,}", "/", path)
    if len(path) > 1:
        path = path.rstrip("/")
    return path


def backend_routes() -> list[Call]:
    sys.path.insert(0, str(BACKEND))
    os.chdir(BACKEND)  # so relative doc/static paths resolve like the real app
    try:
        from app.main import app  # noqa: WPS433 (deliberate late import)
    except Exception as exc:  # pragma: no cover - environment dependent
        print(f"ERROR: cannot import backend app: {type(exc).__name__}: {exc}", file=sys.stderr)
        print("       install backend deps: pip install -r backend/requirements.txt", file=sys.stderr)
        raise SystemExit(3)
    finally:
        os.chdir(REPO)
    routes: list[Call] = []

    def walk(route_objects):
        for route in route_objects:
            # FastAPI >=0.168 keeps included routers as lazy wrappers; flatten them.
            inner = getattr(route, "original_router", None)
            if inner is not None and hasattr(inner, "routes"):
                walk(inner.routes)
                continue
            methods = getattr(route, "methods", None)
            path = getattr(route, "path", None)
            if not methods or not path:
                continue
            for method in sorted(methods - {"HEAD", "OPTIONS"}):
                routes.append(Call(method, path, "backend/app/main.py", 0))

    walk(app.routes)
    return routes


def frontend_calls() -> list[Call]:
    calls: list[Call] = []
    for path in sorted(FRONTEND_SRC.rglob("*")):
        if path.suffix not in (".ts", ".tsx"):
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for idx, line in enumerate(lines):
            if LINE_COMMENT.match(line):
                continue
            for match in PATH_LITERAL.finditer(line):
                window = "\n".join(lines[idx: idx + 5])
                method_match = METHOD.search(window)
                method = method_match.group("m") if method_match else "GET"
                calls.append(
                    Call(
                        method,
                        match.group("path"),
                        str(path.relative_to(REPO)).replace("\\", "/"),
                        idx + 1,
                    )
                )
    # de-duplicate identical (method, path, file, line) hits
    unique: list[Call] = []
    seen: set[tuple[str, str, str, int]] = set()
    for call in calls:
        sig = (call.method, call.path, call.file, call.line)
        if sig not in seen:
            seen.add(sig)
            unique.append(call)
    return unique


def describe(calls: list[Call]) -> list[str]:
    return [f"{c.method:<6} {c.path:<48} {c.file}:{c.line}" for c in calls]


def probe(base_url: str) -> int:
    """Live probe: proves the drift the static audit predicts, without mutating demo data."""
    base = base_url.rstrip("/")
    email = os.environ.get("E2E_EMAIL", "aarav.demo@campus.example.edu")
    password = os.environ.get("E2E_PASSWORD", "DemoPass!123")

    def call(method: str, path: str, body: dict | None = None, token: str | None = None):
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=20) as res:
                status, payload = res.status, res.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            status, payload = exc.code, exc.read().decode("utf-8", "replace")
        except urllib.error.URLError as exc:
            print(f"BLOCKED: cannot reach {base}: {exc.reason}")
            return 0, {}
        try:
            parsed = json.loads(payload) if payload.strip() else {}
        except json.JSONDecodeError:
            parsed = {"raw": payload[:200]}
        return status, parsed

    token = None
    status, login = call("POST", "/api/auth/login", {"email": email, "password": password})
    if status == 200:
        token = login.get("access_token")
        print(f"logged in as {email} (200)")
    else:
        print(f"login as {email} -> {status} (continuing; method checks do not need auth)")

    probes = [
        ("PUT", "/api/me/skills", {"skills": ["Flutter"], "interests": []}, "frontend useProfileMutation.ts:13 (current)"),
        ("PUT", "/api/me", {"skills": ["Flutter"], "interests": []}, "frontend useProfileMutation.ts:16 (fallback)"),
        ("POST", "/api/me/skills", {"skill": "Kotlin"}, "contract shape probe; Kotlin is unknown so nothing is written"),
        ("PUT", "/api/me/profile", {}, "contract profile route with empty body (validation only)"),
        ("GET", "/api/teams/suggest", None, "contract team route without target_id (422 expected)"),
    ]
    print("\nlive probe results")
    print("-" * 78)
    failing = 0
    for method, path, body, note in probes:
        status, payload = call(method, path, body, token)
        code = (payload.get("error") or {}).get("code") if isinstance(payload, dict) else None
        print(f"  {method:<6} {path:<28} -> {status:<4} code={code or '-':<18} {note}")
        if method == "PUT" and status == 405:
            failing += 1
    print("-" * 78)
    print(f"  PUT probes returning 405 (frontend routes that do not exist): {failing}/2")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit frontend apiClient calls against backend FastAPI routes")
    parser.add_argument("--json", action="store_true", help="emit the raw inventory as JSON")
    parser.add_argument("--probe", metavar="BASE_URL", help="live-probe the drifted calls against a running backend")
    args = parser.parse_args(argv)

    if args.probe:
        return probe(args.probe)

    routes = backend_routes()
    calls = frontend_calls()
    route_keys = {r.key for r in routes}
    path_methods: dict[str, set[str]] = {}
    for route in routes:
        path_methods.setdefault(norm(route.path), set()).add(route.method)

    mismatches: list[tuple[Call, str]] = []
    for call in calls:
        if call.key in route_keys:
            continue
        if norm(call.path) in path_methods:
            methods = "/".join(sorted(path_methods[norm(call.path)]))
            mismatches.append((call, f"METHOD_MISMATCH - backend exposes {methods} only"))
        elif any(norm(call.path) == p for p in path_methods):
            mismatches.append((call, "PATH_MISMATCH"))
        else:
            mismatches.append((call, "PATH_MISSING - no backend route for this path"))

    if args.json:
        print(json.dumps(
            {
                "frontend_calls": [c.__dict__ | {"normalized": norm(c.path)} for c in calls],
                "backend_routes": [r.__dict__ | {"normalized": norm(r.path)} for r in routes],
                "mismatches": [{"call": c.__dict__, "reason": why} for c, why in mismatches],
            },
            indent=2,
        ))
        return 1 if mismatches else 0

    print(f"FRONTEND CALLS ({len(calls)}) - from frontend/src")
    print("-" * 78)
    for line in describe(calls):
        print("  " + line)

    print(f"\nBACKEND ROUTES ({len(routes)}) - from the FastAPI app object")
    print("-" * 78)
    for route in routes:
        print(f"  {route.method:<6} {route.path}")

    called = {c.key for c in calls}
    unused = [
        r for r in routes
        if r.key not in called and not r.path.startswith(("/docs", "/openapi"))
    ]
    print(f"\nBACKEND ROUTES NOT CALLED BY THE FRONTEND ({len(unused)})")
    print("-" * 78)
    for route in unused:
        print(f"  {route.method:<6} {route.path}")

    print(f"\nMISMATCHES ({len(mismatches)})")
    print("-" * 78)
    if not mismatches:
        print("  none - every frontend call maps to a registered backend route")
    for call, why in mismatches:
        print(f"  {call.method:<6} {call.path:<34} {call.file}:{call.line}")
        print(f"         {why}")

    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
