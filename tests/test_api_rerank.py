"""P1 proof: the same catalogue re-ranks after a real profile edit.

No recommendation is stored or hardcoded: two calls to the same endpoint, one skill added,
must change scores, order and reasons deterministically.
"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.db


def by_id(payload):
    return {item["id"]: item for item in payload["items"]}


def ranked_ids(payload):
    return [item["id"] for item in payload["items"]]


def test_events_rerank_after_adding_flutter(client, user_factory, catalogue):
    user = user_factory("rerank-events", skills=["Python"], interests=["ai"])
    before = client.get("/api/events?limit=50", headers=user["headers"])
    assert before.status_code == 200, before.text
    b = by_id(before.json())
    flutter_id = catalogue["events"]["flutter"]
    python_id = catalogue["events"]["python"]
    assert flutter_id in b and python_id in b

    assert b[python_id]["score"] > b[flutter_id]["score"]
    assert b[flutter_id]["components"]["skill_match"] == 0

    added = client.post("/api/me/skills", json={"skill": "Flutter"}, headers=user["headers"])
    assert added.status_code == 200, added.text

    after = client.get("/api/events?limit=50", headers=user["headers"])
    assert after.status_code == 200, after.text
    a = by_id(after.json())

    assert a[flutter_id]["score"] > b[flutter_id]["score"]
    assert a[flutter_id]["components"]["skill_match"] > 0
    assert a[flutter_id]["score"] - b[flutter_id]["score"] >= 1.0
    assert any("Flutter" in reason for reason in a[flutter_id]["reasons"])

    order_before = ranked_ids(before.json())
    order_after = ranked_ids(after.json())
    assert order_before.index(flutter_id) > order_after.index(flutter_id)


def test_opportunities_rerank_after_adding_flutter(client, user_factory, catalogue):
    user = user_factory("rerank-opps", skills=["Python"], interests=["internships"])
    before = client.get("/api/opportunities?limit=50", headers=user["headers"])
    assert before.status_code == 200, before.text
    competition_id = catalogue["opportunities"]["competition"]
    b = by_id(before.json())[competition_id]
    assert b["components"]["skill_match"] == 0  # required: Flutter, UI Design, Kubernetes

    assert client.post("/api/me/skills", json={"skill": "Flutter"}, headers=user["headers"]).status_code == 200

    after = client.get("/api/opportunities?limit=50", headers=user["headers"])
    a = by_id(after.json())[competition_id]
    assert a["components"]["skill_match"] > 0
    assert a["score"] > b["score"]
    assert any("Flutter" in reason for reason in a["reasons"])


def test_different_profiles_get_different_results(client, user_factory, catalogue):
    flutter_user = user_factory("persona-flutter", skills=["Flutter"], interests=["design"])
    python_user = user_factory("persona-python", skills=["Python"], interests=["ai"])

    flutter_payload = client.get("/api/events?limit=50", headers=flutter_user["headers"]).json()
    python_payload = client.get("/api/events?limit=50", headers=python_user["headers"]).json()
    f = by_id(flutter_payload)
    p = by_id(python_payload)

    flutter_id = catalogue["events"]["flutter"]
    python_id = catalogue["events"]["python"]
    assert f[flutter_id]["score"] > f[python_id]["score"]
    assert p[python_id]["score"] > p[flutter_id]["score"]
    assert ranked_ids(flutter_payload) != ranked_ids(python_payload)


def test_profile_update_also_reranks(client, user_factory, catalogue):
    user = user_factory("rerank-profile", skills=[], interests=[])
    flutter_id = catalogue["events"]["flutter"]
    before = by_id(client.get("/api/events?limit=50", headers=user["headers"]).json())[flutter_id]
    assert before["components"]["skill_match"] == 0

    resp = client.put("/api/me/profile", json={"skills": ["Flutter"], "interests": ["hackathons"]}, headers=user["headers"])
    assert resp.status_code == 200, resp.text

    after = by_id(client.get("/api/events?limit=50", headers=user["headers"]).json())[flutter_id]
    assert after["score"] > before["score"]
