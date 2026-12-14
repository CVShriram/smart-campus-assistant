"""Team formation: complementary peers, honest missing skills, target validation."""

from __future__ import annotations

import pytest

from tests.conftest import assert_error_envelope

pytestmark = pytest.mark.db

TARGET_REQUIRED = {"Flutter", "UI Design", "Kubernetes"}


def suggest(client, user, target_id, target_type="event"):
    return client.get(
        f"/api/teams/suggest?target_id={target_id}&target_type={target_type}",
        headers=user["headers"],
    )


def test_team_for_event_reports_initial_and_remaining_gaps(client, user_factory, catalogue):
    user = user_factory("team", skills=["Python"], interests=["design"])
    resp = suggest(client, user, catalogue["events"]["team"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert set(body["initial_missing_skills"]) == TARGET_REQUIRED
    assert body["user"]["skills"] == ["Python"]
    peers = body["peers"]
    assert 1 <= len(peers) <= 3
    assert peers[0]["contribution"] == "gap_filler"
    covered = {skill for peer in peers for skill in peer["covers"]}
    assert covered & TARGET_REQUIRED
    assert set(body["missing_skills"]) == TARGET_REQUIRED - covered
    assert body["message"]
    if body["missing_skills"]:
        for skill in body["missing_skills"]:
            assert skill in body["message"]


def test_team_for_opportunity_uses_required_skills(client, user_factory, catalogue):
    user = user_factory("team-opp", skills=["Flutter"])
    resp = suggest(client, user, catalogue["opportunities"]["competition"], target_type="opportunity")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["target"]["entity"] == "opportunity"
    assert set(body["target"]["required_skills"]) == TARGET_REQUIRED
    assert "Flutter" not in body["initial_missing_skills"]
    assert set(body["initial_missing_skills"]) == {"UI Design", "Kubernetes"}


def test_team_complete_when_user_has_every_required_skill(client, user_factory, catalogue):
    user = user_factory("team-complete", skills=["Flutter", "UI Design", "Kubernetes"])
    resp = suggest(client, user, catalogue["events"]["team"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["missing_skills"] == []
    assert body["message"] == "Team coverage complete."


def test_team_validation_and_auth(client, user_factory, catalogue):
    user = user_factory("team-errors")
    missing = client.get("/api/teams/suggest", headers=user["headers"])
    assert_error_envelope(missing, status=422, code="VALIDATION_ERROR")
    unknown = suggest(client, user, "11111111-1111-4111-8111-111111111111")
    assert_error_envelope(unknown, status=404, code="TEAM_TARGET_NOT_FOUND")
    bad_type = suggest(client, user, catalogue["events"]["team"], target_type="bogus")
    assert_error_envelope(bad_type, status=422, code="VALIDATION_ERROR")
    assert_error_envelope(client.get("/api/teams/suggest?target_id=x"), status=401, code="UNAUTHORIZED")
