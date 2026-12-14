"""QA fixtures for the Smart Campus Assistant test suite.

Scope: task 7.2 (tests/). This file never patches product code; it only:
  * puts `backend/` and the repo root on `sys.path` so `import app` / `import ai` work;
  * exports test-only settings BEFORE any product module is imported;
  * guards the database (refuses to run against a non-test database);
  * provides deterministic fixtures: TestClient, DB session, auth users, catalogue rows,
    deadline rows, and cleanup of everything the suite created.

Database strategy (read this before changing anything)
------------------------------------------------------
`backend/app/models.py` uses Postgres-only types (UUID, ARRAY, JSONB) and the DDL in
`docs/database/migrations/001_initial_schema.sql` uses partial unique indexes and CHECK
constraints. SQLite cannot represent them, so the suite is NOT run on SQLite and never
pretends to be.

Resolution order for the database URL: `TEST_DATABASE_URL`, then `DATABASE_URL`.
The database name must contain "test"; otherwise every DB test is skipped with a loud
`DB BLOCKED` reason (the unit suite still runs). `docs/testing/plan/TEST_PLAN.md` §4.1.

Provisioning (documented in tests/README.md):
    createdb -h localhost -p 55432 -U postgres campus_test
    psql ... -d campus_test -f docs/database/migrations/001_initial_schema.sql
    (cd backend; python -m app.seed)          # optional: seed demo data
    $env:TEST_DATABASE_URL="postgresql+psycopg://postgres@localhost:55432/campus_test"
"""

from __future__ import annotations

import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

