from fastapi import APIRouter
from pydantic import BaseModel

from app.dependencies import require_api_key
from fastapi import Depends

router = APIRouter(prefix="/agent-tools", dependencies=[Depends(require_api_key)])


class SimulateOptionRequest(BaseModel):
    team_id: str
    option: str
    helpers: list[str] = []
    extra_hours: int = 0
    extend_days: int = 0


@router.get("/shortfall")
def get_shortfall(order_id: str = "order-school-shirts", team_id: str = "team-stitching"):
    return {"stub": True, "order_id": order_id, "team_id": team_id, "stage": "stitching",
            "current_day": 6, "target": 100, "actual": 84, "projected_finish": 162,
            "shortfall": 38, "risk_band": "high"}


@router.post("/simulate-option")
def simulate_option(payload: SimulateOptionRequest):
    choices = {
        "lend_helpers": {"projected_finish": 194, "shortfall": 6, "risk_band": "low"},
        "add_hours": {"projected_finish": 189, "shortfall": 11, "risk_band": "medium"},
        "extend_deadline": {"projected_finish": 200, "shortfall": 0, "risk_band": "low"},
    }
    result = choices.get(payload.option, {"projected_finish": 162, "shortfall": 38, "risk_band": "high"})
    return {"stub": True, "team_id": payload.team_id, "option": payload.option,
            "who_is_affected": payload.helpers, **result}
