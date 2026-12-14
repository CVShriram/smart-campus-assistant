"""Regression guards for the 9.1 security audit and 9.2 code review findings.

Covers SEC-03 (security headers), SEC-04 (auth rate limiting), CR-01 (one deadline
serializer for every surface) and the production settings helpers.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from app.config import get_settings
from tests.conftest import UTCNOW, unique_email
from tests.conftest import assert_error_envelope

pytestmark = pytest.mark.db


# --- SEC-03: security headers -------------------------------------------------

def test_security_headers_on_health_and_api_errors(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.headers["X-Content-Type-Options"] == "nosniff"
    assert health.headers["X-Frame-Options"] == "DENY"
    assert health.headers["Referrer-Policy"] == "no-referrer"
    assert "frame-ancestors 'none'" in health.headers["Content-Security-Policy"]
    assert "Permissions-Policy" in health.headers

    # decorated early-return path (413) must carry them too
    big = client.post("/api/auth/login", content=b"x" * 70000,
                      headers={"Content-Type": "application/json"})
    assert big.status_code == 413
    assert big.headers["X-Content-Type-Options"] == "nosniff"


# --- SEC-04: auth rate limiting ----------------------------------------------

def test_login_is_rate_limited_per_ip_and_email(client):
    email = "rate.limit.login+campus.example.edu@campus.example.edu"
    last = None
    for _ in range(10):
        last = client.post("/api/auth/login", json={"email": email, "password": "wrong-password"})
        assert last.status_code == 401, last.text
    blocked = client.post("/api/auth/login", json={"email": email, "password": "wrong-password"})
    error = assert_error_envelope(blocked, status=429, code="RATE_LIMITED")
    assert int(blocked.headers["Retry-After"]) >= 1
    assert error["details"]["retry_after_seconds"] >= 1


def test_registration_is_rate_limited(client):
    for i in range(5):
        resp = client.post("/api/auth/register", json={
            "name": f"Rate {i}",
            "email": unique_email(f"ratelimit{i}"),
            "password": "GoodPass!123",
        })
        assert resp.status_code == 201, resp.text
    blocked = client.post("/api/auth/register", json={
        "name": "Rate blocked",
        "email": unique_email("ratelimit-blocked"),
        "password": "GoodPass!123",
    })
    assert_error_envelope(blocked, status=429, code="RATE_LIMITED")


# --- CR-01: one deadline serializer ------------------------------------------

def test_deadline_shape_is_identical_on_list_and_dashboard(client, user_factory, deadline_factory):
    user = user_factory("serializer-parity")
    deadline_id = deadline_factory(
        user["id"], title="QA parity deadline", type_="assignment", due_at=UTCNOW() + timedelta(days=2)
    )

    listing = client.get("/api/deadlines?status=open", headers=user["headers"])
    assert listing.status_code == 200, listing.text
    item = next(i for i in listing.json()["items"] if i["id"] == deadline_id)

    dash = client.get("/api/dashboard", headers=user["headers"])
    assert dash.status_code == 200, dash.text
    dash_item = next(i for i in dash.json()["deadlines"] if i["id"] == deadline_id)

    assert item == dash_item


# --- config helpers ----------------------------------------------------------

def test_production_flag_and_cors_tuple():
    settings = get_settings()
    assert isinstance(settings.cors_origins, tuple)
    assert settings.is_production is False  # tests run with APP_ENV=development
    # the property is derived, not hardcoded
    from dataclasses import replace
    assert replace(settings, app_env="production").is_production is True