# --------------------------------------------------------------------------------------
# 0. Paths and run identity
# --------------------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
for _p in (str(REPO_ROOT), str(BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

UTCNOW = lambda: datetime.now(timezone.utc)  # noqa: E731 - tiny helper, used everywhere

QA_RUN_ID = f"{UTCNOW():%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:4]}"

# Test-only JWT secret. Never the deployed value; >= 32 chars (config.Settings requires it).
TEST_JWT_SECRET = (
    os.environ.get("JWT_SECRET")
    or "0123456789abcdef0123456789abcdef0123456789abcdef"
)

TEST_SEED_PASSWORD = "DemoPass!123"

# --------------------------------------------------------------------------------------
# 1. Database discovery + safety guard
# --------------------------------------------------------------------------------------

_FALLBACK_APP_DB_URL = "postgresql+psycopg://qa:qa@127.0.0.1:1/qa_no_db"  # never dialled

_db_candidate = (
    os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL") or ""
).strip()


def _db_block_reason(url: str) -> str | None:
    if not url:
        return (
            "DB BLOCKED: neither TEST_DATABASE_URL nor DATABASE_URL is set. "
            "Provision a disposable Postgres DB (see tests/README.md), apply "
            "docs/database/migrations/001_initial_schema.sql, then export "
            "TEST_DATABASE_URL=postgresql+psycopg://postgres@localhost:55432/campus_test"
        )
    if not url.startswith(("postgresql+psycopg://", "postgresql://")):
        return (
            f"DB BLOCKED: database URL scheme is not Postgres ({url.split(':', 1)[0]}://...). "
            "The models use UUID/ARRAY/JSONB, so SQLite is not a supported substitute."
        )
    name = url.rsplit("/", 1)[-1].split("?", 1)[0]
    if "test" not in name.lower():
        return (
            f"DB BLOCKED (safety guard): database name {name!r} does not contain 'test'. "
            "Refusing to run destructive fixtures against a demo/production database. "
            "Point TEST_DATABASE_URL at e.g. .../campus_test."
        )
    return None


DB_SKIP_REASON = _db_block_reason(_db_candidate)

# --------------------------------------------------------------------------------------
# 2. Product configuration, exported before `app.config` is ever imported
# --------------------------------------------------------------------------------------

os.environ["DATABASE_URL"] = _db_candidate if not DB_SKIP_REASON else _FALLBACK_APP_DB_URL
os.environ["JWT_SECRET"] = TEST_JWT_SECRET
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "60"
os.environ["SEED_DEMO_PASSWORD"] = TEST_SEED_PASSWORD
os.environ["SEED_REFERENCE_NOW"] = os.environ.get("SEED_REFERENCE_NOW", "2026-12-11T09:00:00Z")
os.environ["APP_ENV"] = "test"
# Tests never touch a live LLM provider: no key, and the documented QA forced-fallback switch.
os.environ.pop("GROQ_API_KEY", None)
os.environ["AI_FORCE_FALLBACK"] = "1"
os.environ["AI_MODE"] = "auto"
os.environ["AI_CACHE_TTL_SECONDS"] = "0"
# Keep client-supplied request ids valid-looking in tests.
os.environ.setdefault("CORS_ORIGINS", "http://localhost:5173")


# --------------------------------------------------------------------------------------
# 3. pytest hooks: banner, marker, loud skip
# --------------------------------------------------------------------------------------

def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "db: test needs the Postgres test database (skipped loudly when unavailable)")
    config.addinivalue_line("markers", "unit: no database, no HTTP, deterministic pure-function test")


def pytest_report_header(config: pytest.Config) -> list[str]:
    db_state = "BLOCKED — " + DB_SKIP_REASON if DB_SKIP_REASON else _db_candidate
    return [
        f"QA_RUN_ID: {QA_RUN_ID}",
        f"database:  {db_state}",
        "llm:       disabled (AI_FORCE_FALLBACK=1, GROQ_API_KEY unset) — assistant tests assert the labelled fallback",
    ]


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if not DB_SKIP_REASON:
        return
    skip = pytest.mark.skip(reason="DB BLOCKED — " + DB_SKIP_REASON)
    for item in items:
        if "db" in item.keywords:
            item.add_marker(skip)


# --------------------------------------------------------------------------------------
# 4. Low-level helpers (import product modules lazily so unit tests run without a DB)
# --------------------------------------------------------------------------------------

def unique_email(tag: str = "user") -> str:
    """A unique, syntactically valid synthetic address per run/test (no collisions)."""
    return f"qa.{tag}+{QA_RUN_ID.lower()}.{uuid.uuid4().hex[:8]}@campus.example.edu"


def _text():
    from sqlalchemy import text

    return text


def _purge_qa_users(engine) -> None:
    with engine.begin() as conn:
        conn.execute(_text()("DELETE FROM users WHERE email LIKE 'qa.%@campus.example.edu'"))


ALLOWED_QA_SKILLS = ("Python", "Flutter", "UI Design", "React", "Kubernetes", "Docker")


def _purge_qa_catalogue(engine) -> None:
    """Remove leftovers from an earlier crashed run (only rows this suite can own)."""
    tx = _text()
    with engine.begin() as conn:
        for table, col, pattern in (
            ("events", "title", "[QA] %"),
            ("opportunities", "title", "[QA] %"),
            ("personas", "name", "[QA] %"),
        ):
            ids = conn.execute(
                tx(f"SELECT id FROM {table} WHERE {col} LIKE :p"), {"p": pattern}
            ).scalars().all()
            if ids:
                conn.execute(tx(f"DELETE FROM {table} WHERE id = ANY(:ids)"), {"ids": ids})
        # aliases first, then skills that are not the seed's fixed ids
        conn.execute(
            tx(
                "DELETE FROM skill_aliases WHERE alias_normalized = 'reactjs' AND skill_id IN ("
                " SELECT id FROM skills WHERE canonical_name = ANY(:names)"
                " AND id::text NOT LIKE '00000000-0000-4000-8000-%')"
            ),
            {"names": list(ALLOWED_QA_SKILLS)},
        )
        conn.execute(
            tx(
                "DELETE FROM skills WHERE canonical_name = ANY(:names)"
                " AND id::text NOT LIKE '00000000-0000-4000-8000-%'"
            ),
            {"names": list(ALLOWED_QA_SKILLS)},
        )


# --------------------------------------------------------------------------------------
# 5. Core fixtures
# --------------------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _reset_auth_limiters():
    """The in-process auth limiter (SEC-04) is module state; isolate every test."""
    try:
        from app.routers.auth import login_limiter, register_limiter
        login_limiter.reset()
        register_limiter.reset()
    except Exception:
        yield
        return
    yield
    login_limiter.reset()
    register_limiter.reset()


@pytest.fixture(scope="session")
def qa_run_id() -> str:
    return QA_RUN_ID


@pytest.fixture(scope="session")
def db_engine():
    """Session-scoped engine for the disposable test database (loud skip if unusable)."""
    if DB_SKIP_REASON:
        pytest.skip("DB BLOCKED — " + DB_SKIP_REASON)
    from sqlalchemy import create_engine

    engine = create_engine(_db_candidate, future=True, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            conn.execute(_text()("SELECT 1"))
    except Exception as exc:  # pragma: no cover - environment failure path
        engine.dispose()
        pytest.skip(
            "DB BLOCKED — cannot connect to the test database: "
            f"{type(exc).__name__}: {exc}. See tests/README.md provisioning steps."
        )
    _purge_qa_users(engine)
    _purge_qa_catalogue(engine)
    yield engine
    try:
        _purge_qa_users(engine)
        _purge_qa_catalogue(engine)
    finally:
        engine.dispose()


@pytest.fixture(scope="session")
def client(db_engine):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture()
def db_session(db_engine):
    from sqlalchemy.orm import Session

    with Session(db_engine, future=True) as session:
        yield session


@pytest.fixture()
def user_factory(client, db_engine):
    """Register a fresh user through the real API; delete it (cascade) after the test."""
    created: list[str] = []

    def _make(
        tag: str = "user",
        *,
        password: str = "GoodPass!123",
        name: str | None = None,
        skills: list[str] | None = None,
        interests: list[str] | None = None,
        profile: dict | None = None,
    ) -> dict:
        email = unique_email(tag)
        resp = client.post(
            "/api/auth/register",
            json={"name": name or f"QA {tag}", "email": email, "password": password},
        )
        assert resp.status_code == 201, f"register failed: {resp.status_code} {resp.text}"
        body = resp.json()
        user = {
            "id": body["user"]["id"],
            "email": email,
            "password": password,
            "token": body["access_token"],
            "headers": {"Authorization": f"Bearer {body['access_token']}"},
            "profile": body["user"],
        }
        created.append(user["id"])
        payload: dict = {}
        if skills is not None:
            payload["skills"] = skills
        if interests is not None:
            payload["interests"] = interests
        if profile:
            payload.update(profile)
        if payload:
            updated = client.put("/api/me/profile", json=payload, headers=user["headers"])
            assert updated.status_code == 200, f"profile update failed: {updated.status_code} {updated.text}"
            user["profile"] = updated.json()
        return user

    yield _make

    if created:
        with db_engine.begin() as conn:
            for uid in created:
                conn.execute(_text()("DELETE FROM users WHERE id = :uid"), {"uid": uid})


@pytest.fixture()
def deadline_factory(db_engine):
    """Insert real deadline rows for a test user (v1 has no create-deadline endpoint)."""
    from sqlalchemy.orm import Session

    from app import models

    created: list[str] = []

    def _make(user_id: str, *, title: str, type_: str, due_at: datetime, status: str = "open") -> str:
        if due_at.tzinfo is None:
            due_at = due_at.replace(tzinfo=timezone.utc)
        row = models.Deadline(
            user_id=uuid.UUID(user_id),
            title=title,
            type=type_,
            due_at=due_at,
            status=status,
            is_sample=True,
        )
        with Session(db_engine, future=True) as session:
            session.add(row)
            session.commit()
            row_id = str(row.id)
        created.append(row_id)
        return row_id

    _make.created = created  # type: ignore[attr-defined]
    return _make


@pytest.fixture(scope="session")
def catalogue(db_engine):
    """Deterministic QA catalogue rows (skills, events, opportunities, personas).

    Independent of the demo seed: the fixture reuses a skill if it already exists and
    otherwise creates it, and only ever deletes rows it created. Tests assert *relations*
    (order changes, coverage, missing skills), never absolute catalogue totals.
    """
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app import models

    now = UTCNOW()
    created_skill_ids: list[uuid.UUID] = []
    created_event_ids: list[uuid.UUID] = []
    created_opp_ids: list[uuid.UUID] = []
    created_persona_ids: list[uuid.UUID] = []
    created_alias: str | None = None

    skills: dict[str, uuid.UUID] = {}
    with Session(db_engine, future=True) as session:
        for canonical in ALLOWED_QA_SKILLS:
            existing = session.execute(
                select(models.Skill).where(models.Skill.canonical_name == canonical)
            ).scalar_one_or_none()
            if existing is None:
                existing = models.Skill(
                    canonical_name=canonical,
                    normalized_name=canonical.lower(),
                    category="qa",
                    is_sample=True,
                )
                session.add(existing)
                session.flush()
                created_skill_ids.append(existing.id)
            skills[canonical] = existing.id

        react_id = skills["React"]
        alias = session.get(models.SkillAlias, "reactjs")
        if alias is None:
            session.add(models.SkillAlias(alias_normalized="reactjs", skill_id=react_id))
            created_alias = "reactjs"

        def add_event(key, title, event_type, required, tags, reg_days, start_days):
            ev = models.Event(
                title=title,
                event_type=event_type,
                description="Synthetic QA fixture. Sample content.",
                location="QA Lab",
                starts_at=now + timedelta(days=start_days),
                ends_at=now + timedelta(days=start_days, hours=2),
                registration_deadline=now + timedelta(days=reg_days),
                organizer="QA Fixture",
                tags=tags,
                is_sample=True,
            )
            session.add(ev)
            session.flush()
            for name in required:
                session.add(models.EventRequiredSkill(event_id=ev.id, skill_id=skills[name]))
            created_event_ids.append(ev.id)
            return ev.id

        def add_opp(key, title, kind, required, tags, deadline_days):
            op = models.Opportunity(
                title=title,
                kind=kind,
                description="Synthetic QA fixture. Sample content.",
                organization="QA Fixture (sample)",
                deadline_at=None if deadline_days is None else now + timedelta(days=deadline_days),
                url="https://example.invalid/qa-fixture",
                tags=tags,
                is_sample=True,
            )
            session.add(op)
            session.flush()
            for name in required:
                session.add(models.OpportunityRequiredSkill(opportunity_id=op.id, skill_id=skills[name]))
            created_opp_ids.append(op.id)
            return op.id

        def add_persona(name, skills_list):
            p = models.Persona(
                name=name,
                summary="Synthetic QA persona.",
                year=3,
                department="CSE",
                is_sample=True,
            )
            session.add(p)
            session.flush()
            for sname in skills_list:
                session.add(models.PersonaSkill(persona_id=p.id, skill_id=skills[sname]))
            created_persona_ids.append(p.id)
            return p.id

        # Two events with an identical registration deadline but different required skills:
        # adding "Flutter" must flip their relative order (P1 rerank proof).
        ev_flutter = add_event(
            "flutter", "[QA] Flutter Build Sprint", "hackathon", ["Flutter"],
            ["hackathons"], reg_days=5, start_days=6,
        )
        ev_python = add_event(
            "python", "[QA] Python Data Workshop", "workshop", ["Python"],
            ["ai"], reg_days=5, start_days=6,
        )
        ev_closed = add_event(
            "closed", "[QA] Closed Registration Seminar", "seminar", ["Python"],
            ["seminars"], reg_days=-1, start_days=2,
        )
        ev_team = add_event(
            "team", "[QA] Design And Ship Hackathon", "hackathon",
            ["Flutter", "UI Design", "Kubernetes"], ["design"], reg_days=4, start_days=7,
        )

        op_internship = add_opp(
            "internship", "[QA] Backend Internship", "internship", ["Python"],
            ["internships"], 6,
        )
        op_competition = add_opp(
            "competition", "[QA] Product Design Competition", "competition",
            ["Flutter", "UI Design", "Kubernetes"], ["competitions"], 8,
        )
        op_scholarship = add_opp(
            "scholarship", "[QA] Merit Scholarship", "scholarship", ["Python"],
            ["scholarships"], 9,
        )
        op_project = add_opp(
            "project", "[QA] Campus App Project", "project", ["React"], ["projects"], 10,
        )
        op_no_deadline = add_opp(
            "no_deadline", "[QA] Rolling Internship", "internship", ["Python"],
            ["internships"], None,
        )

        persona_flutter = add_persona("[QA] Priya Front", ["Flutter"])
        persona_design = add_persona("[QA] Rohan Design", ["UI Design"])
        persona_complement = add_persona("[QA] Meera Comms", ["Python"])

        session.commit()

    fixture = {
        "skills": {name: str(sid) for name, sid in skills.items()},
        "events": {
            "flutter": str(ev_flutter),
            "python": str(ev_python),
            "closed": str(ev_closed),
            "team": str(ev_team),
        },
        "opportunities": {
            "internship": str(op_internship),
            "competition": str(op_competition),
            "scholarship": str(op_scholarship),
            "project": str(op_project),
            "no_deadline": str(op_no_deadline),
        },
        "personas": {
            "flutter": str(persona_flutter),
            "design": str(persona_design),
            "complement": str(persona_complement),
        },
    }
    yield fixture

    tx = _text()
    with db_engine.begin() as conn:
        for table, ids in (
            ("events", created_event_ids),
            ("opportunities", created_opp_ids),
            ("personas", created_persona_ids),
        ):
            if ids:
                conn.execute(tx(f"DELETE FROM {table} WHERE id = ANY(:ids)"), {"ids": ids})
        if created_alias:
            conn.execute(tx("DELETE FROM skill_aliases WHERE alias_normalized = :a"), {"a": created_alias})
        if created_skill_ids:
            conn.execute(tx("DELETE FROM skills WHERE id = ANY(:ids)"), {"ids": created_skill_ids})


# --------------------------------------------------------------------------------------
# 6. Small assertion helpers shared by API tests
# --------------------------------------------------------------------------------------

def assert_error_envelope(resp, *, status: int, code: str) -> dict:
    """Contract §3: every non-2xx uses {error:{code,message,details,request_id}}."""
    assert resp.status_code == status, f"expected {status}, got {resp.status_code}: {resp.text}"
    body = resp.json()
    assert isinstance(body, dict) and set(body) == {"error"}, body
    error = body["error"]
    assert set(error) >= {"code", "message", "details", "request_id"}, error
    assert error["code"] == code, error
    assert isinstance(error["message"], str) and error["message"].strip(), error
    assert isinstance(error["details"], dict), error
    assert isinstance(error["request_id"], str) and len(error["request_id"]) >= 8, error
    # request id must match the response header (contract §3, §2)
    assert resp.headers.get("X-Request-ID") == error["request_id"], (
        resp.headers.get("X-Request-ID"),
        error["request_id"],
    )
    # no stack traces / SQL / key material in bodies (AC-G-06)
    lowered = resp.text.lower()
    for leak in ("traceback", "psycopg", "sqlalchemy", "select * from", "insert into", "gsk_"):
        assert leak not in lowered, f"error body leaks {leak!r}: {resp.text[:300]}"
    return error
