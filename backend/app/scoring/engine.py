from __future__ import annotations
from datetime import datetime, timezone
from ..utils import round2

RANKED_WEIGHTS = {
    "skill_match_max": 50,
    "interest_match_max": 20,
    "deadline_proximity_max": 20,
    "profile_fit_max": 10,
    "proximity_horizon_days": 14,
    "interest_overlap_cap": 3,
}
URGENCY_WEIGHTS = {
    "type_weights": {"exam": 5, "application": 4, "assignment": 3, "registration": 2},
    "load_per_open_item": 0.5,
    "load_cap": 20,
    "min_days_left": 0.25,
}
TEAM_WEIGHTS = {"gain_formula": "newly_covered - 0.2 * redundant", "default_limit": 3, "max_limit": 3}

WEIGHTS_BUNDLE = {"ranked": RANKED_WEIGHTS, "urgency": URGENCY_WEIGHTS, "team": TEAM_WEIGHTS}


def _norm(s: str) -> str:
    return (s or "").strip().lower()


def _overlap_count(user_values: set[str], item_values: set[str], cap: int) -> int:
    return min(len(user_values & item_values), cap)


def deadline_proximity_score(due_at: datetime | None, now: datetime) -> float:
    if due_at is None:
        return 0.0
    if due_at.tzinfo is None:
        due_at = due_at.replace(tzinfo=timezone.utc)
    days = (due_at.astimezone(timezone.utc) - now).total_seconds() / 86400.0
    horizon = RANKED_WEIGHTS["proximity_horizon_days"]
    if days < 0:
        return 0.0
    if days > horizon:
        return 0.0
    # linear: due now-ish => max, at horizon => 0
    return round2(RANKED_WEIGHTS["deadline_proximity_max"] * (1 - (days / horizon)))


def score_ranked_item(*, required_skills: list[str], tags: list[str], relevant_deadline: datetime | None,
                      user_skills: set[str], user_interests: set[str], now: datetime,
                      item_kind: str | None = None, profile: dict | None = None) -> dict:
    req = [s for s in required_skills if s]
    req_set = {s for s in req}
    matched = sorted(req_set & user_skills)
    if req:
        skill_match = round2(RANKED_WEIGHTS["skill_match_max"] * (len(matched) / len(req_set)))
    else:
        skill_match = 0.0
    tag_set = {_norm(t) for t in (tags or []) if _norm(t)}
    overlap = _overlap_count(user_interests, tag_set, RANKED_WEIGHTS["interest_overlap_cap"])
    interest_match = round2(RANKED_WEIGHTS["interest_match_max"] * (overlap / RANKED_WEIGHTS["interest_overlap_cap"])) if overlap else 0.0
    prox = deadline_proximity_score(relevant_deadline, now)
    # profile_fit: small deterministic bonus for having department/year/profile completeness + kind alignment
    fit = 0.0
    if profile:
        if profile.get("department"):
            fit += 2.5
        if profile.get("year"):
            fit += 2.5
        # small bonus if user has any matching skill (signals profile relevance)
        if matched:
            fit += 5.0
    profile_fit = round2(min(RANKED_WEIGHTS["profile_fit_max"], fit))
    total = round2(min(100.0, skill_match + interest_match + prox + profile_fit))
    components = {
        "skill_match": skill_match,
        "interest_match": interest_match,
        "deadline_proximity": prox,
        "profile_fit": profile_fit,
    }
    reasons: list[str] = []
    if matched:
        if len(matched) == 1:
            reasons.append(f"Matches {matched[0]} in your skills")
        elif len(matched) == 2:
            reasons.append(f"Matches {matched[0]} and {matched[1]} in your skills")
        else:
            reasons.append(f"Matches {', '.join(matched[:2])} and {len(matched)-2} more of your skills")
    # interest reason
    matched_interests = sorted(user_interests & tag_set)
    if matched_interests:
        # show a human-friendly one
        name = matched_interests[0].replace('-', ' ').title()
        # prefer original-cased tag feel; keep simple
        if matched_interests[0] in ("ai", "ml"):
            name = matched_interests[0].upper()
        elif matched_interests[0] == "hackathons":
            name = "Hackathons"
        elif matched_interests[0] == "internships":
            name = "Internships"
        else:
            name = matched_interests[0].replace('-', ' ').capitalize()
        reasons.append(f"{name} is in your interests")
    # deadline reason
    if relevant_deadline is not None:
        if relevant_deadline.tzinfo is None:
            relevant_deadline = relevant_deadline.replace(tzinfo=timezone.utc)
        days = (relevant_deadline.astimezone(timezone.utc) - now).total_seconds() / 86400.0
        if days >= 0:
            reasons.append(f"{'Registration closes' if item_kind=='event' else 'Deadline'} in {days:.2f} days")
    if not reasons:
        reasons.append("Recommended based on your profile")
    return {"score": total, "components": components, "reasons": reasons[:3], "matched_skills": matched}


