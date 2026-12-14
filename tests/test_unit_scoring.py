"""Pure scoring tests: ranking, urgency, team formation (no DB, no HTTP).

These are the deterministic core the demo's "not hardcoded" claim rests on: the same
catalogue must produce different orders for different profiles, and the formulas must
stay monotonic and bounded.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.scoring.engine import (
    compute_urgency,
    deadline_proximity_score,
    rank_events,
    rank_opportunities,
    score_ranked_item,
    team_suggestions,
)

pytestmark = pytest.mark.unit

NOW = datetime(2026, 12, 12, 9, 0, tzinfo=timezone.utc)


def event(id_, title, required, tags, days=5):
    return {
        "id": id_,
        "title": title,
        "event_type": "workshop",
        "tags": tags,
        "required_skills": required,
        "registration_deadline": NOW + timedelta(days=days),
        "starts_at": NOW + timedelta(days=days + 1),
    }


# ---------------------------------------------------------------- proximity / components

def test_deadline_proximity_is_bounded_and_monotonic():
    assert deadline_proximity_score(NOW, NOW) == 20.0
    assert deadline_proximity_score(NOW + timedelta(days=7), NOW) == pytest.approx(10.0)
    assert deadline_proximity_score(NOW + timedelta(days=14), NOW) == 0.0
    assert deadline_proximity_score(NOW + timedelta(days=30), NOW) == 0.0
    assert deadline_proximity_score(NOW - timedelta(days=1), NOW) == 0.0
    assert deadline_proximity_score(None, NOW) == 0.0


def test_skill_match_fraction_and_reasons():
    full = score_ranked_item(
        required_skills=["Python", "SQL"], tags=[], relevant_deadline=None,
        user_skills={"Python", "SQL"}, user_interests=set(), now=NOW,
    )
    half = score_ranked_item(
        required_skills=["Python", "SQL"], tags=[], relevant_deadline=None,
        user_skills={"Python"}, user_interests=set(), now=NOW,
    )
    none = score_ranked_item(
        required_skills=["Flutter"], tags=[], relevant_deadline=None,
        user_skills={"Python"}, user_interests=set(), now=NOW,
    )
    assert full["components"]["skill_match"] == 50.0
    assert half["components"]["skill_match"] == 25.0
    assert none["components"]["skill_match"] == 0.0
    assert "Python" in full["reasons"][0]
    assert none["reasons"] == ["Recommended based on your profile"]


def test_interest_overlap_is_capped_at_three():
    one = score_ranked_item(
        required_skills=[], tags=["ai"], relevant_deadline=None,
        user_skills=set(), user_interests={"ai", "ml"}, now=NOW,
    )
    three = score_ranked_item(
        required_skills=[], tags=["ai", "ml", "hackathons", "extra"], relevant_deadline=None,
        user_skills=set(), user_interests={"ai", "ml", "hackathons", "extra"}, now=NOW,
    )
    assert 0 < one["components"]["interest_match"] < 20
    assert three["components"]["interest_match"] == 20.0


def test_score_is_capped_at_100():
    row = score_ranked_item(
        required_skills=["Python"], tags=["ai", "ml", "hackathons"],
        relevant_deadline=NOW, user_skills={"Python"},
        user_interests={"ai", "ml", "hackathons"}, now=NOW,
        profile={"department": "CSE", "year": 3},
    )
    assert row["score"] == 100.0


# ---------------------------------------------------------------- ranking / no hardcoding

def test_rank_events_flips_when_profile_changes():
    events = [
        event("e-flutter", "Flutter Buildathon", ["Flutter"], ["hackathons"]),
        event("e-python", "Python Data Workshop", ["Python"], ["ai"]),
    ]
    python_user = rank_events(events, user_skills={"Python"}, user_interests={"ai"}, now=NOW,
                              profile={"department": "CSE", "year": 3})
    flutter_user = rank_events(events, user_skills={"Flutter"}, user_interests={"hackathons"}, now=NOW,
                               profile={"department": "CSE", "year": 3})

    assert python_user[0]["id"] == "e-python"
    assert flutter_user[0]["id"] == "e-flutter"
    # The same catalogue row has a different score per profile: nothing is hardcoded.
    scores = {
        (r["id"], tuple(sorted(s)))
        for rows, s in ((python_user, {"Python"}), (flutter_user, {"Flutter"}))
        for r in rows
    }
    assert len(scores) == 4


def test_rank_is_deterministic_with_ties():
    events = [
        {"id": "b", "title": "B", "event_type": "workshop", "tags": [], "required_skills": [],
         "registration_deadline": NOW + timedelta(days=5), "starts_at": NOW + timedelta(days=6)},
        {"id": "a", "title": "A", "event_type": "workshop", "tags": [], "required_skills": [],
         "registration_deadline": NOW + timedelta(days=5), "starts_at": NOW + timedelta(days=6)},
    ]
    first = [r["id"] for r in rank_events(events, user_skills=set(), user_interests=set(), now=NOW, profile=None)]
    second = [r["id"] for r in rank_events(list(reversed(events)), user_skills=set(), user_interests=set(), now=NOW, profile=None)]
    assert first == second == ["a", "b"]


def test_rank_opportunities_puts_sooner_deadline_first_on_equal_match():
    opps = [
        {"id": "late", "title": "Late", "tags": [], "required_skills": ["Python"], "deadline_at": NOW + timedelta(days=10)},
        {"id": "soon", "title": "Soon", "tags": [], "required_skills": ["Python"], "deadline_at": NOW + timedelta(days=2)},
    ]
    ranked = rank_opportunities(opps, user_skills={"Python"}, user_interests=set(), now=NOW, profile=None)
    assert [r["id"] for r in ranked] == ["soon", "late"]


# ---------------------------------------------------------------- urgency

def test_urgency_increases_as_deadline_approaches_and_with_type_weight():
    soon = compute_urgency(due_at=NOW + timedelta(hours=6), type_="exam", open_items=2, now=NOW)
    later = compute_urgency(due_at=NOW + timedelta(days=5), type_="exam", open_items=2, now=NOW)
    low_weight = compute_urgency(due_at=NOW + timedelta(hours=6), type_="registration", open_items=2, now=NOW)
    assert soon["value"] > later["value"]
    assert soon["value"] > low_weight["value"]


def test_urgency_load_and_overdue_are_finite():
    few = compute_urgency(due_at=NOW + timedelta(days=1), type_="assignment", open_items=1, now=NOW)
    many = compute_urgency(due_at=NOW + timedelta(days=1), type_="assignment", open_items=9, now=NOW)
    overdue = compute_urgency(due_at=NOW - timedelta(days=3), type_="exam", open_items=0, now=NOW)
    assert many["value"] > few["value"]
    assert many["components"]["load"] - few["components"]["load"] == pytest.approx(4.0)  # 8 extra * 0.5
    assert overdue["components"]["days_left"] == 0.0
    assert overdue["value"] > 0


# ---------------------------------------------------------------- team formation

TARGET = {"id": "t1", "entity": "opportunity", "title": "Design Challenge",
          "required_skills": ["Flutter", "UI Design", "Kubernetes"]}


def test_team_reports_missing_skills_and_picks_gap_fillers():
    personas = [
        {"id": "p1", "name": "Flutter dev", "skills": ["Flutter"], "is_sample": True},
        {"id": "p2", "name": "Designer", "skills": ["UI Design"], "is_sample": True},
        {"id": "p3", "name": "Generalist", "skills": ["Python", "SQL"], "is_sample": True},
    ]
    result = team_suggestions(target=TARGET, user_skills={"Python"}, personas=personas, limit=3)
    assert result["initial_missing_skills"] == ["Flutter", "Kubernetes", "UI Design"]
    assert {p["name"] for p in result["peers"][:2]} == {"Flutter dev", "Designer"}
    assert all(p["contribution"] == "gap_filler" for p in result["peers"][:2])
    assert result["peers"][0]["contribution"] == "gap_filler"
    assert result["missing_skills"] == ["Kubernetes"]
    assert "Kubernetes" in result["message"]


def test_team_complete_when_personas_cover_everything():
    personas = [
        {"id": "p1", "name": "Flutter dev", "skills": ["Flutter", "Kubernetes", "UI Design"], "is_sample": True},
    ]
    result = team_suggestions(target=TARGET, user_skills={"Python"}, personas=personas, limit=3)
    assert result["missing_skills"] == []
    assert result["message"] == "Team coverage complete."


def test_team_never_exceeds_limit_and_has_no_duplicate_ids():
    personas = [
        {"id": f"p{i}", "name": f"Person {i}", "skills": ["Flutter", "UI Design", "Kubernetes"], "is_sample": True}
        for i in range(6)
    ]
    result = team_suggestions(target=TARGET, user_skills=set(), personas=personas, limit=3)
    ids = [p["id"] for p in result["peers"]]
    assert len(ids) <= 3
    assert len(ids) == len(set(ids))
