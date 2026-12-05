"""Whole-rupee settlement allocation using largest-remainder rounding."""


def apportion(total: int, weights: dict[str, int]) -> dict[str, int]:
    if total < 0 or any(w < 0 for w in weights.values()):
        raise ValueError("amounts and weights must be non-negative integers")
    eligible = {key: weight for key, weight in weights.items() if weight > 0}
    if not eligible or total == 0:
        return {key: 0 for key in weights}
    denominator = sum(eligible.values())
    shares = {key: (total * weight) // denominator for key, weight in eligible.items()}
    remainders = {key: (total * weight) % denominator for key, weight in eligible.items()}
    left = total - sum(shares.values())
    for key in sorted(eligible, key=lambda k: (-remainders[k], k))[:left]:
        shares[key] += 1
    return {key: shares.get(key, 0) for key in weights}


def split_stage_pool(pool: int, member_hours: dict[str, int], retention_pct: int) -> dict:
    positive = {member: hours for member, hours in member_hours.items() if hours > 0}
    gross = apportion(pool, positive)
    retention_total = (pool * retention_pct + 50) // 100
    retention = apportion(retention_total, gross)
    return {member: {"gross": gross.get(member, 0),
                     "retention": retention.get(member, 0),
                     "liability": 0,
                     "net": gross.get(member, 0) - retention.get(member, 0)}
            for member in positive}
