"""Deadline manager: urgency ordering, completion, ownership and validation."""

from __future__ import annotations

from datetime import timedelta

import pytest

from tests.conftest import UTCNOW, assert_error_envelope

pytestmark = pytest.mark.db


def items(resp):
    assert resp.status_code == 200, resp.text
    return resp.json()["items"]


def test_urgency_orders_open_deadlines(client, user_factory, deadline_factory):
    user = user_factory("deadlines")
    now = UTCNOW()
    assignment = deadline_factory(user["id"], title="QA assignment", type_="assignment", due_at=now + timedelta(hours=12))
    exam = deadline_factory(user["id"], title="QA exam", type_="exam", due_at=now + timedelta(days=1))
    registration = deadline_factory(user["id"], title="QA registration", type_="registration", due_at=now + timedelta(days=3))

    body = items(client.get("/api/deadlines?status=open&limit=50", headers=user["headers"]))
    ids = [row["id"] for row in body]
    assert set(ids) >= {assignment, exam, registration}
    relevant = [row for row in body if row["id"] in {assignment, exam, registration}]
    assert [row["id"] for row in relevant] == [assignment, exam, registration]
    values = [row["urgency"]["value"] for row in relevant]
    assert values == sorted(values, reverse=True)
    for row in relevant:
        assert row["status"] == "open"
        assert row["reasons"] and "days left" in row["reasons"][0]
        assert row["urgency"]["components"]["open_items"] >= 3


def test_more_open_items_increase_urgency_load(client, user_factory, deadline_factory):
    user = user_factory("load")
    now = UTCNOW()
    first = deadline_factory(user["id"], title="QA first", type_="exam", due_at=now + timedelta(days=2))
    before = next(r for r in items(client.get("/api/deadlines?status=open&limit=50", headers=user["headers"])) if r["id"] == first)
    for i in range(4):
        deadline_factory(user["id"], title=f"QA extra {i}", type_="assignment", due_at=now + timedelta(days=4))
    after = next(r for r in items(client.get("/api/deadlines?status=open&limit=50", headers=user["headers"])) if r["id"] == first)
    assert after["urgency"]["value"] > before["urgency"]["value"]
    assert after["urgency"]["components"]["load"] - before["urgency"]["components"]["load"] == pytest.approx(2.0)


def test_patch_done_moves_deadline_between_lists(client, user_factory, deadline_factory):
    user = user_factory("complete")
    deadline_id = deadline_factory(user["id"], title="QA complete me", type_="assignment", due_at=UTCNOW() + timedelta(days=1))

    patched = client.patch(f"/api/deadlines/{deadline_id}", json={"status": "done"}, headers=user["headers"])
    assert patched.status_code == 200, patched.text
    assert patched.json()["status"] == "done"

    open_ids = {r["id"] for r in items(client.get("/api/deadlines?status=open&limit=50", headers=user["headers"]))}
    done_ids = {r["id"] for r in items(client.get("/api/deadlines?status=done&limit=50", headers=user["headers"]))}
    assert deadline_id not in open_ids
    assert deadline_id in done_ids

    reopened = client.patch(f"/api/deadlines/{deadline_id}", json={"status": "open"}, headers=user["headers"])
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "open"


def test_deadline_ownership_and_validation(client, user_factory, deadline_factory):
    owner = user_factory("owner")
    other = user_factory("other")
    deadline_id = deadline_factory(owner["id"], title="QA private", type_="exam", due_at=UTCNOW() + timedelta(days=1))

    other_ids = {r["id"] for r in items(client.get("/api/deadlines?status=all&limit=50", headers=other["headers"]))}
    assert deadline_id not in other_ids
    stolen = client.patch(f"/api/deadlines/{deadline_id}", json={"status": "done"}, headers=other["headers"])
    assert_error_envelope(stolen, status=404, code="DEADLINE_NOT_FOUND")

    missing = client.patch("/api/deadlines/11111111-1111-4111-8111-111111111111", json={"status": "done"}, headers=owner["headers"])
    assert_error_envelope(missing, status=404, code="DEADLINE_NOT_FOUND")
    bad_uuid = client.patch("/api/deadlines/not-a-uuid", json={"status": "done"}, headers=owner["headers"])
    assert_error_envelope(bad_uuid, status=422, code="VALIDATION_ERROR")
    bad_status = client.get("/api/deadlines?status=bogus", headers=owner["headers"])
    assert_error_envelope(bad_status, status=422, code="VALIDATION_ERROR")
    empty_patch = client.patch(f"/api/deadlines/{deadline_id}", json={}, headers=owner["headers"])
    assert_error_envelope(empty_patch, status=422, code="VALIDATION_ERROR")
