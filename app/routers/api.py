from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_api_key
from app.engines.costing import compute_costing, evaluate_offer, recompute_material_cost
from app.engines.cashflow import plan_cashflow
from app.models import Order
from app.seed import reset_seed

router = APIRouter(prefix="/api", dependencies=[Depends(require_api_key)])


class OrderCreate(BaseModel):
    buyer: str
    item: str
    qty: int = Field(gt=0)
    deadline_day: int = Field(gt=0)
    materials_unit: int = Field(default=145, ge=0)


class GenericPayload(BaseModel):
    data: dict[str, Any] = Field(default_factory=dict)


class OfferPayload(BaseModel):
    data: dict[str, Any] = Field(default_factory=dict)


class CashflowPayload(BaseModel):
    terms: str = "custom"
    custom_payments: list[dict[str, Any]] = Field(default_factory=list)
    material_purchases: list[dict[str, Any]] = Field(default_factory=list)
    wage_runs: list[dict[str, Any]] = Field(default_factory=list)


def stub(operation: str, **values):
    return {"stub": True, "operation": operation, **values}


@router.post("/orders")
def create_order(payload: OrderCreate, db: Session = Depends(get_db)):
    order_id = "order-new-001"
    order = Order(id=order_id, buyer=payload.buyer, item=payload.item, qty=payload.qty,
                  deadline_day=payload.deadline_day, materials_unit=payload.materials_unit)
    db.add(order)
    db.commit()
    costing = compute_costing(qty=payload.qty, materials_unit=payload.materials_unit)
    return {"id": order_id, "buyer": payload.buyer, "item": payload.item, "qty": payload.qty,
            "deadline_day": payload.deadline_day, "materials_unit": payload.materials_unit,
            "costing": costing, "stub": False}