def compute_urgency(*, due_at: datetime, type_: str, open_items: int, now: datetime) -> dict:
    if due_at.tzinfo is None:
        due_at = due_at.replace(tzinfo=timezone.utc)
    days_left_raw = (due_at.astimezone(timezone.utc) - now).total_seconds() / 86400.0
    days_left = max(0.0, days_left_raw)
    type_weight = URGENCY_WEIGHTS["type_weights"].get(type_, 1)
    load_cap = URGENCY_WEIGHTS["load_cap"]
    load = round2(URGENCY_WEIGHTS["load_per_open_item"] * min(open_items, load_cap))
    min_days = URGENCY_WEIGHTS["min_days_left"]
    base = type_weight / max(days_left, min_days)
    value = round2(base * 10 + load)
    reasons = []
    reasons.append(f"{days_left:.2f} days left")
    # label by type
    label = {"exam":"Exam","application":"Application","assignment":"Assignment","registration":"Registration"}.get(type_, type_.title())
    reasons.append(f"{label} weight {type_weight}")
    reasons.append(f"{open_items} open items")
    return {
        "value": value,
        "components": {
            "days_left": round2(days_left),
            "type_weight": type_weight,
            "load": load,
            "open_items": open_items,
        },
        "computed_at": now,
        "reasons": reasons[:3],
    }


def rank_events(events: list[dict], *, user_skills: set[str], user_interests: set[str], now: datetime, profile: dict) -> list[dict]:
    out = []
    for e in events:
        rel = e.get("registration_deadline") or e.get("starts_at")
        s = score_ranked_item(required_skills=e.get("required_skills",[]), tags=e.get("tags",[]), relevant_deadline=rel,
                              user_skills=user_skills, user_interests=user_interests, now=now, item_kind="event", profile=profile)
        row = {**e, **s}
        out.append(row)
    out.sort(key=lambda r: (-r["score"], r.get("registration_deadline") or r.get("starts_at") or datetime.max.replace(tzinfo=timezone.utc), str(r["id"])))
    return out


def rank_opportunities(opps: list[dict], *, user_skills: set[str], user_interests: set[str], now: datetime, profile: dict) -> list[dict]:
    out = []
    for o in opps:
        rel = o.get("deadline_at")
        s = score_ranked_item(required_skills=o.get("required_skills",[]), tags=o.get("tags",[]), relevant_deadline=rel,
                              user_skills=user_skills, user_interests=user_interests, now=now, item_kind="opportunity", profile=profile)
        row = {**o, **s}
        out.append(row)
    out.sort(key=lambda r: (-r["score"], r.get("deadline_at") or datetime.max.replace(tzinfo=timezone.utc), str(r["id"])))
    return out


