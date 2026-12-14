"""API tests: registration, login, JWT guards and profile updates."""

from __future__ import annotations

import pytest

from tests.conftest import assert_error_envelope, unique_email

pytestmark = pytest.mark.db


def test_register_login_and_me_roundtrip(client):
    email = unique_email("auth")
    reg = client.post("/api/auth/register", json={"name": "QA Auth", "email": email, "password": "GoodPass!123"})
    assert reg.status_code == 201, reg.text
    body = reg.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert body["user"]["email"] == email

    login = client.post("/api/auth/login", json={"email": email, "password": "GoodPass!123"})
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]

    me = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200, me.text
    profile = me.json()
    assert profile["id"] == body["user"]["id"]
    assert profile["email"] == email
    assert profile["name"] == "QA Auth"
    assert isinstance(profile["skills"], list) and isinstance(profile["interests"], list)
    for key in ("year", "department", "bio", "is_demo"):
        assert key in profile


def test_duplicate_email_is_conflict(client):
    email = unique_email("dup")
    first = client.post("/api/auth/register", json={"name": "First", "email": email, "password": "GoodPass!123"})
    assert first.status_code == 201
    second = client.post("/api/auth/register", json={"name": "Second", "email": email, "password": "GoodPass!123"})
    assert_error_envelope(second, status=409, code="EMAIL_TAKEN")


def test_register_validation_lists_fields(client):
    resp = client.post("/api/auth/register", json={"email": "not-an-email"})
    error = assert_error_envelope(resp, status=422, code="VALIDATION_ERROR")
    fields = {f["field"] for f in error["details"]["fields"]}
    assert {"name", "password"} <= fields


def test_bad_login_is_generic_401_without_token(client):
    email = unique_email("badlogin")
    client.post("/api/auth/register", json={"name": "QA Login", "email": email, "password": "GoodPass!123"})
    wrong = client.post("/api/auth/login", json={"email": email, "password": "wrong-password"})
    error = assert_error_envelope(wrong, status=401, code="INVALID_CREDENTIALS")
    assert "access_token" not in wrong.text
    unknown = client.post("/api/auth/login", json={"email": unique_email("ghost"), "password": "GoodPass!123"})
    assert_error_envelope(unknown, status=401, code="INVALID_CREDENTIALS")
    assert wrong.json()["error"]["code"] == unknown.json()["error"]["code"]
    assert error["details"] == {}


def test_me_requires_bearer_and_advertises_scheme(client):
    anonymous = client.get("/api/me")
    assert_error_envelope(anonymous, status=401, code="UNAUTHORIZED")
    assert anonymous.headers.get("WWW-Authenticate") == "Bearer"
    tampered = client.get("/api/me", headers={"Authorization": "Bearer not.a.token"})
    assert_error_envelope(tampered, status=401, code="UNAUTHORIZED")


def test_profile_update_replaces_skills_and_interests(client, user_factory):
    user = user_factory("profile", skills=["Python"], interests=["ai"])
    resp = client.put("/api/me/profile", json={"skills": ["Flutter", "Python"], "interests": ["Hackathons"], "bio": "QA bio"}, headers=user["headers"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert sorted(body["skills"]) == ["Flutter", "Python"]
    assert body["interests"] == ["hackathons"]  # interests are normalized to lowercase by the contract
    assert body["bio"] == "QA bio"


def test_profile_rejects_unknown_skill_and_empty_body(client, user_factory):
    user = user_factory("profilebad")
    unknown = client.put("/api/me/profile", json={"skills": ["Telepathy"]}, headers=user["headers"])
    assert_error_envelope(unknown, status=422, code="UNKNOWN_SKILL")
    empty = client.put("/api/me/profile", json={}, headers=user["headers"])
    assert_error_envelope(empty, status=422, code="VALIDATION_ERROR")


def test_one_click_skill_add_is_idempotent(client, user_factory):
    user = user_factory("skilladd")
    first = client.post("/api/me/skills", json={"skill": "Flutter"}, headers=user["headers"])
    second = client.post("/api/me/skills", json={"skill": "Flutter"}, headers=user["headers"])
    assert first.status_code == 200 and second.status_code == 200
    assert sorted(first.json()["skills"]) == sorted(second.json()["skills"])
    removed = client.delete("/api/me/skills/Flutter", headers=user["headers"])
    assert removed.status_code == 200
    assert "Flutter" not in removed.json()["skills"]


def test_skill_catalogue_is_canonical_and_sorted(client, user_factory):
    user = user_factory("skills")
    resp = client.get("/api/skills", headers=user["headers"])
    assert resp.status_code == 200, resp.text
    items = resp.json()["items"]
    names = [i["canonical_name"] for i in items]
    assert len(names) >= 12
    assert names == sorted(names)
    assert "Flutter" in names and "Python" in names
    assert resp.headers["Cache-Control"].startswith("private")
