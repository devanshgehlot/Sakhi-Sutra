"""Pure risk and recovery calculations for one stage team.

These functions accept plain values and never read or mutate database state.
All production counts remain pieces; rates and rejection rates are ratios.
"""

from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable, Mapping


def _non_negative_int(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a non-negative integer")
    return value


def _positive_int(name: str, value: int) -> int:
    _non_negative_int(name, value)
    if value == 0:
        raise ValueError(f"{name} must be greater than zero")
    return value


def _decimal(name: str, value, *, minimum: Decimal = Decimal(0),
             maximum: Decimal | None = None) -> Decimal:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a number")
    try:
        result = Decimal(str(value))
    except Exception as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not result.is_finite() or result < minimum or (maximum is not None and result > maximum):
        upper = f" and at most {maximum}" if maximum is not None else ""
        raise ValueError(f"{name} must be at least {minimum}{upper}")
    return result


def recent_daily_rate(approved_counts: Iterable[int], *, window: int = 3) -> float:
    """Average approved team output across the last ``window`` working days.

    ``approved_counts`` is ordered oldest to newest and may contain fewer than
    ``window`` values; omitted working days count as zero, matching the shared
    contract's fixed three-day denominator.
    """
    _positive_int("window", window)
    counts = list(approved_counts)
    if len(counts) > window:
        counts = counts[-window:]
    for count in counts:
        _non_negative_int("approved count", count)
    return float(Decimal(sum(counts)) / Decimal(window))


def projected_finish(*, done: int, daily_rate, days_left: int,
                     recent_reject_rate=0) -> int:
    """Project final accepted pieces and round to the nearest whole piece.

    Half pieces round up. ``recent_reject_rate`` is an explicit ratio from
    recent quality data (for example, 0.05 means 5%); no defect-to-time
    conversion or inferred rejection rate is applied.
    """
    _non_negative_int("done", done)
    _non_negative_int("days_left", days_left)
    rate = _decimal("daily_rate", daily_rate)
    reject_rate = _decimal("recent_reject_rate", recent_reject_rate,
                           maximum=Decimal(1))
    forecast = Decimal(done) + rate * Decimal(days_left) * (Decimal(1) - reject_rate)
    return int(forecast.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def shortfall(*, stage_qty: int, projected: int) -> int:
    """Return the number of stage pieces still forecast to be unfinished."""
    _positive_int("stage_qty", stage_qty)
    _non_negative_int("projected", projected)
    return max(0, stage_qty - projected)


def risk_band(shortfall_pct) -> str:
    """Map a shortfall fraction to the handoff's low/medium/high band."""
    pct = _decimal("shortfall_pct", shortfall_pct, maximum=Decimal(1))
    if pct < Decimal("0.05"):
        return "low"
    if pct <= Decimal("0.15"):
        return "medium"
    return "high"


def evaluate_risk(*, stage_qty: int, approved_counts: Mapping[int, int],
                  current_day: int, stage_end_day: int,
                  recent_reject_rate=0) -> dict:
    """Calculate the current stage-team risk from approved counts and quality."""
    _positive_int("stage_qty", stage_qty)
    _non_negative_int("current_day", current_day)
    _positive_int("stage_end_day", stage_end_day)
    if not isinstance(approved_counts, Mapping):
        raise ValueError("approved_counts must be a day-to-count mapping")
    cleaned: dict[int, int] = {}
    for day, count in approved_counts.items():
        _positive_int("approved-count day", day)
        _non_negative_int("approved count", count)
        if day <= current_day:
            cleaned[day] = count
    done = sum(cleaned.values())
    recent_days = range(max(1, current_day - 2), current_day + 1)
    recent_counts = [cleaned.get(day, 0) for day in recent_days]
    rate = recent_daily_rate(recent_counts)
    days_left = max(0, stage_end_day - current_day)
    projected = min(stage_qty, projected_finish(
        done=done, daily_rate=rate, days_left=days_left,
        recent_reject_rate=recent_reject_rate))
    remaining = shortfall(stage_qty=stage_qty, projected=projected)
    pct = Decimal(remaining) / Decimal(stage_qty)
    return {
        "done": done,
        "recent_daily_rate": rate,
        "days_left": days_left,
        "recent_reject_rate": float(_decimal("recent_reject_rate", recent_reject_rate,
                                              maximum=Decimal(1))),
        "projected_finish": projected,
        "shortfall": remaining,
        "shortfall_pct": float(pct),
        "risk_band": risk_band(pct),
    }


def simulate_option(*, option: str, stage_qty: int, done: int, recent_rate,
                    days_left: int, recent_reject_rate=0, team_size: int,
                    helpers: Iterable[str] | None = None, helper_factor=0.8,
                    current_hours_per_member=4.5, extra_hours=0,
                    daily_hours_cap=6, extend_days: int = 0) -> dict:
    """Return deterministic consequences for a recovery option, without mutation."""
    if option not in {"lend_helpers", "add_hours", "extend_deadline"}:
        raise ValueError("option must be lend_helpers, add_hours, or extend_deadline")
    _positive_int("stage_qty", stage_qty)
    _non_negative_int("done", done)
    _non_negative_int("days_left", days_left)
    _positive_int("team_size", team_size)
    rate = _decimal("recent_rate", recent_rate)
    reject_rate = _decimal("recent_reject_rate", recent_reject_rate,
                           maximum=Decimal(1))
    helper_factor_value = _decimal("helper_factor", helper_factor)
    affected = list(helpers or [])
    next_rate = rate
    next_days = days_left
    result_details = {}

    if option == "lend_helpers":
        if not affected:
            raise ValueError("lend_helpers requires at least one helper")
        next_rate = rate + Decimal(len(affected)) * (rate / Decimal(team_size)) * helper_factor_value
        result_details["helpers_added"] = len(affected)
    elif option == "add_hours":
        current_hours = _decimal("current_hours_per_member", current_hours_per_member)
        cap = _decimal("daily_hours_cap", daily_hours_cap)
        additional = _decimal("extra_hours", extra_hours)
        if current_hours <= 0 or cap <= 0 or current_hours > cap:
            raise ValueError("current hours must be positive and no greater than the daily cap")
        new_hours = min(cap, current_hours + additional)
        next_rate = rate * new_hours / current_hours
        result_details["hours_per_member_after_option"] = float(new_hours)
        result_details["extra_hours_applied"] = float(new_hours - current_hours)
    else:
        _positive_int("extend_days", extend_days)
        next_days += extend_days
        result_details["extra_days"] = extend_days

    finish = min(stage_qty, projected_finish(
        done=done, daily_rate=next_rate, days_left=next_days,
        recent_reject_rate=reject_rate))
    remaining = shortfall(stage_qty=stage_qty, projected=finish)
    pct = Decimal(remaining) / Decimal(stage_qty)
    return {
        "option": option,
        "projected_finish": finish,
        "shortfall": remaining,
        "shortfall_pct": float(pct),
        "risk_band": risk_band(pct),
        "who_is_affected": affected if option == "lend_helpers" else [],
        "rate_after_option": float(next_rate),
        "days_left_after_option": next_days,
        **result_details,
    }
