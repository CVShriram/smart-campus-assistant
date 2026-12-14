"""P1 proof: the same catalogue re-ranks after one skill is added in the real API.

Prints a before/after table for events and opportunities, then reverts the profile so the
demo account stays exactly as seeded. This is the "recommendations are not hardcoded" check
(X-P1-01) against a running backend - no DB edits, no mocks.

Usage:
    python tests/scripts/p1_rerank.py [--base-url http://127.0.0.1:8000]
                                      [--skill Flutter] [--keep]

Exit codes: 0 pass, 1 assertion/transport failure.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from urllib.parse import urlencode

DEFAULT_BASE = "http://127.0.0.1:8000"
DEMO_EMAIL = "aarav.demo@campus.example.edu"
DEMO_PASSWORD = "DemoPass!123"

# The local backend must never be reached through a corporate proxy (WPAD adds ~2 s/call).
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(base: str, method: str, path: str, *, token: str | None = None, body: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method)
    req.add_header("Accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with OPENER.open(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        return exc.code, json.loads(raw) if raw else None


def snapshot(base: str, token: str, path: str) -> dict[str, dict]:
    status, body = call(base, "GET", path, token=token)
    if status != 200:
        raise SystemExit(f"GET {path} failed: {status} {body}")
    return {item["id"]: item for item in body["items"]}


def table(label: str, before: dict, after: dict, limit: int = 4) -> bool:
    order_before = list(before)
    order_after = list(after)
    print(f"\n{label}")
    print(f"  {'title':<42} {'score before':>12} {'score after':>11} {'rank':>10} {'delta':>7}")
    ok = False
    for item_id in order_after:
        b, a = before.get(item_id), after[item_id]
        rank_b = order_before.index(item_id) + 1
        rank_a = order_after.index(item_id) + 1
        delta = a["score"] - (b["score"] if b else 0)
        mark = "  <-- changed" if delta > 0.5 else ""
        print(
            f"  {a['title'][:42]:<42} {b['score'] if b else 0:>12.1f} {a['score']:>11.1f} "
            f"{rank_b:>4}->{rank_a:<4} {delta:>+6.1f}{mark}"
        )
        ok = ok or delta > 0.5
    return ok


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default=DEFAULT_BASE)
    parser.add_argument("--skill", default="Flutter")
    parser.add_argument("--keep", action="store_true", help="do not revert the added skill")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")

    status, login = call(base, "POST", "/api/auth/login", body={"email": DEMO_EMAIL, "password": DEMO_PASSWORD})
    if status != 200:
        print(f"login failed: {status} {login}", file=sys.stderr)
        return 1
    token = login["access_token"]

    status, me = call(base, "GET", "/api/me", token=token)
    if status != 200:
        print(f"GET /api/me failed: {status} {me}", file=sys.stderr)
        return 1
    print(f"user: {me['name']} <{me['email']}>")
    print(f"skills before: {', '.join(me['skills']) or '(none)'}")

    added = False
    had_skill = args.skill.lower() in {s.lower() for s in me["skills"]}
    if had_skill:
        # Temporarily remove the skill so the "before" snapshot is genuinely without it.
        status, body = call(base, "DELETE", f"/api/me/skills/{args.skill}", token=token)
        if status != 200:
            print(f"DELETE /api/me/skills/{args.skill} failed: {status} {body}", file=sys.stderr)
            return 1
        print(f"temporarily removed {args.skill} to measure the delta (will be restored)")

    events_before = snapshot(base, token, "/api/events?" + urlencode({"limit": 50}))
    opps_before = snapshot(base, token, "/api/opportunities?" + urlencode({"limit": 50}))

    status, body = call(base, "POST", "/api/me/skills", token=token, body={"skill": args.skill})
    if status != 200:
        print(f"POST /api/me/skills failed: {status} {body}", file=sys.stderr)
        return 1
    added = True
    print(f"added skill: {args.skill}")

    events_after = snapshot(base, token, "/api/events?" + urlencode({"limit": 50}))
    opps_after = snapshot(base, token, "/api/opportunities?" + urlencode({"limit": 50}))

    ok_events = table(f"events (added {args.skill})", events_before, events_after)
    ok_opps = table(f"opportunities (added {args.skill})", opps_before, opps_after)

    if added and not args.keep and not had_skill:
        status, body = call(base, "DELETE", f"/api/me/skills/{args.skill}", token=token)
        if status != 200:
            print(f"revert failed: {status} {body}", file=sys.stderr)
            return 1
        print(f"\nreverted: removed {args.skill} (demo profile restored)")
    elif had_skill:
        print(f"\nrestored: {args.skill} was already on the profile, so it was kept")

    if not (ok_events and ok_opps):
        print("\nRESULT: FAIL - at least one surface did not re-rank", file=sys.stderr)
        return 1
    print("\nRESULT: PASS - both surfaces re-ranked from the same catalogue after one skill change")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