def team_suggestions(*, target: dict, user_skills: set[str], personas: list[dict], limit: int = 3) -> dict:
    # personas: {id,name,summary,year,department,skills[],is_sample}
    required = [s for s in target.get("required_skills", []) if s]
    req_set = set(required)
    missing_initial = sorted(req_set - user_skills)
    # score each persona by gain = newly_covered_missing - 0.2*redundant
    scored = []
    for p in personas:
        pskills = set(p.get("skills", []))
        covers_missing = sorted((req_set - user_skills) & pskills)
        # redundant = number of persona skills that are not newly covering a missing required skill
        newly = covers_missing
        redundant_count = len(pskills - set(newly))
        gain = round2(len(newly) - 0.2 * redundant_count)
        scored.append({
            "id": str(p["id"]),
            "name": p["name"],
            "summary": p.get("summary"),
            "year": p.get("year"),
            "department": p.get("department"),
            "skills": sorted(pskills),
            "covers": newly,
            "gain": gain,
            "is_sample": bool(p.get("is_sample", True)),
        })
    # sort: gain desc, then name, then id; prefer those covering missing skills
    gap_fillers = [p for p in scored if len(p["covers"]) > 0]
    complements = [p for p in scored if len(p["covers"]) == 0]
    gap_fillers.sort(key=lambda p: (-p["gain"], -len(p["covers"]), p["name"], p["id"]))
    complements.sort(key=lambda p: (-p["gain"], p["name"], p["id"]))
    # select: fill gaps greedily
    selected = []
    covered = set(user_skills) & req_set
    # first pass: gap fillers
    remaining_fillers = gap_fillers[:]
    while remaining_fillers and len(selected) < limit:
        # re-evaluate gain based on remaining missing
        best_idx = None
        best_key = None
        for i, p in enumerate(remaining_fillers):
            pskills = set(p["skills"])
            newly = sorted((req_set - covered) & pskills)
            redundant_count = len(pskills - set(newly))
            gain = round2(len(newly) - 0.2 * redundant_count)
            key = (-len(newly), -gain, p["name"], p["id"])
            if best_key is None or key < best_key:
                best_key = key
                best_idx = i
        p = remaining_fillers.pop(best_idx)
        pskills = set(p["skills"])
        newly = sorted((req_set - covered) & pskills)
        redundant_count = len(pskills - set(newly))
        gain = round2(len(newly) - 0.2 * redundant_count)
        contribution = "gap_filler" if len(newly) > 0 else "complementary"
        reason = f"Covers {', '.join(newly)} you are missing" if newly else f"Adds complementary skills ({', '.join(sorted(list(pskills)[:2]))})"
        selected.append({**p, "covers": newly, "gain": gain if contribution=="gap_filler" else 0.0, "contribution": contribution, "reason": reason})
        covered |= (pskills & req_set)
        # remove any filler that no longer adds missing skills? keep but will be evaluated; they may become complement
        new_remaining = []
        for q in remaining_fillers:
            newly2 = (req_set - covered) & set(q["skills"])
            if newly2:
                new_remaining.append(q)
            else:
                complements.append(q)
        remaining_fillers = new_remaining
    # if fewer than 2 and we have complements, add complements (do not list above gap-fillers)
    if len(selected) < 2:
        for p in complements:
            if len(selected) >= limit:
                break
            if any(s["id"] == p["id"] for s in selected):
                continue
            pskills = set(p["skills"])
            # ensure doesn't displace gap fillers (we only append)
            reason = f"Adds complementary skills ({', '.join(sorted(list(pskills)[:2]))})" if pskills else "Complementary teammate"
            selected.append({**p, "covers": [], "gain": 0.0, "contribution": "complementary", "reason": reason})
    # cap at limit
    selected = selected[:limit]
    team_skills = sorted(user_skills | set().union(*[set(p["skills"]) for p in selected]) if selected else user_skills)
    covered_skills = sorted(req_set & (user_skills | set().union(*[set(p["skills"]) for p in selected])))
    missing_skills = sorted(req_set - set(covered_skills))
    gains = {p["id"]: p["gain"] for p in selected if p["contribution"] == "gap_filler"}
    peers = []
    for p in selected:
        peers.append({
            "id": p["id"],
            "name": p["name"],
            "summary": p.get("summary"),
            "year": p.get("year"),
            "department": p.get("department"),
            "skills": p["skills"],
            "covers": p["covers"],
            "gain": p["gain"],
            "contribution": p["contribution"],
            "reason": p["reason"],
            "is_sample": p.get("is_sample", True),
        })
    message = "Team coverage complete." if not missing_skills else f"{len(missing_skills)} skill(s) still missing: {', '.join(missing_skills)}"
    return {
        "target": {"id": str(target["id"]), "entity": target["entity"], "title": target["title"], "required_skills": required},
        "user": {"skills": sorted(user_skills)},
        "team": {"skills": team_skills},
        "covered_skills": covered_skills,
        "missing_skills": missing_skills,
        "initial_missing_skills": missing_initial,
        "peers": peers,
        "gains": gains,
        "message": message,
        "meta": {"computed_at": None, "weights": TEAM_WEIGHTS, "limit": limit, "sample_content": True},
    }
