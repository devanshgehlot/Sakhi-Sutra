"""Database-to-plain-input adapter shared by risk API and Recovery tools."""

from sqlalchemy.orm import Session

from app.engines.risk import evaluate_risk
from app.models import (Attendance, DailyTarget, Order, QualityCheck, Rule, Stage,
                        MemberSkill, Team, TeamEntry, TeamMember)


# Planned hours from the Section 5 demo seed; the Stage model does not store
# the schedule yet. The Recovery tool uses these only for the seeded stages.
PLANNED_HOURS_PER_MEMBER = {"cutting": 4.0, "stitching": 4.5, "finishing": 3.0}


def _eligible_helper_ids(db: Session, *, team_id: str, stage: str,
                         current_day: int, active_member_ids: list[str]) -> list[str]:
    next_day = current_day + 1
    candidates = []
    for skill in db.query(MemberSkill).filter_by(stage=stage).all():
        member_id = skill.member_id
        if member_id in active_member_ids:
            continue
        active_assignment = (db.query(TeamMember)
            .filter(TeamMember.member_id == member_id,
                    TeamMember.from_day <= next_day,
                    TeamMember.to_day >= next_day)
            .first())
        if not active_assignment:
            candidates.append(member_id)
    return candidates


def load_team_risk_context(db: Session, order_id: str, team_id: str) -> dict | None:
    """Collect recorded data, then call the pure risk engine without mutations."""
    order = db.get(Order, order_id)
    team = db.get(Team, team_id)
    if not order or not team or team.order_id != order_id:
        return None
    stage = db.query(Stage).filter_by(order_id=order_id, stage=team.stage).first()
    if not stage:
        return None

    entries = db.query(TeamEntry).filter(
        TeamEntry.team_id == team_id,
        TeamEntry.status == "approved",
        TeamEntry.day <= order.current_day,
    ).all()
    approved_counts = {}
    for entry in entries:
        approved_counts[entry.day] = approved_counts.get(entry.day, 0) + entry.qty

    quality_checks = (db.query(QualityCheck)
        .filter(QualityCheck.team_id == team_id, QualityCheck.day <= order.current_day)
        .order_by(QualityCheck.day.desc(), QualityCheck.id.desc())
        .limit(3).all())
    sample_size = sum(row.sample_size for row in quality_checks)
    defects = sum(row.defects for row in quality_checks)
    reject_rate = defects / sample_size if sample_size else 0.0

    risk = evaluate_risk(stage_qty=stage.qty, approved_counts=approved_counts,
        current_day=order.current_day, stage_end_day=stage.end_day,
        recent_reject_rate=reject_rate)
    cumulative_target = sum(row.total_target for row in db.query(DailyTarget).filter(
        DailyTarget.team_id == team_id, DailyTarget.day <= order.current_day).all())
    active_members = db.query(TeamMember).filter(
        TeamMember.team_id == team_id,
        TeamMember.from_day <= max(1, order.current_day),
        TeamMember.to_day >= max(1, order.current_day),
    ).all()
    rules = db.get(Rule, order_id)
    rule_data = (rules.data or {}) if rules else {}

    return {
        "order": order,
        "team": team,
        "stage": stage,
        "approved_counts": approved_counts,
        "risk": risk,
        "target": cumulative_target,
        "actual": risk["done"],
        "reject_sample_size": sample_size,
        "reject_count": defects,
        "reject_rate_source": "recent_quality_checks" if sample_size else "no_recent_sample",
        "team_size": len(active_members),
        "active_member_ids": [row.member_id for row in active_members],
        "available_helpers": _eligible_helper_ids(db, team_id=team_id,
            stage=team.stage, current_day=order.current_day,
            active_member_ids=[row.member_id for row in active_members]),
        "helper_factor": float(rule_data.get("helper_factor", 0.8)),
        "daily_hours_cap": float(rule_data.get("daily_hours_cap", 6)),
        "current_hours_per_member": PLANNED_HOURS_PER_MEMBER.get(team.stage),
    }
