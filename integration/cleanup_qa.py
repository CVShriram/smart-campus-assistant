"""Delete accounts created by the E2E harness so the demo database stays clean.

`integration/e2e_smoke.py` registers a throw-away user (`fresh.qa+<run>@campus.example.edu`)
on every run and intentionally does not delete it (the delete-account route is out of v1).
Repeated runs therefore pile up users, registrations and deadlines in the demo database.

This script removes only those harness accounts and everything that cascades from them
(profile, skills, interests, registrations, deadlines, assistant cache). Demo and seeded
accounts are matched by an explicit allow-list and never touched.

Usage (repo root):
    python integration/cleanup_qa.py            # dry run: list what would be deleted
    python integration/cleanup_qa.py --apply    # delete
    python integration/cleanup_qa.py --apply --database-url "postgresql://..."

Exit codes: 0 ok, 1 error (bad URL, DB unreachable).
"""

from __future__ import annotations

import argparse
import os
import sys

DEFAULT_URL = "postgresql://postgres@localhost:55432/campus"
QA_EMAIL_PATTERN = "fresh.qa+%@campus.example.edu"
KEEP_EMAILS = (
    "aarav.demo@campus.example.edu",
    "noor.demo@campus.example.edu",
    "coverall.demo@campus.example.edu",
)


def normalize(url: str) -> str:
    # SQLAlchemy-style URL -> libpq URL for psycopg.
    return url.replace("postgresql+psycopg://", "postgresql://", 1)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="actually delete (default: dry run)")
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL") or DEFAULT_URL,
        help="Postgres URL (defaults to $DATABASE_URL or the local demo cluster)",
    )
    args = parser.parse_args()

    try:
        import psycopg
    except ImportError:
        print("psycopg is not installed; run: pip install -r backend/requirements.txt", file=sys.stderr)
        return 1

    url = normalize(args.database_url)
    if "campus_test" in url:
        # Harness accounts live in the demo DB; refuse the test DB to avoid confusing QA runs.
        print("refusing to run against a test database", file=sys.stderr)
        return 1

    try:
        with psycopg.connect(url, connect_timeout=10) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT email FROM users WHERE email LIKE %s AND email <> ALL(%s) ORDER BY email",
                    (QA_EMAIL_PATTERN, list(KEEP_EMAILS)),
                )
                emails = [row[0] for row in cur.fetchall()]
                if not emails:
                    print("no harness accounts found - nothing to clean")
                    return 0
                print(f"harness accounts: {len(emails)}")
                for email in emails:
                    print(f"  {email}")
                if not args.apply:
                    print("\ndry run - re-run with --apply to delete these accounts and their data")
                    return 0
                cur.execute(
                    "DELETE FROM users WHERE email LIKE %s AND email <> ALL(%s)",
                    (QA_EMAIL_PATTERN, list(KEEP_EMAILS)),
                )
                deleted = cur.rowcount
            conn.commit()
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(f"cleanup failed: {exc.__class__.__name__}: {exc}", file=sys.stderr)
        return 1

    print(f"deleted {deleted} harness account(s) and cascaded rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
