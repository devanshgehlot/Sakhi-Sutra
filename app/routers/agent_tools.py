from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.dependencies import require_api_key

router = APIRouter(prefix="/agent-tools", dependencies=[Depends(require_api_key)])

RiskBand = Literal["low", "medium", "high"]
RecoveryOption = Literal["lend_helpers", "add_hours", "extend_deadline"]


class ShortfallResponse(BaseModel):
    stub: bool
    order_id: str
    team_id: str
    stage: str
    current_day: int
    target: int
    actual: int
    projected_finish: int
    shortfall: int
    risk_band: RiskBand


class SimulateOptionRequest(BaseModel):
    """Inputs for a read-only recovery simulation; this tool never applies changes."""

    order_id: str = "order-school-shirts"
    team_id: str
    option: RecoveryOption
    helpers: list[str] = Field(default_factory=list)
    extra_hours: int = Field(default=0, ge=0)
    extend_days: int = Field(default=0, ge=0)


class SimulateOptionResponse(BaseModel):
    stub: bool
    order_id: str
    team_id: str
    option: RecoveryOption
    who_is_affected: list[str]
    projected_finish: int
    shortfall: int
    risk_band: RiskBand


@router.get(
    "/shortfall",
    response_model=ShortfallResponse,
    summary="Get the current shortfall for a stage team",
    description=(
        "Read-only Recovery Agent tool. Returns the current scripted S1 demo "
        "shortfall. It does not change the order or team."
    ),
)
def get_shortfall(order_id: str = "order-school-shirts", team_id: str = "team-stitching"):
    return {
        "stub": True,
        "order_id": order_id,
        "team_id": team_id,
        "stage": "stitching",
        "current_day": 6,
        "target": 100,
        "actual": 84,
        "projected_finish": 162,
        "shortfall": 38,
        "risk_band": "high",
    }


@router.post(
    "/simulate-option",
    response_model=SimulateOptionResponse,
    summary="Simulate one recovery option",
    description=(
        "Read-only Recovery Agent tool. Returns code-provided consequences for "
        "one option. It never approves or executes the option."
    ),
)
def simulate_option(payload: SimulateOptionRequest):
    choices = {
        "lend_helpers": {"projected_finish": 194, "shortfall": 6, "risk_band": "low"},
        "add_hours": {"projected_finish": 189, "shortfall": 11, "risk_band": "medium"},
        "extend_deadline": {"projected_finish": 200, "shortfall": 0, "risk_band": "low"},
    }
    result = choices[payload.option]
    return {
        "stub": True,
        "order_id": payload.order_id,
        "team_id": payload.team_id,
        "option": payload.option,
        "who_is_affected": payload.helpers if payload.option == "lend_helpers" else [],
        **result,
    }
