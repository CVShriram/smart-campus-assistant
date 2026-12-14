"""Events and opportunities: ranked lists, registration/tracking, auto-deadlines, idempotency."""

from __future__ import annotations

import pytest

from tests.conftest import assert_error_envelope

pytestmark = pytest.mark.db


def test_event_list_is_ranked_and_shaped(client, user_factory, catalogue):
    user = user_factory("events", skills=["Flutter"], interests=["hackathons"])
    resp = client.get("/api/events?limit=50", headers=user["headers"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["meta"]["total"] >= 4
    assert body["meta"]["returned"] == len(body["items"])
    for item in body["items"]:
        for key in ("id", "title", "type", "starts_at", "score", "components", "reasons", "is_registered", "required_skills"):
            assert key in item, (key, item)
        assert 0 <= item["score"] <= 100
    scores = [item["score"] for item in body["items"]]
    assert scores == sorted(scores, reverse=True)
    assert body["items"][0]["score"] >= 50  # Flutter + hackathons user matches the QA Flutter sprint


def test_register_creates_deadline_and_is_idempotent(client, user_factory, catalogue):
    user = user_factory("register", skills=["Flutter"])
    event_id = catalogue["events"]["flutter"]
    first = client.post(f"/api/events/{event_id}/register", headers=user["headers"])
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["created"] is True
    assert body["registration"]["source_type"] == "event"
    deadline_id = body["deadline"]["id"]
    assert body["deadline"]["type"] == "registration"
    assert body["deadline"]["source"] == {"type": "event", "id": event_id, "title": "[QA] Flutter Build Sprint"}
    assert body["deadline"]["urgency"]["value"] > 0

    second = client.post(f"/api/events/{event_id}/register", headers=user["headers"])
    assert second.status_code == 200, second.text
    assert second.json()["created"] is False
    assert second.json()["already_registered"] is True
    assert second.json()["deadline"]["id"] == deadline_id  # no duplicate deadline

    listed = {item["id"]: item for item in client.get("/api/events?limit=50", headers=user["headers"]).json()["items"]}
    assert listed[event_id]["is_registered"] is True

    deadlines = client.get("/api/deadlines?status=open&limit=50", headers=user["headers"]).json()["items"]
    assert deadline_id in {d["id"] for d in deadlines}


def test_register_closed_and_unknown_events(client, user_factory, catalogue):
    user = user_factory("register-errors")
    closed = client.post(f"/api/events/{catalogue['events']['closed']}/register", headers=user["headers"])
    assert_error_envelope(closed, status=409, code="REGISTRATION_CLOSED")

    unknown = client.post("/api/events/11111111-1111-4111-8111-111111111111/register", headers=user["headers"])
    assert_error_envelope(unknown, status=404, code="EVENT_NOT_FOUND")

    bad = client.post("/api/events/not-a-uuid/register", headers=user["headers"])
    assert_error_envelope(bad, status=422, code="VALIDATION_ERROR")

    bad_filter = client.get("/api/events?type=bogus", headers=user["headers"])
    assert_error_envelope(bad_filter, status=422, code="VALIDATION_ERROR")


def test_opportunity_list_has_all_kinds_and_scores(client, user_factory, catalogue):
    user = user_factory("opps", skills=["Python"], interests=["internships"])
    resp = client.get("/api/opportunities?limit=50", headers=user["headers"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    kinds = {item["kind"] for item in body["items"]}
    assert {"internship", "competition", "scholarship", "project"} <= kinds
    scores = [item["score"] for item in body["items"]]
    assert scores == sorted(scores, reverse=True)
    for item in body["items"]:
        assert "is_tracked" in item
        assert 0 <= item["score"] <= 100


def test_track_opportunity_creates_deadline_and_is_idempotent(client, user_factory, catalogue):
    user = user_factory("track")
    opp_id = catalogue["opportunities"]["internship"]
    first = client.post(f"/api/opportunities/{opp_id}/track", headers=user["headers"])
    assert first.status_code == 200, first.text
    body = first.json()
    assert "registration" in body and "deadline" in body
    deadline_id = body["deadline"]["id"]
    assert body["deadline"]["type"] == "application"
    assert body["deadline"]["source_type"] == "opportunity"

    second = client.post(f"/api/opportunities/{opp_id}/track", headers=user["headers"])
    assert second.status_code == 200
    assert second.json()["deadline"]["id"] == deadline_id

    listed = {item["id"]: item for item in client.get("/api/opportunities?limit=50", headers=user["headers"]).json()["items"]}
    assert listed[opp_id]["is_tracked"] is True


def test_track_opportunity_errors(client, user_factory, catalogue):
    user = user_factory("track-errors")
    unknown = client.post("/api/opportunities/11111111-1111-4111-8111-111111111111/track", headers=user["headers"])
    assert_error_envelope(unknown, status=404, code="OPPORTUNITY_NOT_FOUND")
    no_deadline = client.post(f"/api/opportunities/{catalogue['opportunities']['no_deadline']}/track", headers=user["headers"])
    assert_error_envelope(no_deadline, status=409, code="NO_DEADLINE_TO_TRACK")
    bad = client.post("/api/opportunities/not-a-uuid/track", headers=user["headers"])
    assert_error_envelope(bad, status=422, code="VALIDATION_ERROR")
