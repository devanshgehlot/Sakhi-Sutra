from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_api_key
from app.engines.risk import simulate_option as calculate_option
from app.models import MemberSkill, TeamMember
from app.risk_context import load_team_risk_context

router = APIRouter(prefix="/agent-tools", dependencies=[Depends(require_api_key)])

RiskBand = Literal["low", "medium", "high"]
RecoveryOption = Literal["lend_helpers", "add_hours", "extend_deadline"]


class ShortfallResponse(BaseModel):
    stub: bool
    order_id: str
    team_id: str
    stage: str
    current_day: int
    stage_qty: int
    target: int
    actual: int
    recent_daily_rate: float
    recent_reject_rate: float
    reject_rate_source: str
    projected_finish: int
    shortfall: int
    shortfall_pct: float
    risk_band: RiskBand
    days_left: int
    available_helpers: list[str]
    current_hours_per_member: float | None
    daily_hours_cap: float


class SimulateOptionRequest(BaseModel):
    """Inputs for a read-only recovery simulation; this tool never applies changes."""

    order_id: str = "order-school-shirts"
    team_id: str
    option: RecoveryOption
    helpers: list[str] = Field(default_factory=list)
    extra_hours: float | None = Field(default=None, ge=0)
    extend_days: int | None = Field(default=None, ge=1)

    @field_validator("extra_hours", mode="before")
    @classmethod
    def reject_boolean_hours(cls, value):
        if isinstance(value, bool):
            raise ValueError("extra_hours must be a number, not a boolean")
        return value

    @field_validator("extend_days", mode="before")
    @classmethod
    def reject_boolean_days(cls, value):
        if isinstance(value, bool):
            raise ValueError("extend_days must be an integer, not a boolean")
        return value


class SimulateOptionResponse(BaseModel):
    stub: bool
    order_id: str
    team_id: str
    option: RecoveryOption
    who_is_affected: list[str]
    projected_finish: int
    shortfall: int
    shortfall_pct: float
    risk_band: RiskBand
    rate_after_option: float
    days_left_after_option: int
    helpers_added: int | None = None
    hours_per_member_after_option: float | None = None
    extra_hours_applied: float | None = None
    extra_days: int | None = None


def _get_context(db: Session, order_id: str, team_id: str) -> dict:
    context = load_team_risk_context(db, order_id, team_id)
    if not context:
        raise HTTPException(404, detail="Order, stage team, or stage was not found")
    return context


@router.get(
    "/shortfall",
    response_model=ShortfallResponse,
    summary="Get the current shortfall for a stage team",
    description=(
        "Read-only Recovery Agent tool. Uses approved team counts and the last "
        "three recorded quality samples. It does not change the order or team."
    ),
)
def get_shortfall(order_id: str = "order-school-shirts", team_id: str = "team-stitching",
                  db: Session = Depends(get_db)):
    context = _get_context(db, order_id, team_id)
    risk = context["risk"]
    return {
        "stub": False,
        "order_id": order_id,
        "team_id": team_id,
        "stage": context["team"].stage,
        "current_day": context["order"].current_day,
        "stage_qty": context["stage"].qty,
        "target": context["target"],
        "actual": context["actual"],
        "recent_daily_rate": risk["recent_daily_rate"],
        "recent_reject_rate": risk["recent_reject_rate"],
        "reject_rate_source": context["reject_rate_source"],
        "projected_finish": risk["projected_finish"],
        "shortfall": risk["shortfall"],
        "shortfall_pct": risk["shortfall_pct"],
        "risk_band": risk["risk_band"],
        "days_left": risk["days_left"],
        "available_helpers": context["available_helpers"],
        "current_hours_per_member": context["current_hours_per_member"],
        "daily_hours_cap": context["daily_hours_cap"],
    }


@router.post(
    "/simulate-option",
    response_model=SimulateOptionResponse,
    summary="Simulate one recovery option",
    description=(
        "Read-only Recovery Agent tool. Returns consequences calculated from "
        "recorded order data. It never approves or executes an option."
    ),
)
def simulate_option(payload: SimulateOptionRequest, db: Session = Depends(get_db)):
    context = _get_context(db, payload.order_id, payload.team_id)
    risk = context["risk"]
    if not context["team_size"]:
        raise HTTPException(409, detail="The stage team has no members active on the current day")

    if payload.option == "lend_helpers":
        if not payload.helpers:
            raise HTTPException(422, detail="lend_helpers requires at least one helper ID")
        if len(payload.helpers) != len(set(payload.helpers)):
            raise HTTPException(422, detail="helpers must not contain duplicate member IDs")
        for member_id in payload.helpers:
            skill = db.query(MemberSkill).filter_by(
                member_id=member_id, stage=context["team"].stage).first()
            if not skill:
                raise HTTPException(422, detail=f"Member {member_id} lacks the required stage skill")
            if member_id in context["active_member_ids"]:
                raise HTTPException(422, detail=f"Member {member_id} is already active on this team")
            active_assignment = (db.query(TeamMember)
                .filter(TeamMember.member_id == member_id,
                        TeamMember.from_day <= context["order"].current_day + 1,
                        TeamMember.to_day >= context["order"].current_day + 1)
                .first())
            if active_assignment:
                raise HTTPException(409, detail=f"Member {member_id} is assigned to an active team")
    elif payload.helpers:
        raise HTTPException(422, detail="helpers may only be supplied for lend_helpers")

    current_hours = context["current_hours_per_member"]
    if payload.option == "add_hours" and current_hours is None:
        raise HTTPException(422, detail="No planned daily hours are configured for this stage")
    if payload.option == "add_hours" and (payload.extra_hours is None or payload.extra_hours <= 0):
        raise HTTPException(422, detail="add_hours requires positive extra_hours per member")
    if payload.option == "extend_deadline" and payload.extend_days is None:
        raise HTTPException(422, detail="extend_deadline requires positive extend_days")
    result = calculate_option(
        option=payload.option,
        stage_qty=context["stage"].qty,
        done=risk["done"],
        recent_rate=risk["recent_daily_rate"],
        days_left=risk["days_left"],
        recent_reject_rate=risk["recent_reject_rate"],
        team_size=context["team_size"],
        helpers=payload.helpers,
        helper_factor=context["helper_factor"],
        current_hours_per_member=current_hours or 0,
        extra_hours=payload.extra_hours or 0,
        daily_hours_cap=context["daily_hours_cap"],
        extend_days=payload.extend_days or 0,
    )
    return {"stub": False, "order_id": payload.order_id,
            "team_id": payload.team_id, **result}
