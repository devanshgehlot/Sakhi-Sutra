"""Order governance presets and vote tallying."""

PRESETS = {
    "protective": {"rework_preset": "protective", "retention_pct": 0,
        "liability_cap_pct": 20, "liability_level": "team", "pay_split": "by_hours",
        "surplus_rule": "proportional_to_hours", "daily_hours_cap": 6, "helper_factor": 0.8,
        "material_loss_policy": {"workmanship": "group_surplus", "material_or_spec": "group_surplus", "handling": "group_surplus"},
        "rework_penalty_pct": 0, "quorum": {"leader": True, "members_min": 2}},
    "balanced": {"rework_preset": "balanced", "retention_pct": 5,
        "liability_cap_pct": 20, "liability_level": "team", "pay_split": "by_hours",
        "surplus_rule": "proportional_to_hours", "daily_hours_cap": 6, "helper_factor": 0.8,
        "material_loss_policy": {"workmanship": "team_capped", "material_or_spec": "group_surplus", "handling": "group_surplus"},
        "rework_penalty_pct": 0, "quorum": {"leader": True, "members_min": 2}},
    "strict": {"rework_preset": "strict", "retention_pct": 10,
        "liability_cap_pct": 20, "liability_level": "team", "pay_split": "by_hours",
        "surplus_rule": "proportional_to_hours", "daily_hours_cap": 6, "helper_factor": 0.8,
        "material_loss_policy": {"workmanship": "team_capped", "material_or_spec": "group_surplus", "handling": "group_surplus"},
        "rework_penalty_pct": 25, "quorum": {"leader": True, "members_min": 2}},
}


def resolve_rules(data: dict) -> dict:
    preset = data.get("rework_preset", "balanced")
    if preset not in PRESETS:
        raise ValueError("rework_preset must be protective, balanced, or strict")
    result = {**PRESETS[preset], **data}
    result["material_loss_policy"] = {**PRESETS[preset]["material_loss_policy"],
                                      **data.get("material_loss_policy", {})}
    result["quorum"] = {**PRESETS[preset]["quorum"], **data.get("quorum", {})}
    for key in ("retention_pct", "liability_cap_pct", "rework_penalty_pct"):
        value = result[key]
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 100:
            raise ValueError(f"{key} must be an integer percentage from 0 to 100")
    if result["surplus_rule"] not in {"equal", "proportional_to_hours", "proportional_to_wages"}:
        raise ValueError("surplus_rule is invalid")
    if result["pay_split"] != "by_hours":
        raise ValueError("pay_split must be by_hours")
    if result["liability_level"] not in {"team", "group"}:
        raise ValueError("liability_level must be team or group")
    quorum = result["quorum"]
    if not isinstance(quorum.get("members_min"), int) or quorum["members_min"] < 0:
        raise ValueError("quorum.members_min must be a non-negative integer")
    return result


def tally_vote(votes: list[dict], quorum: dict) -> dict:
    """Tally one vote per distinct actor; requires leader and minimum members."""
    actors = set()
    leader_voted = False
    member_count = 0
    yes_count = 0
    for vote in votes:
        actor_id = vote.get("actor_id")
        role = vote.get("role")
        choice = vote.get("choice")
        if not actor_id or actor_id in actors:
            raise ValueError("each vote needs a unique actor_id")
        if role not in {"leader", "member", "team_lead"}:
            raise ValueError("vote role must be leader, member, or team_lead")
        if not isinstance(choice, bool):
            raise ValueError("vote choice must be true or false")
        actors.add(actor_id)
        leader_voted |= role == "leader"
        member_count += role in {"member", "team_lead"}
        yes_count += choice
    quorum_met = (not quorum.get("leader", True) or leader_voted) and member_count >= quorum.get("members_min", 2)
    passed = quorum_met and yes_count > len(votes) / 2
    return {"quorum_met": quorum_met, "passed": passed,
            "votes_for": yes_count, "votes_against": len(votes) - yes_count,
            "member_votes": member_count, "leader_voted": leader_voted}