@router.get("/orders/{order_id}")
def get_order(order_id: str, db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    costing = compute_costing(qty=order.qty, materials_unit=order.materials_unit)
    offer_evaluation = evaluate_offer(offer=order.offer, qty=order.qty,
                                      floor_price=costing["floor_price"]) if order.offer is not None else None
    return {"id": order.id, "buyer": order.buyer, "item": order.item, "qty": order.qty,
            "deadline_day": order.deadline_day, "current_day": order.current_day,
            "status": order.status, "materials_unit": order.materials_unit, "offer": order.offer,
            "quote": order.quote, "payment_terms": order.payment_terms, "checklist": order.checklist,
            "costing": costing, "offer_evaluation": offer_evaluation, "stub": False}


@router.post("/orders/{order_id}/offer")
def offer(order_id: str, payload: OfferPayload, db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    offer_rupees = payload.data.get("offer", order.offer)
    if isinstance(offer_rupees, bool) or not isinstance(offer_rupees, int) or offer_rupees < 0:
        raise HTTPException(422, detail="data.offer must be a non-negative whole-rupee integer")
    materials_unit = payload.data.get("materials_unit", order.materials_unit)
    if isinstance(materials_unit, bool) or not isinstance(materials_unit, int) or materials_unit < 0:
        raise HTTPException(422, detail="data.materials_unit must be a non-negative whole-rupee integer")
    costing = compute_costing(qty=order.qty, materials_unit=materials_unit)
    result = evaluate_offer(offer=offer_rupees, qty=order.qty, floor_price=costing["floor_price"])
    result["order_id"] = order_id
    result["costing"] = costing
    if materials_unit != order.materials_unit:
        result["cost_change"] = recompute_material_cost(
            qty=order.qty, old_materials_unit=order.materials_unit,
            new_materials_unit=materials_unit, quote=order.quote or 280,
        )
    return result


@router.get("/orders/{order_id}/cashflow")
def cashflow(order_id: str, terms: str = "A", db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    costing = compute_costing(qty=order.qty, materials_unit=order.materials_unit)
    try:
        return plan_cashflow(qty=order.qty, materials_unit=order.materials_unit,
                             quote=order.quote or costing["floor_price"], terms=terms)
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc


@router.post("/orders/{order_id}/cashflow")
def custom_cashflow(order_id: str, payload: CashflowPayload, db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    costing = compute_costing(qty=order.qty, materials_unit=order.materials_unit)
    try:
        return plan_cashflow(
            qty=order.qty,
            materials_unit=order.materials_unit,
            quote=order.quote or costing["floor_price"],
            terms=payload.terms,
            custom_payments=payload.custom_payments,
            material_purchases=payload.material_purchases or None,
            wage_runs=payload.wage_runs or None,
        )
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc


@router.put("/orders/{order_id}/rules")
def set_rules(order_id: str, payload: GenericPayload, db: Session = Depends(get_db)):
    if not db.get(Order, order_id): raise HTTPException(404, detail="Order not found")
    return stub("set_rules", order_id=order_id, rules=payload.data, locked=False)


@router.post("/orders/{order_id}/rules/lock")
def lock_rules(order_id: str, db: Session = Depends(get_db)):
    if not db.get(Order, order_id): raise HTTPException(404, detail="Order not found")
    return stub("lock_rules", order_id=order_id, locked=True, locked_at="2026-01-01T00:00:00Z")


@router.post("/votes")
def create_vote(payload: GenericPayload): return stub("create_vote", id="vote-001", **payload.data)


@router.get("/votes/{vote_id}")
def get_vote(vote_id: str): return stub("get_vote", id=vote_id, type="price_override", quorum_met=False, passed=False, reason=None)


@router.post("/orders/{order_id}/teams/form")
def form_teams(order_id: str, db: Session = Depends(get_db)):
    if not db.get(Order, order_id): raise HTTPException(404, detail="Order not found")
    return stub("form_teams", order_id=order_id, teams=[{"stage":"cutting","team_id":"team-cutting","members":["7","8"]},{"stage":"stitching","team_id":"team-stitching","members":["1","2","3","4"],"bench":["5","6"]},{"stage":"finishing","team_id":"team-finishing","members":["9","10"]}], requires_approval=True)


@router.post("/orders/{order_id}/teams/approve")
def approve_teams(order_id: str, payload: GenericPayload): return stub("approve_teams", order_id=order_id, approved=True, reason=payload.data.get("reason"))


@router.get("/orders/{order_id}/targets")
def targets(order_id: str): return stub("targets", order_id=order_id, targets=[{"team_id":"team-cutting","stage":"cutting","day":1,"base_target":50,"carry_over":0,"total_target":50,"actual_approved":0}])


@router.post("/attendance")
def attendance(payload: GenericPayload): return stub("attendance", id="attendance-001", status="provisional", source=payload.data.get("source", "leader"), flags=[])


@router.post("/team-entries")
def team_entry(payload: GenericPayload): return stub("team_entry", id="entry-001", status="provisional", source=payload.data.get("source", "leader"), flags=[])


@router.patch("/attendance/{entry_id}")
def attendance_decision(entry_id: str, payload: GenericPayload): return stub("attendance_decision", id=entry_id, status=payload.data.get("status", "approved"))


@router.patch("/team-entries/{entry_id}")
def team_entry_decision(entry_id: str, payload: GenericPayload): return stub("team_entry_decision", id=entry_id, status=payload.data.get("status", "approved"))


@router.post("/quality-checks")
def quality_check(payload: GenericPayload): return stub("quality_check", id="quality-001", **payload.data)


@router.post("/orders/{order_id}/simulate-day")
def simulate_day(order_id: str): return stub("simulate_day", order_id=order_id, current_day=6, events=[{"type":"shortfall_detected","team_id":"team-stitching"}])


@router.get("/orders/{order_id}/risk")
def risk(order_id: str): return stub("risk", order_id=order_id, teams=[{"team_id":"team-stitching","shortfall":38,"risk_band":"high"}])


@router.post("/proposals/{proposal_id}/approve")
def approve_proposal(proposal_id: str, payload: GenericPayload): return stub("approve_proposal", id=proposal_id, status="approved", chosen=payload.data.get("chosen"), approval_id="approval-001")


@router.get("/members/{member_id}/statement")
def statement(member_id: str): return stub("statement", member_id=member_id, hours=40, gross=4000, retention=200, liability=0, net=3800, status="draft")


@router.post("/members/{member_id}/statement/ack")
def statement_ack(member_id: str, payload: GenericPayload): return stub("statement_ack", member_id=member_id, acknowledgement=payload.data.get("acknowledgement", "correct"), status="acknowledged")


@router.post("/disputes")
def dispute(payload: GenericPayload): return stub("dispute", id="dispute-001", status="open", payout_line_id=payload.data.get("payout_line_id"))


@router.post("/orders/{order_id}/settlement/draft")
def settlement_draft(order_id: str): return stub("settlement_draft", order_id=order_id, wage_run="week-1", stage_pools={"cutting":2400,"stitching":14000,"finishing":2600}, status="draft")


@router.post("/orders/{order_id}/settlement/approve")
def settlement_approve(order_id: str, payload: GenericPayload): return stub("settlement_approve", order_id=order_id, status="approved", approval_id="approval-settlement-001")


@router.post("/payouts/{payout_id}/receipt")
def payout_receipt(payout_id: str): return stub("payout_receipt", payout_id=payout_id, status="paid_confirmed")


@router.get("/calls")
def calls(): return stub("calls", calls=[])


@router.get("/orders/{order_id}/report")
def report(order_id: str, format: str = "xlsx"):
    if format not in {"xlsx", "pdf"}: raise HTTPException(422, detail="format must be xlsx or pdf")
    return stub("report", order_id=order_id, format=format, download_url=None, ledger_verify_url="/api/ledger/verify")


@router.get("/ledger/verify")
def verify_ledger(): return stub("ledger_verify", ok=True, first_broken_seq=None, entries_checked=0)


@router.post("/admin/tamper")
def tamper(payload: GenericPayload): return stub("tamper", changed_seq=payload.data.get("seq", 1), demo_only=True)


@router.post("/admin/reset")
def reset(db: Session = Depends(get_db)):
    return reset_seed(db)
