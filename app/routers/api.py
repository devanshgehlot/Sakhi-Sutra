from datetime import datetime
from hashlib import sha256
import json
import os
import secrets
import tempfile
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from app.database import get_db
from app.config import settings
from app.dependencies import require_api_key, require_identity, require_roles, require_vote_identity
from app.agent_traces import run_and_trace_recovery_agent
from app.engines.costing import compute_costing, evaluate_offer, recompute_material_cost
from app.engines.cashflow import plan_cashflow
from app.models import (AccessLog, Attendance, Availability, BuyerOrderRequest, BuyerOrderState, CallLog, DailyTarget, Dispute, Event, FairnessHistory, LedgerEntry,
                        Member, MemberPrivacyState, MemberSkill, Order, Payout, PrivacyRequest, Proposal, Rule, Stage, Team, TeamEntry,
                        TeamMember, Vote, VoiceMessage, QualityCheck, ReliabilityRecord, AgentTrace)
from app.engines.rules import PRESETS, resolve_rules, tally_vote
from app.engines.teams import make_daily_targets, score_candidate
from app.engines.settlement import apportion, split_stage_pool
from app.engines.risk import simulate_option as calculate_recovery_option
from app.risk_context import load_team_risk_context
from app.seed import reset_seed
from app.routers.voice_security import hash_pin, issue_session, verify_pin
from app.routers.voice_security import read_session_claims
from app.routers.agent_tools import SimulateOptionRequest, get_shortfall, simulate_option
from app.lyzr_client import call_recovery_agent, recovery_agent_ready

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


class DashboardLogin(BaseModel):
    username: str
    password: str


class MemberPrivacyVerify(BaseModel):
    member_id: str = Field(min_length=1, max_length=120)
    pin: str = Field(min_length=4, max_length=8, pattern=r"^\d+$")


class MemberPrivacyRequestPayload(BaseModel):
    request_type: str = Field(pattern=r"^(access|correction|withdrawal|erasure|grievance)$")
    details: str | None = Field(default=None, max_length=500)


class BuyerOrderIntakePayload(BaseModel):
    item: str = Field(min_length=2, max_length=160)
    qty: int = Field(gt=0, le=100000)
    deadline_day: int = Field(gt=0, le=365)
    offer: int | None = Field(default=None, ge=0, le=10000000)
    note: str | None = Field(default=None, max_length=1000)


def _privacy_member(identity: dict, db: Session) -> Member:
    member_id = identity.get("sub")
    if identity.get("role") != "member_privacy" or not member_id:
        raise HTTPException(403, detail="A verified member privacy session is required")
    member = db.get(Member, member_id)
    if not member or member.role == "inactive":
        raise HTTPException(403, detail="This member account is inactive")
    return member


@router.post("/member/privacy/verify")
def verify_member_for_privacy(payload: MemberPrivacyVerify, db: Session = Depends(get_db)):
    """Authenticate a member to exercise privacy rights, independently of voice consent."""
    member = db.get(Member, payload.member_id)
    if not member or member.role == "inactive":
        raise HTTPException(401, detail="We could not verify those details. Please ask your leader for help.")
    if member.pin_locked:
        raise HTTPException(423, detail="This PIN is locked. Ask your leader to unlock the account.")
    if not verify_pin(payload.pin, member.pin_hash):
        member.pin_failures = (member.pin_failures or 0) + 1
        if member.pin_failures >= 3:
            member.pin_locked = True
        db.commit()
        if member.pin_locked:
            raise HTTPException(423, detail="This PIN is locked after three failed attempts. Ask your leader to unlock it.")
        raise HTTPException(401, detail=f"We could not verify those details. Attempts remaining: {3 - member.pin_failures}.")
    member.pin_failures = 0
    privacy = db.get(MemberPrivacyState, member.id)
    if privacy is None:
        privacy = MemberPrivacyState(member_id=member.id, status="active")
        db.add(privacy)
    db.add(AccessLog(who=member.id, what="privacy_rights_session_verified", when=datetime.utcnow()))
    db.commit()
    return {"verified": True, "member_id": member.id,
            "privacy_status": privacy.status,
            "session_token": issue_session(member.id, "member_privacy"),
            "expires_in_minutes": settings.voice_session_minutes, "stub": False}


@router.get("/member/privacy/data")
def get_member_privacy_data(db: Session = Depends(get_db),
                            identity: dict = Depends(require_roles("member_privacy"))):
    """Return an authenticated member a scoped copy of their own prototype records."""
    member = _privacy_member(identity, db)
    teams = []
    for assignment in db.query(TeamMember).filter_by(member_id=member.id).all():
        team = db.get(Team, assignment.team_id)
        order = db.get(Order, team.order_id) if team else None
        teams.append({"team_id": assignment.team_id, "stage": team.stage if team else None,
                      "order_id": team.order_id if team else None,
                      "from_day": assignment.from_day, "to_day": assignment.to_day,
                      "role": assignment.role, "is_helper": assignment.is_helper})
    attendance = db.query(Attendance).filter_by(member_id=member.id).order_by(Attendance.day).all()
    team_entries = db.query(TeamEntry).filter_by(reported_by=member.id).order_by(TeamEntry.day).all()
    payouts = db.query(Payout).filter_by(member_id=member.id).order_by(Payout.wage_run).all()
    disputes = db.query(Dispute).filter_by(member_id=member.id).order_by(Dispute.id).all()
    calls = db.query(CallLog).filter_by(member_id=member.id).order_by(CallLog.ts.desc()).limit(100).all()
    access_history = (db.query(AccessLog).filter_by(who=member.id)
                      .order_by(AccessLog.when.desc()).limit(100).all())
    requests = db.query(PrivacyRequest).filter_by(member_id=member.id).order_by(PrivacyRequest.created_at.desc()).all()
    privacy = db.get(MemberPrivacyState, member.id)
    result = {
        "member": {"id": member.id, "name": member.name, "language": member.language,
                   "phone_number": member.phone_number, "role": member.role,
                   "voice_consent_active": bool(member.consent_voice)},
        "privacy_status": privacy.status if privacy else "active",
        "team_assignments": teams,
        "attendance": [{"team_id": row.team_id, "day": row.day,
                        "hours": f"{row.hours // 100}.{row.hours % 100:02d}",
                        "status": row.status} for row in attendance],
        "team_counts_reported": [{"team_id": row.team_id, "day": row.day,
                                  "qty": row.qty, "status": row.status,
                                  "source": row.source} for row in team_entries],
        "payouts": [{"wage_run": row.wage_run, "gross": row.gross, "retention": row.retention,
                     "liability": row.liability, "net": row.net, "surplus_share": row.surplus_share,
                     "status": row.status} for row in payouts],
        "disputes": [{"id": row.id, "order_id": row.order_id, "status": row.status,
                      "concern": row.voice_note} for row in disputes],
        "voice_activity": [{"date": row.ts.isoformat(), "events": row.steps_taken,
                             "outcome": row.outcome} for row in calls],
        "access_history": [{"date": row.when.isoformat(), "activity": row.what}
                           for row in access_history],
        "privacy_requests": [{"id": row.id, "type": row.request_type, "status": row.status,
                              "created_at": row.created_at.isoformat(),
                              "details": row.details,
                              "resolution": row.resolution} for row in requests],
        "excluded_security_data": ["PIN and PIN hash", "API keys", "session and consent tokens"],
        "stub": False,
    }
    # Record that the authenticated member accessed their own data copy.
    db.add(AccessLog(who=member.id, what="member_privacy_data_copy_accessed", when=datetime.utcnow()))
    db.commit()
    return result


@router.post("/member/privacy/requests")
def create_member_privacy_request(payload: MemberPrivacyRequestPayload, db: Session = Depends(get_db),
                                  identity: dict = Depends(require_roles("member_privacy"))):
    member = _privacy_member(identity, db)
    details = (payload.details or "").strip() or None
    existing = (db.query(PrivacyRequest)
                .filter_by(member_id=member.id, request_type=payload.request_type, status="open")
                .order_by(PrivacyRequest.created_at.desc()).first())
    if existing:
        privacy = db.get(MemberPrivacyState, member.id)
        return {"id": existing.id, "request_type": existing.request_type, "status": existing.status,
                "privacy_status": privacy.status if privacy else "active",
                "message": "An open request of this type is already recorded for leader review.",
                "stub": False}
    privacy = db.get(MemberPrivacyState, member.id)
    if privacy is None:
        privacy = MemberPrivacyState(member_id=member.id, status="active")
        db.add(privacy)
    if payload.request_type in {"withdrawal", "erasure"}:
        # Stop future voice access immediately; a leader still reviews the linked-data action.
        member.consent_voice = False
        privacy.status = "withdrawal_pending" if payload.request_type == "withdrawal" else "erasure_pending"
    row = PrivacyRequest(id=str(uuid4()), member_id=member.id, request_type=payload.request_type,
                         status="open", details=details, created_at=datetime.utcnow())
    db.add(row)
    db.add(AccessLog(who=member.id, what=f"privacy_request:{payload.request_type}", when=datetime.utcnow()))
    db.commit()
    return {"id": row.id, "request_type": row.request_type, "status": row.status,
            "privacy_status": privacy.status,
            "message": "Your request is recorded for leader review. An erasure request may result in partial redaction of profile and mutable activity data; linked work, financial, dispute, audit, backup, and provider-held records are not automatically erased by this prototype.",
            "stub": False}


class TeamEntryPayload(BaseModel):
    data: dict[str, Any]


class SimulatePayload(BaseModel):
    data: dict[str, Any] = Field(default_factory=dict)


class TodayAction(BaseModel):
    id: str
    label: str
    method: str
    path: str
    body: dict[str, Any] | None = None


class TodayQueueItem(BaseModel):
    id: str
    kind: str
    priority: str
    title: str
    summary: str
    order_id: str
    team_id: str | None = None
    stage: str | None = None
    status: str
    source: str
    day: int | None = None
    evidence: dict[str, Any]
    actions: list[TodayAction]


class TodayQueueResponse(BaseModel):
    order_id: str
    current_day: int
    items: list[TodayQueueItem]
    total_count: int
    has_more: bool
    stub: bool


@router.post("/auth/leader")
def leader_session():
    return {"session_token": issue_session("leader", "leader"), "role": "leader",
            "expires_in_minutes": 30}


@router.post("/auth/dashboard-leader")
def dashboard_leader_session(payload: DashboardLogin):
    if not settings.leader_username or not settings.leader_password:
        raise HTTPException(503, detail="Leader dashboard credentials are not configured on this service")
    if not (secrets.compare_digest(payload.username, settings.leader_username)
            and secrets.compare_digest(payload.password, settings.leader_password)):
        raise HTTPException(401, detail="Incorrect leader username or password")
    return {"session_token": issue_session("leader", "leader"), "role": "leader",
            "expires_in_minutes": settings.voice_session_minutes}


@router.post("/auth/buyer")
def buyer_session(order_id: str):
    return {"session_token": issue_session("buyer", "buyer", order_id),
            "role": "buyer", "order_id": order_id, "expires_in_minutes": 30}


def _buyer_intake_identity(token: str | None) -> str:
    buyer = settings.buyer_order_intake_buyers.get(token or "")
    if not buyer:
        raise HTTPException(401, detail="This buyer order link is invalid or has expired")
    return buyer


