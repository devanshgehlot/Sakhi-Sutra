"""Stage-team scoring and daily target calculations."""


def score_candidate(*, skill: int, available: bool, defect_rate_pct: int,
                    fairness_debt: int | None) -> dict:
    """Score inputs use integer percentages; return components and 0..1 score.

    A missing quantitative fairness history is reported as unavailable and
    treated as neutral (0) until prior-order data exists.
    """
    if not available or skill <= 0:
        return {"eligible": False, "score": 0, "components": {"skill": skill,
                "availability": int(available), "defect_rate": defect_rate_pct,
                "fairness_debt": fairness_debt}}
    fair = 0 if fairness_debt is None else max(0, min(100, fairness_debt))
    components = {
        "skill": min(100, skill),
        "availability": 100,
        "quality": max(0, 100 - defect_rate_pct),
        "fairness_debt": fair,
        "fairness_history_available": fairness_debt is not None,
    }
    # Weighted formula from the contract, normalized to a 0..1 score.
    weighted = (40 * components["skill"] + 20 * components["availability"] +
                20 * components["quality"] + 20 * fair)
    return {"eligible": True, "score": weighted / 10000, "components": components}


def make_daily_targets(*, start_day: int, end_day: int, base_target: int,
                       approved_counts: dict[int, int], upstream_counts: dict[int, int] | None = None,
                       prior_stage: bool = False) -> list[dict]:
    """Compute carry-over and upstream-capped targets for each work day."""
    carry = 0
    cumulative_target = 0
    cumulative_actual = 0
    rows = []
    upstream_counts = upstream_counts or {}
    for day in range(start_day, end_day + 1):
        target_before_cap = base_target + carry
        cumulative_target += target_before_cap
        upstream_available = upstream_counts.get(day, 0)
        remaining_upstream = max(0, upstream_available - cumulative_actual) if prior_stage else target_before_cap
        total_target = min(target_before_cap, remaining_upstream)
        actual = max(0, approved_counts.get(day, 0))
        rows.append({"day": day, "base_target": base_target, "carry_over": carry,
                     "target_before_upstream_cap": target_before_cap,
                     "upstream_cap": remaining_upstream if prior_stage else None,
                     "total_target": total_target, "actual_approved": actual})
        cumulative_actual += actual
        carry = max(0, total_target - actual)
    return rows
