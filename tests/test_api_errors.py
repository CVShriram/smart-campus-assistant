"""Cross-cutting HTTP contract: error envelope, headers, body guards, request-id echo."""

from __future__ import annotations

import pytest

from tests.conftest import assert_error_envelope

pytestmark = pytest.mark.db


def test_unknown_route_is_a_clean_404(client):
    resp = client.get("/api/does-not-exist")
    assert_error_envelope(resp, status=404, code="NOT_FOUND")


def test_wrong_method_lists_allowed_methods(client):
    resp = client.put("/health")
    error = assert_error_envelope(resp, status=405, code="METHOD_NOT_ALLOWED")
    assert "GET" in error["details"]["allowed"]


def test_non_json_body_is_415(client):
    resp = client.post("/api/auth/login", content=b"email=a&password=b", headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert_error_envelope(resp, status=415, code="UNSUPPORTED_MEDIA_TYPE")
    assert resp.json()["error"]["details"]["expected"] == "application/json"


def test_oversized_body_is_413(client):
    resp = client.post("/api/auth/login", content=b"x" * 70000, headers={"Content-Type": "application/json"})
    assert_error_envelope(resp, status=413, code="PAYLOAD_TOO_LARGE")


def test_malformed_json_is_400(client):
    resp = client.post("/api/auth/login", content=b'{"email": ', headers={"Content-Type": "application/json"})
    assert_error_envelope(resp, status=400, code="BAD_REQUEST")


def test_request_id_is_echoed_and_validated(client):
    resp = client.get("/health", headers={"X-Request-ID": "qa-req-12345678"})
    assert resp.status_code == 200
    assert resp.headers["X-Request-ID"] == "qa-req-12345678"
    assert resp.headers["X-API-Version"] == "1"

    unsafe = client.get("/health", headers={"X-Request-ID": "bad id with spaces"})
    assert unsafe.status_code == 200
    assert unsafe.headers["X-Request-ID"] != "bad id with spaces"
    assert 8 <= len(unsafe.headers["X-Request-ID"]) <= 64


def test_validation_error_details_are_field_scoped(client, user_factory):
    user = user_factory("validation")
    resp = client.patch("/api/deadlines/not-a-uuid", json={"status": "done"}, headers=user["headers"])
    error = assert_error_envelope(resp, status=422, code="VALIDATION_ERROR")
    fields = error["details"]["fields"]
    assert fields and fields[0]["field"] == "id"
    assert fields[0]["issue"] == "invalid_format"


def test_no_stack_trace_or_sql_in_errors(client):
    resp = client.get("/api/events?limit=9999", headers={})
    # unauthenticated still returns the envelope, never a traceback
    assert resp.status_code == 401
    lowered = resp.text.lower()
    for leak in ("traceback", "sqlalchemy", "psycopg", "select * from", "insert into"):
        assert leak not in lowered