def _buyer_intake_token_hash(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


@router.post("/buyer/order-requests")
def submit_buyer_order_request(payload: BuyerOrderIntakePayload,
        buyer_token: str | None = Header(default=None, alias="X-Buyer-Intake-Token"),
        db: Session = Depends(get_db)):
    """Accept a capability-authenticated buyer's proposed order for leader review."""
    buyer = _buyer_intake_identity(buyer_token)
    row = BuyerOrderRequest(id=str(uuid4()), buyer=buyer, item=payload.item.strip(),
        qty=payload.qty, deadline_day=payload.deadline_day, offer=payload.offer,
        note=(payload.note or "").strip() or None, status="pending",
        intake_token_hash=_buyer_intake_token_hash(buyer_token or ""))
    db.add(row)
    append_ledger(db, "buyer_order_request_submitted", {"request_id": row.id,
        "buyer": buyer, "qty": row.qty, "deadline_day": row.deadline_day})
    db.commit()
    return {"id": row.id, "buyer": row.buyer, "item": row.item, "qty": row.qty,
        "deadline_day": row.deadline_day, "offer": row.offer, "status": row.status,
        "created_at": row.created_at.isoformat() + "Z", "stub": False}


@router.get("/buyer/order-request-status/{request_id}")
def get_buyer_order_request(request_id: str,
        buyer_token: str | None = Header(default=None, alias="X-Buyer-Intake-Token"),
        db: Session = Depends(get_db)):
    buyer = _buyer_intake_identity(buyer_token)
    row = db.get(BuyerOrderRequest, request_id)
    if not row or row.intake_token_hash is None or not secrets.compare_digest(
            row.intake_token_hash, _buyer_intake_token_hash(buyer_token or "")):
        raise HTTPException(404, detail="Order request not found")
    return {"id": row.id, "buyer": row.buyer, "item": row.item, "qty": row.qty,
        "deadline_day": row.deadline_day, "offer": row.offer, "status": row.status,
        "leader_message": row.leader_message, "counter_offer": row.counter_offer,
        "buyer_message": row.buyer_message, "buyer_counter_offer": row.buyer_counter_offer,
        "order_id": row.order_id, "created_at": row.created_at.isoformat() + "Z",
        "stub": False}


@router.get("/buyer/order-requests")
def list_buyer_order_requests(status: str = "pending", db: Session = Depends(get_db),
        identity: dict = Depends(require_roles("leader"))):
    if status not in {"pending", "all"}:
        raise HTTPException(422, detail="status must be pending or all")
    query = db.query(BuyerOrderRequest)
    if status == "pending":
        query = query.filter_by(status="pending")
    rows = query.order_by(BuyerOrderRequest.created_at.desc()).limit(200).all()
    return {"requests": [{"id": row.id, "buyer": row.buyer, "item": row.item,
        "qty": row.qty, "deadline_day": row.deadline_day, "offer": row.offer,
        "note": row.note, "status": row.status, "leader_message": row.leader_message,
        "counter_offer": row.counter_offer, "buyer_message": row.buyer_message,
        "buyer_counter_offer": row.buyer_counter_offer, "order_id": row.order_id,
        "created_at": row.created_at.isoformat() + "Z"} for row in rows], "stub": False}


def _create_order_from_buyer_request(db: Session, request: BuyerOrderRequest,
                                     agreed_offer: int | None = None) -> Order:
    slug = uuid4().hex[:10]
    order_id = f"order-{slug}"
    order = Order(id=order_id, buyer=request.buyer, item=request.item, qty=request.qty,
        deadline_day=request.deadline_day, current_day=0, status="draft",
        offer=request.offer if agreed_offer is None else agreed_offer,
        payment_terms="A", checklist=[])
    db.add(order)
    db.flush()
    deadline = request.deadline_day
    cutting_end = max(1, deadline // 3)
    stitching_end = max(cutting_end + 1, (2 * deadline) // 3)
    stitching_end = min(stitching_end, deadline)
    windows = [
        ("cutting", 12, 1, cutting_end),
        ("stitching", 70, min(deadline, cutting_end + 1), stitching_end),
        ("finishing", 13, min(deadline, stitching_end + 1), deadline),
    ]
    target_windows = []
    for stage_name, rate, start_day, end_day in windows:
        start_day = min(start_day, deadline)
        end_day = max(start_day, min(end_day, deadline))
        team_id = f"team-{slug}-{stage_name}"
        active_days = end_day - start_day + 1
        daily_target = (request.qty + active_days - 1) // active_days
        db.add(Stage(id=f"stage-{slug}-{stage_name}", order_id=order_id,
            stage=stage_name, qty=request.qty, piece_rate=rate,
            start_day=start_day, end_day=end_day, base_daily_target=daily_target))
        db.add(Team(id=team_id, order_id=order_id, stage=stage_name))
        target_windows.append((team_id, start_day, end_day, daily_target))

    # Flush all parent teams before their daily targets. The ORM session has
    # autoflush disabled, and these rows are linked by scalar foreign-key IDs
    # rather than relationships, so relying on a later mixed flush can let the
    # database receive daily_targets before the corresponding teams.
    db.flush()
    for team_id, start_day, end_day, daily_target in target_windows:
        for day in range(start_day, end_day + 1):
            db.add(DailyTarget(team_id=team_id, day=day, base_target=daily_target,
                carry_over=0, total_target=daily_target, actual_approved=0))
    db.add(BuyerOrderState(order_id=order_id))
    request.order_id = order_id
    request.status = "accepted"
    request.leader_message = "Your request is accepted into the leader workspace as a draft. The group will review costs and terms before confirming the order."
    return order


@router.post("/buyer/order-requests/{request_id}/decision")
def decide_buyer_order_request(request_id: str, payload: GenericPayload,
        db: Session = Depends(get_db), identity: dict = Depends(require_roles("leader"))):
    row = db.get(BuyerOrderRequest, request_id)
    if not row:
        raise HTTPException(404, detail="Buyer order request not found")
    if row.status not in {"pending", "buyer_countered"}:
        raise HTTPException(409, detail="This buyer request is not awaiting a leader decision")
    decision = payload.data.get("decision")
    if decision == "accept":
        agreed_offer = row.buyer_counter_offer if row.status == "buyer_countered" else row.offer
        order = _create_order_from_buyer_request(db, row, agreed_offer=agreed_offer)
        append_ledger(db, "buyer_order_request_accepted_as_draft", {
            "request_id": row.id, "order_id": order.id, "buyer": row.buyer,
            "agreed_offer": agreed_offer})
        db.add(Event(type="buyer_order_request_accepted", order_id=order.id,
            payload={"request_id": row.id, "buyer": row.buyer}))
        db.commit()
        return {"id": row.id, "status": row.status, "order_id": order.id,
            "message": row.leader_message, "stub": False}
    if decision == "negotiate":
        message = str(payload.data.get("leader_message") or "").strip()
        if not message or len(message) > 1000:
            raise HTTPException(422, detail="Add a negotiation message of up to 1000 characters")
        counter_offer = payload.data.get("counter_offer")
        if counter_offer is not None and (isinstance(counter_offer, bool)
                or not isinstance(counter_offer, int) or counter_offer < 0):
            raise HTTPException(422, detail="counter_offer must be a non-negative whole-rupee amount")
        row.status = "negotiation_sent"
        row.leader_message = message
        row.counter_offer = counter_offer
        append_ledger(db, "buyer_order_request_negotiated", {"request_id": row.id,
            "counter_offer": counter_offer})
        db.commit()
        return {"id": row.id, "status": row.status, "leader_message": row.leader_message,
            "counter_offer": row.counter_offer, "stub": False}
    raise HTTPException(422, detail="decision must be accept or negotiate")


@router.post("/buyer/order-request-status/{request_id}/decision")
def buyer_respond_to_order_request(request_id: str, payload: GenericPayload,
        buyer_token: str | None = Header(default=None, alias="X-Buyer-Intake-Token"),
        db: Session = Depends(get_db)):
    """Let the capability-link holder accept a leader counter or return a counter-offer."""
    _buyer_intake_identity(buyer_token)
    row = db.get(BuyerOrderRequest, request_id)
    if not row or row.intake_token_hash is None or not secrets.compare_digest(
            row.intake_token_hash, _buyer_intake_token_hash(buyer_token or "")):
        raise HTTPException(404, detail="Order request not found")
    if row.status != "negotiation_sent":
        raise HTTPException(409, detail="There is no new leader negotiation to answer")

    decision = payload.data.get("decision")
    if decision == "accept_counter":
        if row.counter_offer is None:
            raise HTTPException(409, detail="The leader did not include a counter-offer to accept")
        agreed_offer = row.counter_offer
        order = _create_order_from_buyer_request(db, row, agreed_offer=agreed_offer)
        row.buyer_message = "The buyer accepted the leader's counter-offer. A draft order is ready for group review."
        append_ledger(db, "buyer_accepted_leader_counter_as_draft", {
            "request_id": row.id, "order_id": order.id, "agreed_offer": agreed_offer})
        db.add(Event(type="buyer_accepted_counter_offer", order_id=order.id,
            payload={"request_id": row.id, "buyer": row.buyer}))
        db.commit()
        return {"id": row.id, "status": row.status, "order_id": order.id,
            "offer": agreed_offer, "message": row.leader_message, "stub": False}

    if decision == "counter":
        counter_offer = payload.data.get("counter_offer")
        if isinstance(counter_offer, bool) or not isinstance(counter_offer, int) or not 0 <= counter_offer <= 10_000_000:
            raise HTTPException(422, detail="counter_offer must be a whole-rupee amount from 0 to 10,000,000")
        message = str(payload.data.get("buyer_message") or "").strip()
        if len(message) > 1000:
            raise HTTPException(422, detail="buyer_message must be at most 1000 characters")
        row.buyer_counter_offer = counter_offer
        row.buyer_message = message or None
        row.status = "buyer_countered"
        append_ledger(db, "buyer_counter_offer_submitted", {"request_id": row.id,
            "buyer_counter_offer": counter_offer})
        db.commit()
        return {"id": row.id, "status": row.status,
            "buyer_counter_offer": row.buyer_counter_offer,
            "buyer_message": row.buyer_message, "stub": False}

    raise HTTPException(422, detail="decision must be accept_counter or counter")


def _buyer_order_state(db: Session, order_id: str) -> BuyerOrderState:
    state = db.get(BuyerOrderState, order_id)
    if state is None:
        state = BuyerOrderState(order_id=order_id)
        db.add(state)
        db.flush()
    return state


def _require_buyer_order(identity: dict, order_id: str):
    if identity.get("role") != "buyer" or identity.get("order_id") != order_id:
        raise HTTPException(403, detail="Buyer link is limited to its order")


@router.post("/orders/{order_id}/buyer/sample/submit")
def submit_buyer_sample(order_id: str, db: Session = Depends(get_db),
                        identity: dict = Depends(require_roles("leader"))):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    state = _buyer_order_state(db, order_id)
    if state.sample_status == "approved":
        raise HTTPException(409, detail="The buyer has already approved this sample")
    if state.sample_status == "submitted":
        return {"order_id": order_id, "sample_status": state.sample_status, "stub": False}
    state.sample_status = "submitted"
    append_ledger(db, "buyer_sample_submitted", {"order_id": order_id})
    db.commit()
    return {"order_id": order_id, "sample_status": state.sample_status, "stub": False}


@router.post("/orders/{order_id}/buyer/delivery/request-confirmation")
def request_buyer_delivery_confirmation(order_id: str, db: Session = Depends(get_db),
                                        identity: dict = Depends(require_roles("leader"))):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    state = _buyer_order_state(db, order_id)
    if state.delivery_status == "confirmed":
        raise HTTPException(409, detail="The buyer has already confirmed delivery")
    if state.delivery_status == "pending":
        return {"order_id": order_id, "delivery_status": state.delivery_status, "stub": False}
    state.delivery_status = "pending"
    append_ledger(db, "buyer_delivery_confirmation_requested", {"order_id": order_id})
    db.commit()
    return {"order_id": order_id, "delivery_status": state.delivery_status, "stub": False}


@router.post("/orders/{order_id}/buyer/sample/approve")
def approve_buyer_sample(order_id: str, db: Session = Depends(get_db),
                         identity: dict = Depends(require_identity)):
    _require_buyer_order(identity, order_id)
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    state = db.get(BuyerOrderState, order_id)
    if not state or state.sample_status != "submitted":
        raise HTTPException(409, detail="There is no sample awaiting buyer approval")
    state.sample_status = "approved"
    append_ledger(db, "buyer_sample_approved", {"order_id": order_id})
    db.commit()
    return {"order_id": order_id, "sample_status": state.sample_status, "stub": False}


@router.post("/orders/{order_id}/buyer/delivery/confirm")
def confirm_buyer_delivery(order_id: str, db: Session = Depends(get_db),
                           identity: dict = Depends(require_identity)):
    _require_buyer_order(identity, order_id)
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    state = db.get(BuyerOrderState, order_id)
    if not state or state.delivery_status != "pending":
        raise HTTPException(409, detail="Delivery is not awaiting buyer confirmation")
    state.delivery_status = "confirmed"
    append_ledger(db, "buyer_delivery_confirmed", {"order_id": order_id})
    db.commit()
    return {"order_id": order_id, "delivery_status": state.delivery_status, "stub": False}


def append_ledger(db: Session, action: str, payload: dict):
    previous = db.query(LedgerEntry).order_by(LedgerEntry.seq.desc()).first()
    prev_hash = previous.hash if previous else ""
    timestamp = datetime.utcnow()
    entry = LedgerEntry(actor="api_key", action=action, payload=payload,
                        prev_hash=prev_hash, hash="", ts=timestamp)
    db.add(entry)
    db.flush()
    canonical_entry = {"seq": entry.seq, "ts": timestamp.isoformat() + "Z",
                       "actor": entry.actor, "action": entry.action, "payload": payload}
    canonical = json.dumps(canonical_entry, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    entry.hash = sha256((prev_hash + canonical).encode("utf-8")).hexdigest()


def ledger_hash(entry: LedgerEntry) -> str:
    canonical_entry = {"seq": entry.seq, "ts": entry.ts.isoformat() + "Z",
        "actor": entry.actor, "action": entry.action, "payload": entry.payload}
    canonical = json.dumps(canonical_entry, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256((entry.prev_hash + canonical).encode("utf-8")).hexdigest()


def legacy_ledger_hash(entry: LedgerEntry) -> str:
    canonical = json.dumps(entry.payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256((entry.prev_hash + canonical).encode("utf-8")).hexdigest()


def stub(operation: str, **values):
    return {"stub": True, "operation": operation, **values}


@router.post("/orders")
def create_order(payload: OrderCreate, db: Session = Depends(get_db),
                 identity: dict = Depends(require_roles("leader"))):
    order_id = "order-new-001"
    order = Order(id=order_id, buyer=payload.buyer, item=payload.item, qty=payload.qty,
                  deadline_day=payload.deadline_day, materials_unit=payload.materials_unit)
    db.add(order)
    append_ledger(db, "order_created", {"order_id": order_id, "buyer": payload.buyer,
        "item": payload.item, "qty": payload.qty, "deadline_day": payload.deadline_day})
    db.commit()
    costing = compute_costing(qty=payload.qty, materials_unit=payload.materials_unit)
    return {"id": order_id, "buyer": payload.buyer, "item": payload.item, "qty": payload.qty,
            "deadline_day": payload.deadline_day, "materials_unit": payload.materials_unit,
            "costing": costing, "stub": False}


@router.get("/orders")
def list_orders(db: Session = Depends(get_db), identity: dict = Depends(require_roles("leader"))):
    orders = db.query(Order).order_by(Order.id).all()
    return {"orders": [{"id": row.id, "buyer": row.buyer, "item": row.item,
        "qty": row.qty, "current_day": row.current_day, "deadline_day": row.deadline_day,
        "status": row.status} for row in orders], "count": len(orders), "stub": False}


@router.get("/orders/{order_id}/teams")
def list_order_teams(order_id: str, db: Session = Depends(get_db),
                     identity: dict = Depends(require_roles("leader"))):
    if not db.get(Order, order_id):
        raise HTTPException(404, detail="Order not found")
    teams = db.query(Team).filter_by(order_id=order_id).order_by(Team.stage).all()
    return {"teams": [{"id": team.id, "stage": team.stage} for team in teams], "stub": False}


def _new_member_pin() -> str:
    return f"{secrets.randbelow(900000) + 100000:06d}"


@router.get("/members")
def list_order_members(order_id: str, db: Session = Depends(get_db),
                       identity: dict = Depends(require_roles("leader"))):
    if not db.get(Order, order_id):
        raise HTTPException(404, detail="Order not found")
    rows = db.query(TeamMember, Team, Member).join(Team, TeamMember.team_id == Team.id) \
        .join(Member, TeamMember.member_id == Member.id).filter(Team.order_id == order_id) \
        .order_by(Member.name, Team.stage).all()
    members = {}
    for assignment, team, member in rows:
        privacy = db.get(MemberPrivacyState, member.id)
        item = members.setdefault(member.id, {"id": member.id, "name": member.name,
            "role": member.role, "pin_locked": member.pin_locked,
            "pin_failures": member.pin_failures,
            "privacy_status": privacy.status if privacy else "active", "teams": []})
        item["teams"].append({"team_id": team.id, "stage": team.stage,
            "role": assignment.role, "from_day": assignment.from_day,
            "to_day": assignment.to_day})
    return {"members": list(members.values()), "count": len(members), "stub": False}


@router.post("/members")
def create_order_member(payload: GenericPayload, db: Session = Depends(get_db),
                        identity: dict = Depends(require_roles("leader"))):
    data = payload.data
    order = db.get(Order, data.get("order_id"))
    if not order:
        raise HTTPException(404, detail="Order not found")
    name = str(data.get("name", "")).strip()
    team = db.get(Team, data.get("team_id"))
    role = str(data.get("role", "member")).strip().lower()
    if not name:
        raise HTTPException(422, detail="data.name is required")
    if not team or team.order_id != order.id:
        raise HTTPException(422, detail="data.team_id must be a team in the selected order")
    if role not in {"member", "team_lead"}:
        raise HTTPException(422, detail="data.role must be member or team_lead")
    member_id = str(data.get("member_id") or f"member-{uuid4().hex[:12]}").strip()
    if not member_id or db.get(Member, member_id):
        raise HTTPException(409, detail="That member ID already exists or is invalid")
    pin = _new_member_pin()
    member = Member(id=member_id, name=name, pin_hash=hash_pin(pin), language="en", role=role,
        consent_voice=False, pin_failures=0, pin_locked=False)
    db.add(member)
    # A member created during today's workday must get the selected team in
    # voice verification immediately. Day 0 starts on workday 1.
    start_day = max(1, order.current_day)
    db.add(TeamMember(member_id=member_id, team_id=team.id, role=role,
        from_day=start_day, to_day=order.deadline_day, is_helper=False))
    db.add(MemberSkill(member_id=member_id, stage=team.stage, skill_level=1, defect_rate=0))
    db.add(Event(type="member_created", order_id=order.id,
        payload={"member_id": member_id, "team_id": team.id, "actor": identity.get("sub")}))
    append_ledger(db, "member_created", {"member_id": member_id, "team_id": team.id,
        "order_id": order.id, "actor": identity.get("sub")})
    db.commit()
    return {"id": member_id, "name": name, "role": role, "team_id": team.id, "stage": team.stage,
        "from_day": start_day,
        "pin": pin, "pin_display_once": True, "stub": False}


@router.post("/members/{member_id}/pin/reset")
def reset_member_pin(member_id: str, db: Session = Depends(get_db),
                     identity: dict = Depends(require_roles("leader"))):
    member = db.get(Member, member_id)
    if not member:
        raise HTTPException(404, detail="Member not found")
    if member.role == "inactive":
        raise HTTPException(409, detail="This member account was redacted and cannot be reactivated by resetting a PIN")
    pin = _new_member_pin()
    member.pin_hash = hash_pin(pin)
    member.pin_failures = 0
    member.pin_locked = False
    append_ledger(db, "member_pin_reset", {"member_id": member_id, "actor": identity.get("sub")})
    db.commit()
    return {"member_id": member_id, "pin": pin, "pin_display_once": True,
        "pin_locked": False, "stub": False}


@router.post("/members/{member_id}/pin/unlock")
def unlock_member_pin(member_id: str, db: Session = Depends(get_db),
                      identity: dict = Depends(require_roles("leader"))):
    member = db.get(Member, member_id)
    if not member:
        raise HTTPException(404, detail="Member not found")
    if member.role == "inactive":
        raise HTTPException(409, detail="This member account is inactive")
    member.pin_failures = 0
    member.pin_locked = False
    append_ledger(db, "member_pin_unlocked", {"member_id": member_id, "actor": identity.get("sub")})
    db.commit()
    return {"member_id": member_id, "pin_locked": False, "pin_failures": 0, "stub": False}


@router.get("/privacy/requests")
def list_privacy_requests(status: str = "open", db: Session = Depends(get_db),
                          identity: dict = Depends(require_roles("leader"))):
    if status not in {"open", "all", "completed", "retained_partially"}:
        raise HTTPException(422, detail="status must be open, all, completed, or retained_partially")
    query = db.query(PrivacyRequest)
    if status != "all":
        query = query.filter_by(status=status)
    rows = query.order_by(PrivacyRequest.created_at.desc()).limit(200).all()
    requests = []
    for row in rows:
        member = db.get(Member, row.member_id)
        privacy = db.get(MemberPrivacyState, row.member_id)
        is_redacted = privacy is not None and privacy.status == "redacted"
        requests.append({"id": row.id, "member_id": None if is_redacted else row.member_id,
            "member_name": member.name if member else "Former member",
            "request_type": row.request_type, "status": row.status,
            "details": row.details, "resolution": row.resolution,
            "privacy_status": privacy.status if privacy else "active",
            "created_at": row.created_at.isoformat(),
            "resolved_at": row.resolved_at.isoformat() if row.resolved_at else None})
    return {"requests": requests, "count": len(requests), "stub": False}


@router.post("/privacy/requests/{request_id}/resolve")
def resolve_privacy_request(request_id: str, payload: GenericPayload,
                            db: Session = Depends(get_db),
                            identity: dict = Depends(require_roles("leader"))):
    row = db.get(PrivacyRequest, request_id)
    if not row:
        raise HTTPException(404, detail="Privacy request not found")
    if row.status != "open":
        raise HTTPException(409, detail="This privacy request is already closed")
    resolution = str(payload.data.get("resolution", "")).strip()
    if not resolution or len(resolution) > 500:
        raise HTTPException(422, detail="data.resolution is required and must be at most 500 characters")
    member = db.get(Member, row.member_id)
    if not member:
        raise HTTPException(409, detail="The linked member record is unavailable; request requires manual review")
    privacy = db.get(MemberPrivacyState, member.id)
    if not privacy:
        privacy = MemberPrivacyState(member_id=member.id)
        db.add(privacy)

    retained_categories = []
    retention_basis = None
    retention_rationale = None
    if row.request_type == "erasure":
        retention_basis = str(payload.data.get("retention_basis", "")).strip()
        retention_rationale = str(payload.data.get("retention_rationale", "")).strip()
        allowed_bases = {"financial_accounting", "dispute_or_claim", "audit_integrity", "other"}
        if payload.data.get("confirm_retention") is not True:
            raise HTTPException(422, detail="Confirm that the request is for partial redaction and linked records may remain")
        if retention_basis not in allowed_bases:
            raise HTTPException(422, detail="Choose a retention category for leader/legal review")
        if len(retention_rationale) < 10 or len(retention_rationale) > 500:
            raise HTTPException(422, detail="Give a 10 to 500 character reason for retaining linked records")
    if row.request_type == "erasure":
        # Redact direct profile/authentication data and member identifiers from
        # mutable operational records. Accounting and tamper-evident ledger records
        # stay linked; this is partial redaction, not deletion of the Member row.
        member.name = "Former member"
        member.phone_number = None
        member.pin_hash = hash_pin(secrets.token_hex(24))
        member.pin_failures = 0
        member.pin_locked = True
        member.consent_voice = False
        member.role = "inactive"
        db.query(MemberSkill).filter_by(member_id=member.id).delete(synchronize_session=False)
        db.query(Availability).filter_by(member_id=member.id).delete(synchronize_session=False)
        db.query(VoiceMessage).filter_by(member_id=member.id).delete(synchronize_session=False)
        def redact_member_reference(value):
            if isinstance(value, dict):
                return {key: ("former_member" if key in {"member_id", "who"} and item == member.id
                              else redact_member_reference(item))
                        for key, item in value.items()}
            if isinstance(value, list):
                return [redact_member_reference(item) for item in value]
            if value == member.id:
                return "former_member"
            return value

        call_rows = db.query(CallLog).filter_by(member_id=member.id).all()
        for call in call_rows:
            call.member_id = None
            call.steps_taken = redact_member_reference(call.steps_taken or [])
            call.transcript_ref = None
            call.outcome = "former_member_activity_redacted"
        db.query(AccessLog).filter_by(who=member.id).update({AccessLog.who: "former_member"},
                                                            synchronize_session=False)

        # Remove direct identifiers and free-text concern content while preserving
        # the dispute outcome/order/payout references for any required review.
        db.query(Dispute).filter_by(member_id=member.id).update(
            {Dispute.member_id: None, Dispute.voice_note: None}, synchronize_session=False)
        for entry in db.query(TeamEntry).filter_by(reported_by=member.id).all():
            entry.reported_by = "former_member"
            entry.flags = redact_member_reference(entry.flags or {})

        # Preserve the vote tally while replacing personal keys with non-identifying
        # labels. This is not a cryptographic or legal anonymization guarantee.
        for vote in db.query(Vote).all():
            cast = vote.cast or {}
            if member.id in cast:
                replacement = "former_member_vote"
                suffix = 1
                while replacement in cast:
                    suffix += 1
                    replacement = f"former_member_vote_{suffix}"
                cast[replacement] = cast.pop(member.id)
                vote.cast = cast

        for trace in db.query(AgentTrace).all():
            trace.inputs = redact_member_reference(trace.inputs or {})
            trace.tool_calls = redact_member_reference(trace.tool_calls or [])
            trace.output = redact_member_reference(trace.output or {})

        for event in db.query(Event).all():
            event.payload = redact_member_reference(event.payload or {})
        privacy.status = "redacted"
        # Scrub free text from every request for this member. A note written in
        # an earlier access/correction request could contain direct identifiers.
        db.query(PrivacyRequest).filter_by(member_id=member.id).update(
            {PrivacyRequest.details: None,
             PrivacyRequest.resolution: "Erasure review completed; linked records retained as disclosed."},
            synchronize_session=False)
        row.status = "retained_partially"
        retained_categories = ["attendance and work records (member ID remains for relational history)",
            "payout, settlement, and fairness records (member ID remains for financial history)",
            "team assignments required by retained work records", "dispute status and payout/order links",
            "vote totals with the member key replaced", "privacy request record",
            "tamper-evident ledger entries (historical ledger payloads cannot be rewritten)"]
        row.resolution = (f"Partial redaction completed. Retention category selected for review: {retention_basis}. "
                          f"Leader rationale: {retention_rationale}. This category is recorded for review and "
                          "does not itself establish a lawful retention basis.")
    else:
        if row.request_type == "correction":
            corrections = payload.data.get("corrections")
            if not isinstance(corrections, dict) or not corrections:
                raise HTTPException(422, detail="Provide one or more supported fields in data.corrections")
            allowed = {"name", "phone_number", "language"}
            if set(corrections) - allowed:
                raise HTTPException(422, detail="Only name, phone_number and language can be corrected here")
            if "name" in corrections:
                name = str(corrections["name"]).strip()
                if not name or len(name) > 120:
                    raise HTTPException(422, detail="Corrected name must be 1 to 120 characters")
                member.name = name
            if "phone_number" in corrections:
                phone = corrections["phone_number"]
                phone = str(phone).strip() if phone is not None else None
                if phone and len(phone) > 30:
                    raise HTTPException(422, detail="Corrected phone number must be at most 30 characters")
                member.phone_number = phone or None
            if "language" in corrections:
                language = str(corrections["language"]).strip()
                if not language or len(language) > 10:
                    raise HTTPException(422, detail="Corrected language must be 1 to 10 characters")
                member.language = language
        row.status = "completed"
        if row.request_type == "withdrawal":
            member.consent_voice = False
            privacy.status = "voice_withdrawn"
        elif privacy.status not in {"voice_withdrawn", "erasure_pending", "redacted"}:
            privacy.status = "active"

    if row.request_type != "erasure":
        row.resolution = resolution
    row.details = None
    row.resolved_at = datetime.utcnow()
    action = "member_erasure_redaction_completed" if row.request_type == "erasure" else "member_privacy_request_resolved"
    # Never place the member's request text or resolution narrative in the immutable ledger.
    append_ledger(db, action, {"request_id": row.id, **({} if row.request_type == "erasure" else {"member_id": member.id}),
        "request_type": row.request_type, "status": row.status, "actor": identity.get("sub")})
    db.add(Event(type=action, payload={"request_id": row.id, **({} if row.request_type == "erasure" else {"member_id": member.id}),
        "request_type": row.request_type, "actor": identity.get("sub")}))
    db.commit()
    return {"id": row.id, "request_type": row.request_type, "status": row.status,
        "privacy_status": privacy.status, "retained_categories": retained_categories,
        "retention_basis_recorded": retention_basis,
        "message": ("Partial redaction completed: the member profile and selected mutable records were redacted as described. Some work, financial, team, privacy-request, and historical ledger records remain linked for the recorded review category. This action does not certify a legal retention basis or erase provider-held data/backups." if row.request_type == "erasure" else "Request review completed."),
        "stub": False}


@router.get("/orders/{order_id}")
def get_order(order_id: str, db: Session = Depends(get_db),
              identity: dict = Depends(require_identity)):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    if identity.get("role") == "buyer" and identity.get("order_id") != order_id:
        raise HTTPException(403, detail="Buyer link is limited to its order")
    if identity.get("role") not in {"leader", "buyer", "team_lead", "member"}:
        raise HTTPException(403, detail="This role cannot view order details")
    costing = compute_costing(qty=order.qty, materials_unit=order.materials_unit)
    offer_evaluation = evaluate_offer(offer=order.offer, qty=order.qty,
                                      floor_price=costing["floor_price"]) if order.offer is not None else None
    buyer_state = db.get(BuyerOrderState, order_id)
    return {"id": order.id, "buyer": order.buyer, "item": order.item, "qty": order.qty,
            "deadline_day": order.deadline_day, "current_day": order.current_day,
            "status": order.status, "materials_unit": order.materials_unit, "offer": order.offer,
            "quote": order.quote, "payment_terms": order.payment_terms, "checklist": order.checklist,
            "sample_status": buyer_state.sample_status if buyer_state else "not_available",
            "delivery_status": buyer_state.delivery_status if buyer_state else "not_available",
            "costing": costing, "offer_evaluation": offer_evaluation, "stub": False}


@router.post("/orders/{order_id}/offer")
def offer(order_id: str, payload: OfferPayload, db: Session = Depends(get_db),
          identity: dict = Depends(require_roles("leader"))):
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
def cashflow(order_id: str, terms: str = "A", db: Session = Depends(get_db),
             identity: dict = Depends(require_roles("leader"))):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    costing = compute_costing(qty=order.qty, materials_unit=order.materials_unit)
    price = (order.offer if order.status == "accepted" and order.offer is not None
             else order.quote or costing["floor_price"])
    try:
        result = plan_cashflow(qty=order.qty, materials_unit=order.materials_unit,
                               quote=price, terms=terms)
        result["unit_price"] = price
        result["price_basis"] = "accepted_buyer_offer" if order.status == "accepted" else "group_quote"
        return result
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc


@router.post("/orders/{order_id}/cashflow")
def custom_cashflow(order_id: str, payload: CashflowPayload, db: Session = Depends(get_db),
                    identity: dict = Depends(require_roles("leader"))):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    costing = compute_costing(qty=order.qty, materials_unit=order.materials_unit)
    price = (order.offer if order.status == "accepted" and order.offer is not None
             else order.quote or costing["floor_price"])
    try:
        result = plan_cashflow(
            qty=order.qty,
            materials_unit=order.materials_unit,
            quote=price,
            terms=payload.terms,
            custom_payments=payload.custom_payments,
            material_purchases=payload.material_purchases or None,
            wage_runs=payload.wage_runs or None,
        )
        result["unit_price"] = price
        result["price_basis"] = "accepted_buyer_offer" if order.status == "accepted" else "group_quote"
        return result
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc


@router.get("/orders/{order_id}/rules")
def get_rules(order_id: str, db: Session = Depends(get_db),
              identity: dict = Depends(require_roles("leader"))):
    if not db.get(Order, order_id):
        raise HTTPException(404, detail="Order not found")
    current = db.get(Rule, order_id)
    return {"order_id": order_id, "rules": current.data if current else None,
            "locked": bool(current and current.locked_at), "stub": False}


@router.put("/orders/{order_id}/rules")
def set_rules(order_id: str, payload: GenericPayload, db: Session = Depends(get_db),
              identity: dict = Depends(require_roles("leader"))):
    if not db.get(Order, order_id):
        raise HTTPException(404, detail="Order not found")
    current = db.get(Rule, order_id)
    if current and current.locked_at:
        append_ledger(db, "locked_rules_mutation_rejected", {"order_id": order_id, "attempted_rules": payload.data})
        db.commit()
        raise HTTPException(409, detail="Rules are locked for this order")
    try:
        resolved = resolve_rules(payload.data)
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc
    if current:
        current.data = resolved
    else:
        current = Rule(order_id=order_id, data=resolved)
        db.add(current)
    append_ledger(db, "rules_updated", {"order_id": order_id, "rules": resolved})
    db.commit()
    return {"order_id": order_id, "rules": resolved, "locked": False}


@router.post("/orders/{order_id}/rules/lock")
def lock_rules(order_id: str, db: Session = Depends(get_db),
               identity: dict = Depends(require_roles("leader"))):
    if not db.get(Order, order_id):
        raise HTTPException(404, detail="Order not found")
    current = db.get(Rule, order_id)
    if not current:
        current = Rule(order_id=order_id, data=resolve_rules({}))
        db.add(current)
    if not current.locked_at:
        current.locked_at = datetime.utcnow()
        append_ledger(db, "order_locked", {"order_id": order_id, "rules": current.data})
        db.commit()
    return {"order_id": order_id, "rules": current.data, "locked": True,
            "locked_at": current.locked_at.isoformat() + "Z"}


@router.post("/votes")
def create_vote(payload: GenericPayload, db: Session = Depends(get_db),
                identity: dict = Depends(require_roles("leader"))):
    data = payload.data
    vote_type = data.get("type")
    if vote_type not in {"price_override", "rules", "loan_terms", "payout_approval", "batch_rejection"}:
        raise HTTPException(422, detail="Unsupported vote type")
    options = data.get("options", {})
    if "cast" in data:
        raise HTTPException(422, detail="Create the vote first, then each voter must call POST /api/votes/{vote_id}/cast with their session")
    order_id = data.get("order_id")
    if order_id and not db.get(Order, order_id):
        raise HTTPException(404, detail="Order not found")
    reason = data.get("reason")
    if vote_type == "price_override" and not reason:
        raise HTTPException(422, detail="Price override vote requires a reason")
    vote_id = str(uuid4())
    vote = Vote(id=vote_id, order_id=order_id, type=vote_type, options=options,
                cast={"votes": []}, quorum_met=False, reason=reason, passed=False)
    db.add(vote)
    db.commit()
    return {"id": vote_id, "order_id": order_id, "type": vote_type, "options": options,
            "reason": reason, "quorum_met": False, "passed": False}


@router.post("/votes/{vote_id}/cast")
def cast_vote(vote_id: str, payload: GenericPayload, db: Session = Depends(get_db),
              identity: dict = Depends(require_vote_identity)):
    vote = db.get(Vote, vote_id)
    if not vote:
        raise HTTPException(404, detail="Vote not found")
    if vote.passed:
        raise HTTPException(409, detail="Vote is already closed")
    choice = payload.data.get("choice")
    if not isinstance(choice, bool):
        raise HTTPException(422, detail="data.choice must be true or false")
    actor_id, role = identity.get("sub"), identity.get("role")
    if role not in {"leader", "member", "team_lead"}:
        raise HTTPException(403, detail="This role cannot vote")
    cast = vote.cast.get("votes", [])
    if any(row.get("actor_id") == actor_id for row in cast):
        raise HTTPException(409, detail="This member has already voted")
    cast.append({"actor_id": actor_id, "role": role, "choice": choice})
    rule = db.get(Rule, vote.order_id) if vote.order_id else None
    quorum = (rule.data if rule else resolve_rules({})).get("quorum", {"leader": True, "members_min": 2})
    result = tally_vote(cast, quorum)
    vote.cast = {"votes": cast, **result}
    vote.quorum_met = result["quorum_met"]
    vote.passed = result["passed"]
    if vote.passed:
        append_ledger(db, "vote_passed", {"vote_id": vote.id, "order_id": vote.order_id,
            "type": vote.type, "reason": vote.reason, "result": result})
    db.commit()
    return {"id": vote.id, **result, "passed": vote.passed}


@router.get("/votes/{vote_id}")
def get_vote(vote_id: str, db: Session = Depends(get_db),
             identity: dict = Depends(require_roles("leader"))):
    vote = db.get(Vote, vote_id)
    if not vote:
        raise HTTPException(404, detail="Vote not found")
    result = vote.cast
    return {"id": vote.id, "type": vote.type, "options": vote.options,
            "reason": vote.reason, "quorum_met": vote.quorum_met, "passed": vote.passed,
            "votes_for": result.get("votes_for", 0), "votes_against": result.get("votes_against", 0)}


@router.post("/orders/{order_id}/offer/accept")
def accept_offer(order_id: str, payload: GenericPayload, db: Session = Depends(get_db),
                 identity: dict = Depends(require_roles("leader"))):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    offer_rupees = payload.data.get("offer", order.offer)
    if isinstance(offer_rupees, bool) or not isinstance(offer_rupees, int) or offer_rupees < 0:
        raise HTTPException(422, detail="data.offer must be a non-negative whole-rupee integer")
    materials_unit = payload.data.get("materials_unit", order.materials_unit)
    if isinstance(materials_unit, bool) or not isinstance(materials_unit, int) or materials_unit < 0:
        raise HTTPException(422, detail="data.materials_unit must be a non-negative whole-rupee integer")
    vote_id = payload.data.get("vote_id")
    vote = db.get(Vote, vote_id) if vote_id else None
    costing = compute_costing(qty=order.qty, materials_unit=materials_unit)
    evaluation = evaluate_offer(offer=offer_rupees, qty=order.qty,
                                floor_price=costing["floor_price"])
    if evaluation["requires_override"] and not (
        vote and vote.order_id == order_id and vote.type == "price_override" and vote.passed
    ):
        raise HTTPException(409, detail="Below-floor offer requires a passed price_override vote")
    order.offer = offer_rupees
    order.materials_unit = materials_unit
    order.status = "accepted"
    append_ledger(db, "offer_accepted", {"order_id": order_id, "offer": offer_rupees,
                                         "vote_id": vote.id if vote else None})
    db.commit()
    return {"order_id": order_id, "accepted_quote": offer_rupees, "group_quote": order.quote,
            "status": order.status,
            "vote_id": vote.id if vote else None}


@router.post("/orders/{order_id}/teams/form")
def form_teams(order_id: str, db: Session = Depends(get_db),
               identity: dict = Depends(require_roles("leader"))):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    stages = db.query(Stage).filter_by(order_id=order_id).all()
    teams_result = []
    for stage in sorted(stages, key=lambda s: (-(s.piece_rate * s.qty), s.stage)):
        team = db.query(Team).filter_by(order_id=order_id, stage=stage.stage).first()
        rows = db.query(TeamMember).filter_by(team_id=team.id).all() if team else []
        assigned = [r.member_id for r in rows if not r.is_helper]
        helpers = [r.member_id for r in rows if r.is_helper]
        candidates = db.query(MemberSkill).filter_by(stage=stage.stage).all()
        candidate_scores = []
        for candidate in candidates:
            historical = db.query(FairnessHistory).filter_by(member_id=candidate.member_id).order_by(
                FairnessHistory.id.desc()).limit(3).all()
            # Entitled value shares do not exist in the current contract rows;
            # do not invent a numeric debt from received rupees alone.
            debt = None if not historical else None
            result = score_candidate(skill=100 if candidate.skill_level > 0 else 0,
                                     available=True, defect_rate_pct=candidate.defect_rate,
                                     fairness_debt=debt)
            candidate_scores.append({"member_id": candidate.member_id, **result})
        teams_result.append({"stage": stage.stage, "team_id": team.id if team else None,
            "members": assigned, "bench": helpers,
            "stage_value": stage.piece_rate * stage.qty,
            "score_components": candidate_scores,
            "fairness_rotation": {"status": "historical_entitlements_not_recorded",
                                  "debt_used": 0}})
    proposal_id = str(uuid4())
    proposal = Proposal(id=proposal_id, agent="deterministic_team_engine", type="team_formation",
                        options={"teams": teams_result}, status="awaiting_approval")
    db.add(proposal)
    append_ledger(db, "team_formation_proposed", {"order_id": order_id,
                                                    "proposal_id": proposal_id})
    db.commit()
    return {"order_id": order_id, "proposal_id": proposal_id, "teams": teams_result,
            "requires_approval": True, "stub": False}


@router.post("/orders/{order_id}/teams/approve")
def approve_teams(order_id: str, payload: GenericPayload, db: Session = Depends(get_db),
                  identity: dict = Depends(require_roles("leader"))):
    if not db.get(Order, order_id):
        raise HTTPException(404, detail="Order not found")
    proposal = db.get(Proposal, payload.data.get("proposal_id"))
    if not proposal or proposal.type != "team_formation" or proposal.status != "awaiting_approval":
        raise HTTPException(404, detail="Pending team proposal not found")
    reason = payload.data.get("reason")
    proposed = proposal.options["teams"]
    overrides = payload.data.get("teams")
    if overrides is not None and not reason:
        raise HTTPException(422, detail="Leader override requires a reason")
    chosen = overrides or proposed
    for item in chosen:
        team = db.query(Team).filter_by(order_id=order_id, stage=item["stage"]).first()
        if not team:
            raise HTTPException(422, detail=f"Unknown stage {item['stage']}")
        db.query(TeamMember).filter_by(team_id=team.id).delete()
        for member_id in item.get("members", []) + item.get("bench", []):
            is_helper = member_id in item.get("bench", [])
            db.add(TeamMember(member_id=member_id, team_id=team.id,
                role="member", from_day=1, to_day=12, is_helper=is_helper))
    proposal.status = "approved"
    proposal.chosen = "leader_override" if overrides is not None else "proposed"
    append_ledger(db, "team_formation_approved", {"order_id": order_id,
        "proposal_id": proposal.id, "reason": reason, "override": overrides is not None})
    db.commit()
    return {"order_id": order_id, "proposal_id": proposal.id, "approved": True,
            "override": overrides is not None, "reason": reason}


@router.get("/orders/{order_id}/targets")
def targets(order_id: str, db: Session = Depends(get_db),
            identity: dict = Depends(require_identity)):
    if not db.get(Order, order_id):
        raise HTTPException(404, detail="Order not found")
    if identity.get("role") not in {"leader", "member", "team_lead"}:
        raise HTTPException(403, detail="This role cannot read stage targets")
    stages = db.query(Stage).filter_by(order_id=order_id).all()
    ordered = {s.stage: s for s in stages}
    predecessor = {"stitching": "cutting", "finishing": "stitching"}
    response = []
    for stage in stages:
        team = db.query(Team).filter_by(order_id=order_id, stage=stage.stage).first()
        if not team:
            continue
        if identity.get("role") in {"member", "team_lead"} and not db.query(TeamMember).filter_by(
                member_id=identity.get("sub"), team_id=team.id).first():
            continue
        entries = db.query(TeamEntry).filter_by(team_id=team.id, status="approved").all()
        approved = {}
        for entry in entries:
            approved[entry.day] = approved.get(entry.day, 0) + entry.qty
        upstream_daily = {}
        prior = predecessor.get(stage.stage)
        if prior and prior in ordered:
            prior_team = db.query(Team).filter_by(order_id=order_id, stage=prior).first()
            prior_entries = db.query(TeamEntry).filter_by(team_id=prior_team.id, status="approved").all() if prior_team else []
            by_day = {}
            for entry in prior_entries:
                by_day[entry.day] = by_day.get(entry.day, 0) + entry.qty
            delivered = sum(qty for entry_day, qty in by_day.items()
                            if entry_day < stage.start_day)
            for day in range(stage.start_day, stage.end_day + 1):
                delivered += by_day.get(day, 0)
                upstream_daily[day] = delivered
        rows = make_daily_targets(start_day=stage.start_day, end_day=stage.end_day,
            base_target=stage.base_daily_target, approved_counts=approved,
            upstream_counts=upstream_daily, prior_stage=prior is not None)
        for row in rows:
            stored = db.query(DailyTarget).filter_by(team_id=team.id, day=row["day"]).first()
            if stored:
                stored.base_target = row["base_target"]
                stored.carry_over = row["carry_over"]
                stored.total_target = row["total_target"]
                stored.actual_approved = row["actual_approved"]
            else:
                db.add(DailyTarget(team_id=team.id, day=row["day"],
                    base_target=row["base_target"], carry_over=row["carry_over"],
                    total_target=row["total_target"], actual_approved=row["actual_approved"]))
        response.extend({"team_id": team.id, "stage": stage.stage, **row} for row in rows)
    db.commit()
    return {"order_id": order_id, "targets": response, "stub": False}


@router.post("/attendance")
def attendance(payload: GenericPayload, db: Session = Depends(get_db),
               identity: dict = Depends(require_roles("leader"))):
    data = payload.data
    member_id, team_id = data.get("member_id"), data.get("team_id")
    if not db.get(Team, team_id):
        raise HTTPException(422, detail="data.team_id must identify a team")
    hours = data.get("hours")
    if isinstance(hours, bool) or not isinstance(hours, int) or hours < 0:
        raise HTTPException(422, detail="data.hours must be a non-negative integer in hundredths of an hour")
    day = data.get("day")
    if isinstance(day, bool) or not isinstance(day, int) or day < 1:
        raise HTTPException(422, detail="data.day must be a positive working day")
    source = data.get("source", "leader")
    if source not in {"call", "leader"}:
        raise HTTPException(422, detail="data.source must be call or leader")
    flags = []
    if hours > 600:
        flags.append("please re-check: hours exceed the 6-hour daily cap")
    existing = db.query(Attendance).filter_by(member_id=member_id, team_id=team_id, day=day).first()
    if existing:
        raise HTTPException(409, detail="Attendance already exists for this member, team, and day")
    attendance_id = str(uuid4())
    row = Attendance(id=attendance_id, member_id=member_id, team_id=team_id, day=day,
        hours=hours, source=source, status="provisional", flags={"messages": flags})
    db.add(row)
    db.add(Event(type="attendance_logged", order_id=db.get(Team, team_id).order_id,
                 payload={"attendance_id": attendance_id, "team_id": team_id, "member_id": member_id,
                          "day": day, "hours": hours, "flags": flags}))
    append_ledger(db, "attendance_logged", {"attendance_id": attendance_id,
        "member_id": member_id, "team_id": team_id, "day": day, "hours": hours, "source": source})
    db.commit()
    return {"id": attendance_id, "member_id": member_id, "team_id": team_id,
            "day": day, "hours": hours, "source": source, "status": "provisional",
            "flags": flags, "stub": False}


@router.post("/team-entries")
def team_entry(payload: TeamEntryPayload, db: Session = Depends(get_db),
               identity: dict = Depends(require_identity)):
    data = payload.data
    team_id = data.get("team_id")
    team = db.get(Team, team_id) if team_id else None
    if not team:
        raise HTTPException(422, detail="data.team_id must identify a team")
    if identity.get("role") == "team_lead":
        lead = db.query(TeamMember).filter_by(member_id=identity.get("sub"),
            team_id=team_id, role="team_lead").first()
        if not lead:
            raise HTTPException(403, detail="Team lead session does not match this team")
    elif identity.get("role") != "leader":
        raise HTTPException(403, detail="Only the leader or that team's lead can submit counts")
    day, qty = data.get("day"), data.get("qty")
    if isinstance(day, bool) or not isinstance(day, int) or day < 1:
        raise HTTPException(422, detail="data.day must be a positive working day")
    if isinstance(qty, bool) or not isinstance(qty, int) or qty < 0:
        raise HTTPException(422, detail="data.qty must be a non-negative integer count")
    source = data.get("source", "leader")
    if source not in {"call", "leader"}:
        raise HTTPException(422, detail="data.source must be call or leader")
    key = data.get("idempotency_key")
    if key:
        existing = db.query(TeamEntry).filter_by(idempotency_key=key).first()
        if existing:
            return {"id": existing.id, "team_id": existing.team_id, "day": existing.day,
                    "qty": existing.qty, "source": existing.source, "status": existing.status,
                    "flags": existing.flags, "duplicate": True}
    entry_id = str(uuid4())
    entry = TeamEntry(id=entry_id, team_id=team_id, day=day, qty=qty,
        reported_by=str(data.get("reported_by", "leader")), source=source,
        photo_url=data.get("photo_url"), status="provisional", flags={}, idempotency_key=key)
    db.add(entry)
    recent = db.query(TeamEntry).filter_by(team_id=team_id, status="approved").order_by(TeamEntry.day.desc()).limit(3).all()
    normal_rate = (sum(row.qty for row in recent) / len(recent)) if recent else None
    flags = []
    if normal_rate is not None and qty > normal_rate * 3:
        flags.append("please re-check: count is more than three times the recent rate")
    if not data.get("photo_url"):
        flags.append("please re-check: no photo attached")
    entry.flags = {"messages": flags}
    db.add(Event(type="team_count_reported", order_id=team.order_id,
                 payload={"entry_id": entry_id, "team_id": team_id, "day": day,
                          "qty": qty, "source": source, "flags": flags}))
    append_ledger(db, "team_count_reported", {"entry_id": entry_id, "team_id": team_id,
        "day": day, "qty": qty, "source": source, "flags": flags})
    db.commit()
    return {"id": entry_id, "team_id": team_id, "day": day, "qty": qty,
            "source": source, "status": "provisional", "flags": flags, "stub": False}


@router.patch("/attendance/{entry_id}")
def attendance_decision(entry_id: str, payload: GenericPayload, db: Session = Depends(get_db),
                        identity: dict = Depends(require_roles("leader"))):
    row = db.get(Attendance, entry_id)
    if not row:
        raise HTTPException(404, detail="Attendance entry not found")
    status = payload.data.get("status")
    if status not in {"approved", "rejected"}:
        raise HTTPException(422, detail="data.status must be approved or rejected")
    row.status = status
    append_ledger(db, "attendance_" + status, {"attendance_id": entry_id,
        "member_id": row.member_id, "team_id": row.team_id, "day": row.day})
    db.commit()
    return {"id": row.id, "member_id": row.member_id, "status": row.status, "stub": False}


@router.patch("/team-entries/{entry_id}")
def team_entry_decision(entry_id: str, payload: GenericPayload, db: Session = Depends(get_db),
                        identity: dict = Depends(require_roles("leader"))):
    entry = db.get(TeamEntry, entry_id)
    if not entry:
        raise HTTPException(404, detail="Team entry not found")
    status = payload.data.get("status")
    if status not in {"approved", "rejected"}:
        raise HTTPException(422, detail="data.status must be approved or rejected")
    entry.status = status
    append_ledger(db, "team_entry_" + status, {"entry_id": entry_id, "team_id": entry.team_id,
                                               "day": entry.day, "qty": entry.qty})
    db.commit()
    return {"id": entry.id, "team_id": entry.team_id, "day": entry.day,
            "qty": entry.qty, "status": entry.status, "stub": False}


@router.post("/quality-checks")
def quality_check(payload: GenericPayload, db: Session = Depends(get_db),
                  identity: dict = Depends(require_roles("leader"))):
    data = payload.data
    team = db.get(Team, data.get("team_id"))
    if not team:
        raise HTTPException(422, detail="data.team_id must identify a team")
    sample_size, defects = data.get("sample_size"), data.get("defects")
    if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in (sample_size, defects)):
        raise HTTPException(422, detail="sample_size and defects must be non-negative integers")
    if defects > sample_size:
        raise HTTPException(422, detail="defects cannot exceed sample_size")
    day = data.get("day", 1)
    if isinstance(day, bool) or not isinstance(day, int) or day < 1:
        raise HTTPException(422, detail="day must be a positive integer")
    check_id = str(uuid4())
    row = QualityCheck(id=check_id, team_id=team.id, day=day,
        sample_size=sample_size, defects=defects, defect_tag=data.get("defect_tag"),
        cause_code=data.get("cause_code"), photo_url=data.get("photo_url"),
        first_article=bool(data.get("first_article", False)), decided_by=identity.get("sub"))
    db.add(row)
    append_ledger(db, "quality_check_recorded", {"check_id": check_id, "team_id": team.id,
        "sample_size": sample_size, "defects": defects, "cause_code": row.cause_code})
    db.commit()
    return {"id": check_id, "team_id": team.id, "sample_size": sample_size,
            "defects": defects, "stub": False}


@router.post("/orders/{order_id}/reliability")
def record_reliability(order_id: str, payload: GenericPayload, db: Session = Depends(get_db),
                       identity: dict = Depends(require_roles("leader"))):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    outcome = payload.data.get("delivered_on_time")
    if not isinstance(outcome, bool):
        raise HTTPException(422, detail="data.delivered_on_time must be true or false")
    row = db.get(ReliabilityRecord, order_id)
    if row and row.recorded_at:
        raise HTTPException(409, detail="Reliability outcome has already been recorded for this order")
    db.add(ReliabilityRecord(order_id=order_id, delivered_on_time=outcome,
        source="leader", note=payload.data.get("note"), recorded_at=datetime.utcnow()))
    order.status = "delivered"
    append_ledger(db, "delivery_outcome_recorded", {"order_id": order_id,
        "delivered_on_time": outcome, "source": "leader"})
    db.commit()
    return {"order_id": order_id, "delivered_on_time": outcome, "recorded": True}


@router.get("/reliability")
def reliability(db: Session = Depends(get_db), identity: dict = Depends(require_roles("leader"))):
    orders = db.query(ReliabilityRecord).all()
    on_time = sum(row.delivered_on_time for row in orders)
    checks = db.query(QualityCheck).all()
    sampled = sum(row.sample_size for row in checks)
    rejects = sum(row.defects for row in checks)
    disputes = db.query(Dispute).filter(Dispute.order_id.is_not(None)).all()
    total_orders = db.query(Order).count()
    return {
        "on_time_delivery": {"measured": bool(orders), "on_time_orders": on_time,
            "completed_orders": len(orders), "percent": round(on_time * 100 / len(orders), 1) if orders else None},
        "rejection_rate": {"measured": sampled > 0, "rejected_samples": rejects,
            "sampled_pieces": sampled, "percent": round(rejects * 100 / sampled, 1) if sampled else None},
        "disputes_per_order": {"measured": total_orders > 0, "disputes": len(disputes),
            "orders": total_orders, "rate": round(len(disputes) / total_orders, 2) if total_orders else None},
        "stub": False,
    }


@router.post("/orders/{order_id}/simulate-day")
def simulate_day(order_id: str, payload: SimulatePayload, db: Session = Depends(get_db),
                 identity: dict = Depends(require_roles("leader"))):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    if order.current_day >= order.deadline_day:
        raise HTTPException(409, detail="Order is already at its deadline")
    day = order.current_day + 1
    scenario = payload.data.get("scenario", "")
    created = []
    if scenario not in {"", "S1", "S2", "S3", "S4"}:
        raise HTTPException(422, detail="scenario must be S1, S2, S3, S4, or omitted")
    if scenario == "S1" and 3 <= day <= 6:
        qty = {3: 22, 4: 20, 5: 21, 6: 21}[day]
        team = db.query(Team).filter_by(order_id=order_id, stage="stitching").first()
        key = f"{order_id}-S1-stitching-day-{day}"
        if team and not db.query(TeamEntry).filter_by(idempotency_key=key).first():
            row = TeamEntry(id=str(uuid4()), team_id=team.id, day=day, qty=qty,
                reported_by="simulate-day", source="leader", status="approved",
                flags={"scenario": "S1"}, idempotency_key=key)
            db.add(row)
            created.append({"team_id": team.id, "day": day, "qty": qty, "status": "approved"})
    order.current_day = day
    event = Event(type="day_closed", order_id=order_id,
                  payload={"day": day, "scenario": scenario or None, "entries": created})
    db.add(event)
    emitted = [{"type": "day_closed", "day": day}]
    if scenario == "S1" and day == 6:
        team = db.query(Team).filter_by(order_id=order_id, stage="stitching").first()
        context = load_team_risk_context(db, order_id, team.id) if team else None
        if context and context["risk"]["shortfall"] > 0:
            risk_result = context["risk"]
            risk_payload = {"team_id": team.id, "approved_total": risk_result["done"],
                "projected_finish": risk_result["projected_finish"],
                "shortfall": risk_result["shortfall"], "risk_band": risk_result["risk_band"],
                "recent_reject_rate": risk_result["recent_reject_rate"],
                "reject_rate_source": context["reject_rate_source"], "scenario": "S1"}
            db.add(Event(type="shortfall_detected", order_id=order_id, payload=risk_payload))
            emitted.append({"type": "shortfall_detected", **risk_payload})
    append_ledger(db, "day_closed", {"order_id": order_id, "day": day,
        "scenario": scenario or None, "entries": created})
    db.commit()
    return {"order_id": order_id, "current_day": day, "scenario": scenario or None,
            "entries": created, "events": emitted, "stub": False}


@router.post("/orders/{order_id}/recovery/propose")
def propose_recovery(order_id: str, db: Session = Depends(get_db),
                     identity: dict = Depends(require_roles("leader"))):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    shortfall_event = (db.query(Event).filter_by(order_id=order_id, type="shortfall_detected")
        .order_by(Event.id.desc()).first())
    if not shortfall_event:
        raise HTTPException(409, detail="No shortfall event exists for this order")
    team_id = shortfall_event.payload.get("team_id")
    context = load_team_risk_context(db, order_id, team_id) if team_id else None
    if not context:
        raise HTTPException(422, detail="Shortfall event refers to an unknown stage team")
    baseline = context["risk"]
    if baseline["shortfall"] == 0:
        raise HTTPException(409, detail="Current team data no longer shows a shortfall")
    team = context["team"]
    stage = context["stage"]
    helper_ids = context["available_helpers"][:2]
    options = {}
    if helper_ids:
        options["lend_helpers"] = {
            "type": "lend_helpers", "team_id": team_id, "helpers": helper_ids,
            **calculate_recovery_option(option="lend_helpers", stage_qty=stage.qty,
                done=baseline["done"], recent_rate=baseline["recent_daily_rate"],
                days_left=baseline["days_left"],
                recent_reject_rate=baseline["recent_reject_rate"],
                team_size=context["team_size"], helpers=helper_ids,
                helper_factor=context["helper_factor"]),
        }
    current_hours = context["current_hours_per_member"]
    if current_hours is not None and current_hours < context["daily_hours_cap"]:
        extra_hours = context["daily_hours_cap"] - current_hours
        options["add_hours"] = {
            "type": "add_hours", "team_id": team_id,
            "extra_hours_per_member": extra_hours,
            **calculate_recovery_option(option="add_hours", stage_qty=stage.qty,
                done=baseline["done"], recent_rate=baseline["recent_daily_rate"],
                days_left=baseline["days_left"],
                recent_reject_rate=baseline["recent_reject_rate"],
                team_size=context["team_size"],
                current_hours_per_member=current_hours, extra_hours=extra_hours,
                daily_hours_cap=context["daily_hours_cap"]),
        }
    extra_days = 2
    options["extend_deadline"] = {
        "type": "extend_deadline", "team_id": team_id, "extra_days": extra_days,
        **calculate_recovery_option(option="extend_deadline", stage_qty=stage.qty,
            done=baseline["done"], recent_rate=baseline["recent_daily_rate"],
            days_left=baseline["days_left"],
            recent_reject_rate=baseline["recent_reject_rate"],
            team_size=max(1, context["team_size"]), extend_days=extra_days),
    }
    proposal_id = str(uuid4())
    proposal = Proposal(id=proposal_id, agent="risk_engine",
        type="recovery", options={"order_id": order_id, "team_id": team_id,
            "stage": team.stage, "current_shortfall": baseline,
            "stage_end_day": stage.end_day if stage else None, "options": options},
        status="proposed")
    db.add(proposal)
    db.add(Event(type="proposal_created", order_id=order_id,
        payload={"proposal_id": proposal_id, "team_id": team_id, "source": "risk_engine"}))
    append_ledger(db, "proposal_created", {"proposal_id": proposal_id,
        "order_id": order_id, "team_id": team_id, "source": "risk_engine"})
    db.commit()
    return {"id": proposal_id, "order_id": order_id, "team_id": team_id,
            "options": options, "requires_leader_approval": True,
            "source": "deterministic risk engine", "stub": False}


@router.post("/orders/{order_id}/recovery/agent-propose")
def agent_recovery_proposal(order_id: str, db: Session = Depends(get_db),
                            identity: dict = Depends(require_roles("leader"))):
    """Call Lyzr to rank trusted, code-computed options; never execute them."""
    if not recovery_agent_ready():
        raise HTTPException(503, detail="Configure LYZR_API_KEY and LYZR_AGENT_ID first")
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")

    contexts = [load_team_risk_context(db, order_id, row.id)
                for row in db.query(Team).filter_by(order_id=order_id).all()]
    # Past/future stages and teams without a recorded production pace can show
    # a large shortfall, but their recovery simulations have no usable baseline.
    # Only propose for an active stage with members and recent approved output.
    contexts = [context for context in contexts
                if context and context["team_size"] > 0
                and context["stage"].start_day <= order.current_day <= context["stage"].end_day
                and context["risk"]["recent_daily_rate"] > 0
                and context["risk"]["shortfall"] > 0]
    if not contexts:
        raise HTTPException(409, detail="No stage team currently has a projected shortfall")
    context = max(contexts, key=lambda row: row["risk"]["shortfall_pct"])
    team, stage, risk_result = context["team"], context["stage"], context["risk"]

    shortfall_result = get_shortfall(order_id, team.id, db)
    tool_results = {"get_shortfall": shortfall_result, "options": {}}
    tool_calls = [{"name": "get_shortfall",
                   "request": {"order_id": order_id, "team_id": team.id},
                   "result": shortfall_result}]

    option_requests = []
    helpers = context["available_helpers"][:2]
    if helpers:
        option_requests.append(SimulateOptionRequest(order_id=order_id, team_id=team.id,
            option="lend_helpers", helpers=helpers))
    planned_hours = context["current_hours_per_member"]
    cap = context["daily_hours_cap"]
    if planned_hours is not None and planned_hours < cap:
        option_requests.append(SimulateOptionRequest(order_id=order_id, team_id=team.id,
            option="add_hours", extra_hours=cap - planned_hours))
    # Two working days is the shared S1 extension example; the approval route
    # applies this only after the leader chooses it.
    option_requests.append(SimulateOptionRequest(order_id=order_id, team_id=team.id,
        option="extend_deadline", extend_days=2))

    for request in option_requests:
        result = simulate_option(request, db)
        tool_results["options"][request.option] = result
        tool_calls.append({"name": "simulate_option", "request": request.model_dump(),
                           "result": result})

    allowed_option_types = ", ".join(tool_results["options"])
    available_helpers = ", ".join(shortfall_result["available_helpers"]) or "none"
    instructions = (
        "You are the Sakhi Sutra Recovery Agent. Rank the feasible options from "
        "best to worst using only the attached read-only tool results. Do not "
        f"return any option type other than: {allowed_option_types}. "
        "If lend_helpers is absent from that list, do not include or recommend it. "
        f"Eligible helper IDs are exactly: {available_helpers}. "
        "calculate or invent numbers. Do not execute, approve, or change state. "
        "Return JSON only with top-level keys options, recommended, and "
        "buyer_message_draft. Each options item must have type, projected_finish, "
        "shortfall, risk_band, who_is_affected, explanation. Copy the four result "
        "fields exactly from that option's tool result. recommended must equal "
        "the first option's type. A buyer message is allowed only when "
        "extend_deadline is recommended; otherwise use null."
    )
    message = (instructions + "\n\nTrusted tool results:\n" +
               json.dumps(tool_results, sort_keys=True, ensure_ascii=False))
    session_id = f"sakhi-recovery-{uuid4()}"

    def invoke(validation_errors: list[str]):
        retry_message = message
        if validation_errors:
            retry_message += ("\n\nYour previous JSON was rejected. Correct it once using "
                "these validator errors and the same trusted tool results: " +
                json.dumps(validation_errors, ensure_ascii=False))
        response_text = call_recovery_agent(session_id=session_id, message=retry_message)
        try:
            return json.loads(response_text)
        except json.JSONDecodeError:
            return response_text

    agent_result = run_and_trace_recovery_agent(db,
        inputs={"order_id": order_id, "team_id": team.id,
                "current_day": order.current_day,
                "requesting_actor": identity.get("sub")},
        tool_calls=tool_calls, tool_results=tool_results, invoke=invoke)
    if not agent_result["accepted"]:
        message = ("Lyzr agent invocation failed; no proposal was created"
            if agent_result["validator_result"].get("invocation_error") else
            "Recovery Agent output failed validation after one retry")
        raise HTTPException(502, detail={"message": message,
            "validator_result": agent_result["validator_result"],
            "trace_ids": agent_result["trace_ids"]})

    output = agent_result["output"]
    action_options = {}
    for rank, proposed in enumerate(output["options"], start=1):
        kind = proposed["type"]
        computed = tool_results["options"][kind]
        action = {"type": kind, "team_id": team.id,
            "projected_finish": computed["projected_finish"],
            "shortfall": computed["shortfall"],
            "shortfall_pct": computed["shortfall_pct"],
            "risk_band": computed["risk_band"],
            "who_is_affected": computed["who_is_affected"],
            "explanation": proposed["explanation"], "rank": rank}
        if kind == "lend_helpers":
            action["helpers"] = computed["who_is_affected"]
        elif kind == "add_hours":
            action["extra_hours_per_member"] = computed["extra_hours_applied"]
        else:
            action["extra_days"] = computed["extra_days"]
        action_options[kind] = action

    proposal_id = str(uuid4())
    proposal = Proposal(id=proposal_id, agent="lyzr_recovery_agent", type="recovery",
        options={"order_id": order_id, "team_id": team.id, "stage": team.stage,
            "current_shortfall": risk_result, "options": action_options,
            "agent_output": output, "recommended": output["recommended"],
            "buyer_message_draft": output["buyer_message_draft"]},
        status="proposed")
    db.add(proposal)
    db.add(Event(type="proposal_created", order_id=order_id,
        payload={"proposal_id": proposal_id, "team_id": team.id,
                 "source": "lyzr_recovery_agent", "recommended": output["recommended"]}))
    append_ledger(db, "proposal_created", {"proposal_id": proposal_id,
        "order_id": order_id, "team_id": team.id, "source": "lyzr_recovery_agent",
        "recommended": output["recommended"], "trace_ids": agent_result["trace_ids"]})
    db.commit()
    return {"id": proposal_id, "order_id": order_id, "team_id": team.id,
        "options": action_options, "recommended": output["recommended"],
        "buyer_message_draft": output["buyer_message_draft"],
        "trace_ids": agent_result["trace_ids"],
        "requires_leader_approval": True, "source": "lyzr_recovery_agent", "stub": False}


@router.get("/orders/{order_id}/today", response_model=TodayQueueResponse,
            summary="Get the leader's Today decision queue")
def today_queue(order_id: str, limit: int = 5, db: Session = Depends(get_db),
                identity: dict = Depends(require_roles("leader"))):
    """Return the highest-priority pending decisions for the leader dashboard."""
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    if limit < 1 or limit > 5:
        raise HTTPException(422, detail="limit must be between 1 and 5")

    teams = db.query(Team).filter_by(order_id=order_id).all()
    team_by_id = {team.id: team for team in teams}
    team_ids = list(team_by_id)
    items = []

    for row in db.query(Attendance).filter(
            Attendance.team_id.in_(team_ids), Attendance.status == "provisional").all():
        team = team_by_id[row.team_id]
        member = db.get(Member, row.member_id)
        items.append({
            "id": f"attendance:{row.id}", "kind": "attendance_confirmation",
            "priority": "high" if (row.flags or {}).get("messages") else "normal",
            "title": "Confirm reported hours", "summary": "Review hours before they enter settlement.",
            "order_id": order_id, "team_id": row.team_id, "stage": team.stage,
            "status": row.status, "source": row.source, "day": row.day,
            "evidence": {"member_id": row.member_id,
                         "member_name": member.name if member else None,
                         "hours_hundredths": row.hours,
                         "flags": (row.flags or {}).get("messages", [])},
            "actions": [
                {"id": "approve", "label": "Approve", "method": "PATCH",
                 "path": f"/api/attendance/{row.id}", "body": {"data": {"status": "approved"}}},
                {"id": "reject", "label": "Reject", "method": "PATCH",
                 "path": f"/api/attendance/{row.id}", "body": {"data": {"status": "rejected"}}},
            ],
        })

    for row in db.query(TeamEntry).filter(
            TeamEntry.team_id.in_(team_ids), TeamEntry.status == "provisional").all():
        team = team_by_id[row.team_id]
        member = db.get(Member, row.reported_by)
        items.append({
            "id": f"team_entry:{row.id}", "kind": "team_count_confirmation",
            "priority": "high" if (row.flags or {}).get("messages") else "normal",
            "title": "Confirm team count", "summary": "Review the reported pieces for this stage.",
            "order_id": order_id, "team_id": row.team_id, "stage": team.stage,
            "status": row.status, "source": row.source, "day": row.day,
            "evidence": {"qty": row.qty, "reported_by": row.reported_by,
                         "member_id": row.reported_by,
                         "member_name": member.name if member else None,
                         "photo_url": row.photo_url, "flags": (row.flags or {}).get("messages", [])},
            "actions": [
                {"id": "approve", "label": "Approve", "method": "PATCH",
                 "path": f"/api/team-entries/{row.id}", "body": {"data": {"status": "approved"}}},
                {"id": "reject", "label": "Reject", "method": "PATCH",
                 "path": f"/api/team-entries/{row.id}", "body": {"data": {"status": "rejected"}}},
            ],
        })

    for proposal in db.query(Proposal).filter_by(status="proposed").all():
        proposal_data = proposal.options or {}
        if proposal.type != "recovery" or proposal_data.get("order_id") != order_id:
            continue
        options = proposal_data.get("options", {})
        actions = [{
            "id": f"approve:{name}", "label": f"Approve {name.replace('_', ' ')}",
            "method": "POST", "path": f"/api/proposals/{proposal.id}/approve",
            "body": {"data": {"chosen": name}},
        } for name in options]
        actions.append({"id": "reject", "label": "Reject proposal", "method": "POST",
                        "path": f"/api/proposals/{proposal.id}/reject",
                        "body": {"data": {}}})
        items.append({
            "id": f"proposal:{proposal.id}", "kind": "recovery_proposal",
            "priority": "urgent", "title": "Recovery decision needed",
            "summary": "Choose a proposed action; approval updates the team.",
            "order_id": order_id, "team_id": proposal_data.get("team_id"),
            "status": proposal.status, "source": proposal.agent,
            "evidence": {"stage": proposal_data.get("stage"),
                         "shortfall": proposal_data.get("current_shortfall"),
                         "options": options,
                         "recommended": proposal_data.get("recommended"),
                         "buyer_message_draft": proposal_data.get("buyer_message_draft")},
            "actions": actions,
        })

    for check in db.query(QualityCheck).filter(
            QualityCheck.team_id.in_(team_ids), QualityCheck.defects > 0).all():
        team = team_by_id[check.team_id]
        items.append({
            "id": f"quality_check:{check.id}", "kind": "quality_flag",
            "priority": "high", "title": "Quality check found defects",
            "summary": "Review the sample and defect evidence.",
            "order_id": order_id, "team_id": check.team_id, "stage": team.stage,
            "status": "review", "source": "quality_check", "day": check.day,
            "evidence": {"sample_size": check.sample_size, "defects": check.defects,
                         "defect_tag": check.defect_tag, "cause_code": check.cause_code,
                         "photo_url": check.photo_url},
            "actions": [],
        })

    order_member_ids = {row.member_id for row in db.query(TeamMember).join(
        Team, TeamMember.team_id == Team.id).filter(Team.order_id == order_id).all()}
    pending_callbacks = db.query(CallLog).filter(
        CallLog.outcome == "callback_requested",
        CallLog.member_id.in_(order_member_ids or {"__no_order_members__"}),
    ).order_by(CallLog.ts.asc()).all()
    for callback in pending_callbacks:
        member = db.get(Member, callback.member_id) if callback.member_id else None
        items.append({
            "id": f"callback:{callback.id}", "kind": "callback_request",
            "priority": "high", "title": "Call member back",
            "summary": "A member asked the leader to call them.",
            "order_id": order_id, "team_id": None,
            "status": callback.outcome, "source": "voice_agent",
            "evidence": {"member_id": callback.member_id,
                         "member_name": member.name if member else None,
                         "requested_at": callback.ts.isoformat() + "Z"},
            "actions": [{
                "id": "complete_callback", "label": "Mark callback completed",
                "method": "POST",
                "path": f"/api/calls/{callback.id}/callback-complete?order_id={order_id}",
                "body": {"data": {}},
            }],
        })

    priority_rank = {"urgent": 0, "high": 1, "normal": 2}
    items.sort(key=lambda item: (priority_rank[item["priority"]], item["kind"], item["id"]))
    return {"order_id": order_id, "current_day": order.current_day,
            "items": items[:limit], "total_count": len(items),
            "has_more": len(items) > limit, "stub": False}


@router.get("/orders/{order_id}/risk")
def risk(order_id: str, db: Session = Depends(get_db),
         identity: dict = Depends(require_identity)):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    rows = []
    for team in db.query(Team).filter_by(order_id=order_id).all():
        context = load_team_risk_context(db, order_id, team.id)
        if not context:
            continue
        rows.append({"team_id": team.id, "stage": team.stage,
            "stage_qty": context["stage"].qty, "target": context["target"],
            "actual": context["actual"], "reject_rate_source": context["reject_rate_source"],
            **context["risk"]})
    return {"order_id": order_id, "current_day": order.current_day,
            "teams": rows, "stub": False}


@router.post("/proposals/{proposal_id}/reject")
def reject_proposal(proposal_id: str, payload: GenericPayload | None = None,
                    db: Session = Depends(get_db),
                    identity: dict = Depends(require_roles("leader"))):
    proposal = db.get(Proposal, proposal_id)
    if not proposal or proposal.status != "proposed":
        raise HTTPException(404, detail="Pending recovery proposal not found")
    order_id = (proposal.options or {}).get("order_id")
    proposal.status = "rejected"
    reason = payload.data.get("reason") if payload else None
    db.add(Event(type="proposal_rejected", order_id=order_id,
                 payload={"proposal_id": proposal_id, "reason": reason}))
    append_ledger(db, "proposal_rejected", {"proposal_id": proposal_id,
        "order_id": order_id, "reason": reason})
    db.commit()
    return {"id": proposal_id, "status": proposal.status, "reason": reason, "stub": False}


@router.post("/proposals/{proposal_id}/approve")
def approve_proposal(proposal_id: str, payload: GenericPayload, db: Session = Depends(get_db),
                     identity: dict = Depends(require_roles("leader"))):
    proposal = db.get(Proposal, proposal_id)
    if not proposal or proposal.status != "proposed":
        raise HTTPException(404, detail="Pending recovery proposal not found")
    order_id = proposal.options.get("order_id")
    order = db.get(Order, order_id) if order_id else None
    if not order:
        raise HTTPException(422, detail="Recovery proposal has no valid order_id")
    chosen = payload.data.get("chosen")
    if chosen not in proposal.options.get("options", {}):
        raise HTTPException(422, detail="chosen must identify one of the proposed options")
    option = proposal.options["options"][chosen]
    approval_id = str(uuid4())
    affected = []
    if option.get("type") == "lend_helpers":
        team = db.get(Team, option.get("team_id"))
        if not team:
            raise HTTPException(422, detail="Recovery team was not found")
        existing_rows = {row.member_id: row for row in db.query(TeamMember).filter_by(team_id=team.id).all()}
        for member_id in option.get("helpers", []):
            has_skill = db.query(MemberSkill).filter_by(member_id=member_id, stage=team.stage).first()
            if not has_skill:
                raise HTTPException(422, detail=f"Helper {member_id} does not have the required stage skill")
            existing = existing_rows.get(member_id)
            if existing:
                existing.from_day = order.current_day + 1
                existing.to_day = order.deadline_day
                existing.is_helper = True
            else:
                db.add(TeamMember(member_id=member_id, team_id=team.id, role="member",
                    from_day=order.current_day + 1, to_day=order.deadline_day, is_helper=True))
            affected.append(member_id)
    elif option.get("type") == "extend_deadline":
        extra_days = option.get("extra_days", 0)
        if not isinstance(extra_days, int) or extra_days < 1:
            raise HTTPException(422, detail="extend_deadline requires positive extra_days")
        order.deadline_day += extra_days
        for stage in db.query(Stage).filter_by(order_id=order_id).all():
            stage.end_day += extra_days
    elif option.get("type") == "add_hours":
        # Record the approved schedule adjustment for downstream consumers.
        option["approved"] = True
    else:
        raise HTTPException(422, detail="Unsupported recovery action")
    proposal.chosen = chosen
    proposal.status = "approved"
    proposal.approval_id = approval_id
    event = Event(type="proposal_approved", order_id=order_id,
                  payload={"proposal_id": proposal_id, "approval_id": approval_id,
                           "chosen": chosen, "helpers_added": affected})
    db.add(event)
    append_ledger(db, "proposal_approved", {"proposal_id": proposal_id,
        "approval_id": approval_id, "order_id": order_id, "chosen": chosen,
        "helpers_added": affected})
    db.commit()
    return {"id": proposal_id, "status": "approved", "chosen": chosen,
            "approval_id": approval_id, "helpers_added": affected, "stub": False}


@router.get("/members/{member_id}/statement")
def statement(member_id: str, db: Session = Depends(get_db),
              identity: dict = Depends(require_identity)):
    if identity.get("role") in {"member", "team_lead"} and identity.get("sub") != member_id:
        raise HTTPException(403, detail="A member can only read her own statement")
    if identity.get("role") not in {"member", "team_lead", "leader"}:
        raise HTTPException(403, detail="This role cannot read wage statements")
    db.add(AccessLog(who=identity.get("sub", "unknown"), what=f"statement:{member_id}", when=datetime.utcnow()))
    rows = db.query(Payout).filter_by(member_id=member_id).order_by(Payout.wage_run).all()
    if not rows:
        db.commit()
        raise HTTPException(404, detail="No settlement statement exists for this member")
    db.commit()
    return {"member_id": member_id, "statements": [{"payout_id": row.id,
        "wage_run": row.wage_run, "gross": row.gross, "retention": row.retention,
        "liability": row.liability, "net": row.net, "surplus_share": row.surplus_share,
        "status": row.status}
        for row in rows], "stub": False}


@router.post("/members/{member_id}/statement/ack")
def statement_ack(member_id: str, payload: GenericPayload, db: Session = Depends(get_db),
                  identity: dict = Depends(require_identity)):
    if identity.get("role") in {"member", "team_lead"} and identity.get("sub") != member_id:
        raise HTTPException(403, detail="A member can only acknowledge her own statement")
    if identity.get("role") not in {"member", "team_lead", "leader"}:
        raise HTTPException(403, detail="This role cannot acknowledge payout lines")
    payout_id = payload.data.get("payout_id")
    payout = db.get(Payout, payout_id) if payout_id else db.query(Payout).filter_by(member_id=member_id).order_by(Payout.wage_run.desc()).first()
    if not payout or payout.member_id != member_id:
        raise HTTPException(404, detail="Payout line not found for this member")
    acknowledgement = payload.data.get("acknowledgement")
    if acknowledgement not in {"correct", "something_wrong"}:
        raise HTTPException(422, detail="acknowledgement must be correct or something_wrong")
    if acknowledgement == "something_wrong":
        order_id = payout.wage_run.split("-week-", 1)[0] if "-week-" in payout.wage_run else None
        dispute = Dispute(id=str(uuid4()), member_id=member_id, order_id=order_id, payout_line_id=payout.id,
                          voice_note=payload.data.get("note", ""), status="open")
        db.add(dispute)
        payout.status = "paused_dispute"
        db.add(Event(type="dispute_opened", payload={"dispute_id": dispute.id,
            "payout_id": payout.id, "member_id": member_id}))
        result_status = "disputed"
    else:
        if payout.status == "draft":
            payout.status = "acknowledged"
        result_status = payout.status
    _log_payload = {"member_id": member_id, "payout_id": payout.id,
                    "acknowledgement": acknowledgement}
    append_ledger(db, "statement_acknowledged", _log_payload)
    db.commit()
    return {"member_id": member_id, "payout_id": payout.id,
            "acknowledgement": acknowledgement, "status": result_status, "stub": False}


@router.post("/disputes")
def dispute(payload: GenericPayload, db: Session = Depends(get_db),
            identity: dict = Depends(require_identity)):
    payout_id = payload.data.get("payout_line_id")
    payout = db.get(Payout, payout_id) if payout_id else None
    if payout_id and not payout:
        raise HTTPException(404, detail="Payout line not found")
    dispute_id = str(uuid4())
    member_id = payload.data.get("member_id") or (payout.member_id if payout else None)
    if identity.get("role") in {"member", "team_lead"} and identity.get("sub") != member_id:
        raise HTTPException(403, detail="A member can only dispute her own payout")
    if identity.get("role") not in {"member", "team_lead", "leader"}:
        raise HTTPException(403, detail="This role cannot open payout disputes")
    order_id = (payout.wage_run.split("-week-", 1)[0] if payout and "-week-" in payout.wage_run
                else payload.data.get("order_id"))
    row = Dispute(id=dispute_id, member_id=member_id, order_id=order_id, payout_line_id=payout_id,
                  voice_note=payload.data.get("voice_note", ""), status="open")
    db.add(row)
    if payout:
        payout.status = "paused_dispute"
    db.add(Event(type="dispute_opened", payload={"dispute_id": dispute_id,
        "payout_line_id": payout_id, "member_id": member_id}))
    append_ledger(db, "dispute_opened", {"dispute_id": dispute_id,
        "payout_line_id": payout_id, "member_id": member_id})
    db.commit()
    return {"id": dispute_id, "status": "open", "payout_line_id": payout_id,
            "member_id": member_id, "stub": False}


@router.get("/disputes")
def list_disputes(order_id: str, status: str | None = None, include_test: bool = False,
                  db: Session = Depends(get_db),
                  identity: dict = Depends(require_roles("leader"))):
    if not db.get(Order, order_id):
        raise HTTPException(404, detail="Order not found")
    query = db.query(Dispute).filter_by(order_id=order_id)
    if status in {"open", "resolved"}:
        query = query.filter_by(status=status)
    rows = query.order_by(Dispute.id.desc()).all()
    disputes = []
    test_records_hidden = 0
    for row in rows:
        member = db.get(Member, row.member_id) if row.member_id else None
        member_name = member.name if member else None
        member_id = (row.member_id or "").lower()
        name = (member_name or "").lower()
        is_test_record = (member_id.startswith(("lyzr-staging-", "lyzr-eval-"))
                          or "lyzr integration test" in name
                          or "lyzr earnings evaluation" in name)
        if is_test_record and not include_test:
            test_records_hidden += 1
            continue
        disputes.append({"id": row.id, "order_id": row.order_id,
            "member_id": row.member_id, "member_name": member_name,
            "payout_line_id": row.payout_line_id, "description": row.voice_note,
            "status": row.status, "test_record": is_test_record})
    return {"disputes": disputes, "count": len(disputes),
            "test_records_hidden": test_records_hidden, "stub": False}


@router.post("/disputes/{dispute_id}/resolve")
def resolve_dispute(dispute_id: str, db: Session = Depends(get_db),
                    identity: dict = Depends(require_roles("leader"))):
    row = db.get(Dispute, dispute_id)
    if not row:
        raise HTTPException(404, detail="Dispute not found")
    if row.status != "open":
        raise HTTPException(409, detail="This dispute is already resolved")
    row.status = "resolved"
    db.add(Event(type="dispute_resolved", order_id=row.order_id,
        payload={"dispute_id": row.id, "member_id": row.member_id,
                 "payout_line_id": row.payout_line_id, "actor": identity.get("sub")}))
    append_ledger(db, "dispute_resolved", {"dispute_id": row.id, "order_id": row.order_id,
        "member_id": row.member_id, "payout_line_id": row.payout_line_id,
        "actor": identity.get("sub")})
    db.commit()
    return {"id": row.id, "status": row.status,
        "payout_review_required": bool(row.payout_line_id), "stub": False}


@router.post("/orders/{order_id}/settlement/draft")
def settlement_draft(order_id: str, payload: GenericPayload | None = None,
                     db: Session = Depends(get_db),
                     identity: dict = Depends(require_roles("leader"))):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    rules = db.get(Rule, order_id)
    if not rules or not rules.locked_at:
        raise HTTPException(409, detail="Lock order rules before drafting settlement")
    wage_run = f"{order_id}-week-{max(1, (order.current_day + 6) // 7)}"
    prior = db.query(Payout).filter(Payout.wage_run == wage_run).all()
    if prior:
        return {"order_id": order_id, "wage_run": wage_run,
            "stage_pools": db.query(Event).filter_by(order_id=order_id, type="wage_run").order_by(Event.id.desc()).first().payload.get("stage_pools", {}),
            "payouts": [{"id": p.id, "member_id": p.member_id, "gross": p.gross,
                "retention": p.retention, "liability": p.liability, "net": p.net,
                "surplus_share": p.surplus_share, "status": p.status} for p in prior],
            "status": "draft", "stub": False}
    stages = db.query(Stage).filter_by(order_id=order_id).all()
    member_totals: dict[str, dict[str, int]] = {}
    stage_pools = {}
    unallocated_pools = {}
    for stage in stages:
        team = db.query(Team).filter_by(order_id=order_id, stage=stage.stage).first()
        if not team:
            continue
        pieces = sum(row.qty for row in db.query(TeamEntry).filter_by(team_id=team.id, status="approved").all())
        pool = pieces * stage.piece_rate
        stage_pools[stage.stage] = pool
        attendance = db.query(Attendance).filter_by(team_id=team.id, status="approved").all()
        hours_by_member = {}
        for row in attendance:
            hours_by_member[row.member_id] = hours_by_member.get(row.member_id, 0) + row.hours
        split = split_stage_pool(pool, hours_by_member, rules.data.get("retention_pct", 5))
        allocated = sum(row["gross"] for row in split.values())
        if allocated < pool:
            unallocated_pools[stage.stage] = pool - allocated
        for member_id, amounts in split.items():
            bucket = member_totals.setdefault(member_id, {"gross": 0, "retention": 0,
                                                           "liability": 0, "net": 0})
            for key, amount in amounts.items():
                bucket[key] += amount
    surplus_total = None
    if payload and "revenue_received" in payload.data:
        revenue_received = payload.data["revenue_received"]
        if isinstance(revenue_received, bool) or not isinstance(revenue_received, int) or revenue_received < 0:
            raise HTTPException(422, detail="revenue_received must be a non-negative whole-rupee integer")
        materials_actual = payload.data.get("materials_actual", order.materials_unit * order.qty)
        if isinstance(materials_actual, bool) or not isinstance(materials_actual, int) or materials_actual < 0:
            raise HTTPException(422, detail="materials_actual must be a non-negative whole-rupee integer")
        wages_actual = sum(stage_pools.values())
        overhead = (materials_actual + wages_actual + 10) // 20
        surplus_total = revenue_received - materials_actual - wages_actual - overhead
        rule = rules.data.get("surplus_rule", "proportional_to_hours")
        if rule == "equal":
            weights = {member: 1 for member in member_totals}
        elif rule == "proportional_to_wages":
            weights = {member: row["gross"] for member, row in member_totals.items()}
        else:
            weights = {}
            for member_id in member_totals:
                rows = db.query(Attendance).filter_by(member_id=member_id, status="approved").all()
                weights[member_id] = sum(row.hours for row in rows)
        surplus_split = apportion(max(0, surplus_total), weights)
        for member_id, amount in surplus_split.items():
            member_totals[member_id]["surplus_share"] = amount
    for member_id, amounts in member_totals.items():
        db.add(Payout(id=str(uuid4()), member_id=member_id, wage_run=wage_run,
            gross=amounts["gross"], retention=amounts["retention"],
            liability=amounts["liability"], net=amounts["net"],
            surplus_share=amounts.get("surplus_share", 0), status="draft"))
    db.add(Event(type="wage_run", order_id=order_id,
        payload={"wage_run": wage_run, "stage_pools": stage_pools,
                 "unallocated_stage_pools": unallocated_pools,
                 "payout_count": len(member_totals), "surplus_total": surplus_total}))
    append_ledger(db, "wage_run", {"order_id": order_id, "wage_run": wage_run,
                                    "stage_pools": stage_pools, "surplus_total": surplus_total})
    db.commit()
    payouts = db.query(Payout).filter_by(wage_run=wage_run).all()
    return {"order_id": order_id, "wage_run": wage_run, "stage_pools": stage_pools,
        "unallocated_stage_pools": unallocated_pools,
        "surplus_total": surplus_total,
        "payouts": [{"id": p.id, "member_id": p.member_id, "gross": p.gross,
            "retention": p.retention, "liability": p.liability, "net": p.net,
            "surplus_share": p.surplus_share,
            "status": p.status} for p in payouts], "status": "draft", "stub": False}


@router.post("/orders/{order_id}/settlement/approve")
def settlement_approve(order_id: str, payload: GenericPayload, db: Session = Depends(get_db),
                       identity: dict = Depends(require_roles("leader"))):
    vote = db.get(Vote, payload.data.get("vote_id"))
    if not vote or vote.order_id != order_id or vote.type != "payout_approval" or not vote.passed:
        raise HTTPException(409, detail="A passed payout_approval vote for this order is required")
    wage_run = payload.data.get("wage_run")
    if not wage_run:
        wage_run = f"{order_id}-week-{max(1, (db.get(Order, order_id).current_day + 6) // 7)}"
    payouts = db.query(Payout).filter_by(wage_run=wage_run).all()
    if not payouts:
        raise HTTPException(404, detail="Settlement wage run not found")
    for payout in payouts:
        if payout.status != "paused_dispute":
            payout.status = "approved"
    append_ledger(db, "payout_approved", {"order_id": order_id,
        "wage_run": wage_run, "vote_id": vote.id,
        "approved_lines": [p.id for p in payouts if p.status == "approved"],
        "paused_lines": [p.id for p in payouts if p.status == "paused_dispute"]})
    db.add(Event(type="payout_approved", order_id=order_id,
        payload={"wage_run": wage_run, "vote_id": vote.id}))
    db.commit()
    return {"order_id": order_id, "wage_run": wage_run,
        "status": "approved", "approved_lines": sum(p.status == "approved" for p in payouts),
        "paused_lines": sum(p.status == "paused_dispute" for p in payouts), "stub": False}


@router.post("/payouts/{payout_id}/receipt")
def payout_receipt(payout_id: str, db: Session = Depends(get_db),
                   identity: dict = Depends(require_identity)):
    payout = db.get(Payout, payout_id)
    if not payout:
        raise HTTPException(404, detail="Payout line not found")
    if identity.get("role") == "member" and identity.get("sub") != payout.member_id:
        raise HTTPException(403, detail="A member can only confirm her own receipt")
    if identity.get("role") not in {"leader", "member"}:
        raise HTTPException(403, detail="This role cannot confirm payout receipt")
    if payout.status not in {"payment_initiated", "approved"}:
        raise HTTPException(409, detail="Only an approved, undisputed payout can be marked received")
    payout.status = "paid_confirmed"
    append_ledger(db, "receipt_confirmed", {"payout_id": payout.id,
        "member_id": payout.member_id, "net": payout.net})
    db.add(Event(type="receipt_confirmed", payload={"payout_id": payout.id,
        "member_id": payout.member_id}))
    db.commit()
    return {"payout_id": payout_id, "status": payout.status, "stub": False}


@router.get("/orders/{order_id}/payouts")
def order_payout_tracking(order_id: str, db: Session = Depends(get_db),
        identity: dict = Depends(require_roles("leader"))):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    prefix = f"{order_id}-week-%"
    payouts = (db.query(Payout).filter(Payout.wage_run.like(prefix))
        .order_by(Payout.wage_run.desc(), Payout.member_id).all())
    members = {m.id: m for m in db.query(Member).filter(
        Member.id.in_([p.member_id for p in payouts])).all()} if payouts else {}
    rows = [{"id": p.id, "member_id": p.member_id,
        "member_name": members[p.member_id].name if p.member_id in members else p.member_id,
        "wage_run": p.wage_run, "gross": p.gross, "retention": p.retention,
        "liability": p.liability, "net": p.net, "surplus_share": p.surplus_share,
        "amount_due": p.net + p.surplus_share, "status": p.status} for p in payouts]
    totals = {"awaiting_approval": 0, "ready_to_pay": 0, "transfer_in_progress": 0,
              "paid": 0, "on_hold": 0, "unpaid": 0}
    for p in payouts:
        amount = p.net + p.surplus_share
        if p.status in {"draft", "acknowledged"}: totals["awaiting_approval"] += amount
        elif p.status == "approved": totals["ready_to_pay"] += amount
        elif p.status == "payment_initiated": totals["transfer_in_progress"] += amount
        elif p.status == "paid_confirmed": totals["paid"] += amount
        elif p.status == "paused_dispute": totals["on_hold"] += amount
        if p.status != "paid_confirmed": totals["unpaid"] += amount
    return {"order_id": order_id, "payouts": rows, "totals": totals,
            "note": "Tracking only. Make transfers through your chosen payment provider; mark paid only after completion.",
            "stub": False}


@router.post("/payouts/{payout_id}/payment-status")
def update_payout_payment_status(payout_id: str, payload: GenericPayload,
        db: Session = Depends(get_db), identity: dict = Depends(require_roles("leader"))):
    payout = db.get(Payout, payout_id)
    if not payout:
        raise HTTPException(404, detail="Payout line not found")
    next_status = payload.data.get("status")
    allowed = {"approved": "payment_initiated", "payment_initiated": "paid_confirmed"}
    if next_status != allowed.get(payout.status):
        raise HTTPException(409, detail="Payment status must move from approved to payment initiated, then to paid after the transfer completes")
    previous = payout.status
    payout.status = next_status
    action = "worker_payment_transfer_started" if next_status == "payment_initiated" else "worker_payment_marked_paid"
    details = {"payout_id": payout.id, "member_id": payout.member_id,
        "wage_run": payout.wage_run, "previous_status": previous,
        "status": next_status, "amount": payout.net + payout.surplus_share,
        "actor": identity.get("sub")}
    append_ledger(db, action, details)
    db.add(Event(type=action, order_id=payout.wage_run.rsplit("-week-", 1)[0], payload=details))
    db.commit()
    return {"payout_id": payout.id, "status": payout.status, "stub": False}


@router.get("/calls")
def calls(limit: int = 100, db: Session = Depends(get_db),
          identity: dict = Depends(require_roles("leader"))):
    """Return persisted voice events; each row is an event, not a full recording."""
    if not 1 <= limit <= 200:
        raise HTTPException(422, detail="limit must be between 1 and 200")
    rows = db.query(CallLog).order_by(CallLog.ts.desc(), CallLog.id.desc()).limit(limit).all()
    members = {m.id: m for m in db.query(Member).filter(
        Member.id.in_([r.member_id for r in rows if r.member_id])).all()}
    return {"calls": [{
        "id": row.id, "member_id": row.member_id,
        "member_name": members[row.member_id].name if row.member_id in members else None,
        "ts": row.ts.isoformat() + "Z", "language": row.language,
        "steps_taken": row.steps_taken or [], "transcript_ref": row.transcript_ref,
        "outcome": row.outcome,
    } for row in rows], "count": len(rows), "stub": False}


@router.post("/calls/{call_id}/callback-complete")
def complete_voice_callback(call_id: str, order_id: str, db: Session = Depends(get_db),
                             identity: dict = Depends(require_roles("leader"))):
    """Mark a queued voice callback as completed by the leader."""
    callback = db.get(CallLog, call_id)
    if not callback or callback.outcome != "callback_requested":
        raise HTTPException(404, detail="Pending callback request not found")
    membership = db.query(TeamMember).join(
        Team, TeamMember.team_id == Team.id
    ).filter(TeamMember.member_id == callback.member_id,
             Team.order_id == order_id).first()
    if not membership:
        raise HTTPException(404, detail="Callback request not found for this order")
    callback.outcome = "callback_completed"
    db.add(Event(type="callback_completed", order_id=order_id,
                 payload={"call_log_id": callback.id, "member_id": callback.member_id}))
    append_ledger(db, "callback_completed", {
        "call_log_id": callback.id, "member_id": callback.member_id, "order_id": order_id})
    db.commit()
    return {"id": callback.id, "status": callback.outcome, "stub": False}


@router.get("/quality-checks")
def list_quality_checks(order_id: str | None = None, limit: int = 100,
                        db: Session = Depends(get_db),
                        identity: dict = Depends(require_roles("leader"))):
    if not 1 <= limit <= 200:
        raise HTTPException(422, detail="limit must be between 1 and 200")
    query = db.query(QualityCheck).join(Team, QualityCheck.team_id == Team.id)
    if order_id:
        if not db.get(Order, order_id):
            raise HTTPException(404, detail="Order not found")
        query = query.filter(Team.order_id == order_id)
    rows = query.order_by(QualityCheck.day.desc(), QualityCheck.id.desc()).limit(limit).all()
    teams = {t.id: t for t in db.query(Team).filter(Team.id.in_([r.team_id for r in rows])).all()}
    return {"checks": [{"id": r.id, "team_id": r.team_id,
        "stage": teams[r.team_id].stage if r.team_id in teams else None,
        "order_id": teams[r.team_id].order_id if r.team_id in teams else None,
        "day": r.day, "sample_size": r.sample_size, "defects": r.defects,
        "defect_tag": r.defect_tag, "cause_code": r.cause_code,
        "photo_url": r.photo_url, "first_article": r.first_article,
        "decided_by": r.decided_by} for r in rows], "count": len(rows), "stub": False}


@router.get("/agent-traces")
def agent_traces(order_id: str, limit: int = 50, db: Session = Depends(get_db),
                 identity: dict = Depends(require_roles("leader"))):
    if not 1 <= limit <= 200:
        raise HTTPException(422, detail="limit must be between 1 and 200")
    if not db.get(Order, order_id):
        raise HTTPException(404, detail="Order not found")
    rows = db.query(AgentTrace).filter(AgentTrace.agent == "recovery_agent").order_by(
        AgentTrace.id.desc()).limit(500).all()
    rows = [r for r in rows if (r.inputs or {}).get("order_id") == order_id][:limit]
    return {"traces": [{"id": r.id, "agent": r.agent, "inputs": r.inputs,
        "tool_calls": r.tool_calls, "output": r.output,
        "validator_result": r.validator_result} for r in rows],
        "count": len(rows), "stub": False}


@router.get("/orders/{order_id}/report")
def report(order_id: str, format: str = "xlsx", db: Session = Depends(get_db),
           identity: dict = Depends(require_roles("leader"))):
    """Download a report from an already-recorded settlement; never create a wage run on GET."""
    if format not in {"xlsx", "pdf"}:
        raise HTTPException(422, detail="format must be xlsx or pdf")
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, detail="Order not found")
    wage_run = f"{order_id}-week-{max(1, (order.current_day + 6) // 7)}"
    payouts = db.query(Payout).filter_by(wage_run=wage_run).all()
    if not payouts:
        raise HTTPException(409, detail="Draft a settlement before downloading its report")
    wage_event = db.query(Event).filter_by(order_id=order_id, type="wage_run").order_by(Event.id.desc()).first()
    event_data = wage_event.payload if wage_event else {}
    stage_pools = event_data.get("stage_pools")
    if not isinstance(stage_pools, dict):
        raise HTTPException(409, detail="Settlement data is incomplete; draft the settlement again")

    # Older wage-run events omitted unallocated pools. Reconstruct those exact
    # residuals from approved production and attendance, using the same allocator.
    unallocated = event_data.get("unallocated_stage_pools")
    if not isinstance(unallocated, dict):
        unallocated = {}
    rules = db.get(Rule, order_id)
    retention_pct = (rules.data if rules else {}).get("retention_pct", 5)
    for stage in db.query(Stage).filter_by(order_id=order_id).all():
        team = db.query(Team).filter_by(order_id=order_id, stage=stage.stage).first()
        if not team:
            continue
        pool = int(stage_pools.get(stage.stage, 0))
        hours_by_member: dict[str, int] = {}
        for row in db.query(Attendance).filter_by(team_id=team.id, status="approved").all():
            hours_by_member[row.member_id] = hours_by_member.get(row.member_id, 0) + row.hours
        allocated = sum(item["gross"] for item in split_stage_pool(pool, hours_by_member, retention_pct).values())
        if pool > allocated:
            unallocated[stage.stage] = pool - allocated

    try:
        from exports.backend_report import (build_backend_pdf, build_backend_xlsx,
                                            validate_backend_report)
        costing = compute_costing(qty=order.qty, materials_unit=order.materials_unit)
        member_ids = [row.member_id for row in payouts]
        member_names = {m.id: m.name for m in db.query(Member).filter(Member.id.in_(member_ids)).all()}
        ledger = verify_ledger(db=db, identity=identity)
        call_data = calls(limit=200, db=db, identity=identity)
        snapshot = {
            "meta": {"order_id": order_id, "buyer": order.buyer, "item": order.item,
                "qty": order.qty, "wage_run": wage_run, "data_source": "backend",
                "is_sample": False,
                "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "verify_url": os.getenv("SAKHI_PUBLIC_BASE_URL",
                    "https://sakhi-sutra-api.onrender.com").rstrip("/") + "/api/ledger/verify"},
            "supplied_by_leader": {"revenue_received": None, "materials_actual": None},
            "planned_costing": {k: costing.get(k) for k in
                ("materials_total", "wages_total", "overhead_total", "floor_total")},
            "stage_pools": stage_pools, "unallocated_stage_pools": unallocated,
            "surplus_total": event_data.get("surplus_total"),
            "payouts": [{"payout_id": p.id, "member_id": p.member_id,
                "member_name": member_names.get(p.member_id), "gross": p.gross,
                "retention": p.retention, "liability": p.liability, "net": p.net,
                "surplus_share": p.surplus_share, "status": p.status} for p in payouts],
            "ledger": {k: ledger.get(k) for k in
                ("ok", "first_broken_seq", "entries_checked", "last_valid_hash", "reason")},
            "calls": {"available": True, "reason": "", "rows": [
                {k: row.get(k) for k in ("id", "member_id", "ts", "language",
                    "steps_taken", "transcript_ref", "outcome")}
                for row in call_data["calls"]]},
        }
        validate_backend_report(snapshot)
        fd, path = tempfile.mkstemp(prefix="sakhi-report-", suffix=f".{format}")
        os.close(fd)
        (build_backend_xlsx if format == "xlsx" else build_backend_pdf)(snapshot, path)
    except HTTPException:
        raise
    except Exception as exc:
        if "path" in locals() and os.path.exists(path):
            os.unlink(path)
        raise HTTPException(500, detail=f"Could not build a reconciled report: {exc}") from exc

    media_type = ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                  if format == "xlsx" else "application/pdf")
    return FileResponse(path, media_type=media_type,
        filename=f"{order_id}_backend_report.{format}",
        background=BackgroundTask(os.unlink, path))


@router.get("/ledger/verify")
def verify_ledger(db: Session = Depends(get_db), identity: dict = Depends(require_roles("leader"))):
    rows = db.query(LedgerEntry).order_by(LedgerEntry.seq).all()
    expected_prev = ""
    for entry in rows:
        if entry.prev_hash != expected_prev:
            return {"ok": False, "first_broken_seq": entry.seq,
                    "reason": "previous hash does not match prior entry", "entries_checked": entry.seq - 1,
                    "last_valid_hash": expected_prev}
        calculated = ledger_hash(entry)
        # Old deployed entries used payload-only hashing. Accept them during
        # transition; every new entry uses the full canonical record hash.
        if entry.hash != calculated and entry.hash != legacy_ledger_hash(entry):
            return {"ok": False, "first_broken_seq": entry.seq,
                    "reason": "entry hash does not match its contents", "entries_checked": entry.seq - 1,
                    "last_valid_hash": expected_prev}
        expected_prev = entry.hash
    return {"ok": True, "first_broken_seq": None, "entries_checked": len(rows),
            "last_valid_hash": expected_prev}


@router.post("/admin/tamper")
def tamper(payload: GenericPayload, db: Session = Depends(get_db),
           identity: dict = Depends(require_roles("leader"))):
    seq = payload.data.get("seq", 1)
    if isinstance(seq, bool) or not isinstance(seq, int) or seq < 1:
        raise HTTPException(422, detail="data.seq must be a positive sequence number")
    entry = db.get(LedgerEntry, seq)
    if not entry:
        raise HTTPException(404, detail="Ledger entry not found")
    entry.payload = {**entry.payload, "tampered_demo": True}
    db.commit()
    return {"changed_seq": seq, "demo_only": True,
            "message": "Demo tamper applied. Ledger verification should now fail."}


@router.post("/admin/reset")
def reset(db: Session = Depends(get_db), identity: dict = Depends(require_roles("leader"))):
    return reset_seed(db)
