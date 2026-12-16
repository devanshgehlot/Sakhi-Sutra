import logging
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, WithJsonSchema
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_api_key
from app.models import (AccessLog, Attendance, CallLog, DailyTarget, Dispute, Event, Member,
                        MemberPrivacyState, Order, Payout, PrivacyRequest, Team, TeamEntry,
                        TeamMember, VoiceMessage)
from app.routers.voice_security import issue_session, read_session, read_session_claims, verify_pin

router = APIRouter(prefix="/voice", dependencies=[Depends(require_api_key)])
logger = logging.getLogger("sakhi.voice.auth")
TOPICS = {"todays_target", "team_progress", "my_hours", "my_earnings", "payout_status",
          "my_allocation", "dispute_ack", "callback_ack", "errors"}
voice_session_header = APIKeyHeader(name="X-Voice-Session", scheme_name="SakhiVoiceSession",
                                    auto_error=False,
                                    description="Signed member session returned by verify_member; required for member data and actions.")


def _hours_text(hundredths: int) -> str:
    whole, remainder = divmod(hundredths, 100)
    if remainder == 0:
        return str(whole)
    fractional = f"{remainder:02d}".rstrip("0")
    return f"{whole}.{fractional}"


def _hours_to_hundredths(hours: Decimal) -> int:
    """Convert an exact decimal-hours request to the integer storage unit."""
    scaled = hours * 100
    if scaled != scaled.to_integral_value():
        raise HTTPException(422, detail="hours must have no more than two decimal places")
    return int(scaled)


class VerifyRequest(BaseModel):
    member_id: str = Field(description="The caller's member ID.")
    pin: str = Field(min_length=4, max_length=8, pattern=r"^\d+$", description="Member PIN. Never speak or log it.")
    consent_token: str = Field(min_length=16, description="Short-lived token returned by record_voice_consent after acceptance.")


class ConsentRequest(BaseModel):
    accepted: bool = Field(description="Explicit caller choice. False ends the flow before member lookup.")
    language: str = Field(default="en", description="Consent language. Only English (en) is currently supported.")


DecimalHours = Annotated[Decimal, Field(ge=0, le=24, max_digits=4, decimal_places=2),
    WithJsonSchema({"type": "number", "minimum": 0, "maximum": 24, "multipleOf": 0.01,
                    "description": "Decimal hours, e.g. 4.5. Converted exactly to integer hundredths for storage."})]


class LogHoursRequest(BaseModel):
    member_id: str
    team_id: str
    hours: DecimalHours
    read_back_confirmed: bool
    day: int | None = Field(default=None, ge=1)


class ReportCountRequest(BaseModel):
    member_id: str
    team_id: str
    qty: int = Field(ge=0)
    read_back_confirmed: bool
    day: int | None = Field(default=None, ge=1)


class DisputeRequest(BaseModel):
    member_id: str
    note: str = Field(min_length=1, max_length=1000,
                      description="Member's explanation of the concern. Ask for a short description before opening the dispute.")


class CallbackRequest(BaseModel):
    member_id: str


class PrivacyRequestCreate(BaseModel):
    request_type: Literal["access", "correction", "withdrawal", "erasure", "grievance"]
    details: str | None = Field(default=None, max_length=500,
                                description="Optional short explanation. Do not include PINs or secrets.")


class ConsentResponse(BaseModel):
    consent_given: bool
    consent_token: str | None = Field(default=None, description="Returned only when accepted; treat as a secret.")
    expires_in_minutes: int | None = None
    message: str | None = None
    stub: bool = False


class TeamContext(BaseModel):
    team_id: str
    stage: str
    role: str
    is_helper: bool


class VerifyResponse(BaseModel):
    verified: bool
    session_token: str = Field(description="Signed member session; send as X-Voice-Session on protected voice calls.")
    expires_in_minutes: int
    member_id: str
    role: str
    team_id: str | None
    teams: list[TeamContext]
    consent_recorded: bool
    stub: bool = False


class MessageResponse(BaseModel):
    member_id: str
    topic: str
    language: str
    text: str
    ready_to_speak: bool
    stub: bool = False


class LogHoursResponse(BaseModel):
    id: str
    status: Literal["provisional"]
    hours: DecimalHours = Field(description="Submitted hours in decimal form, for example 4.5.")
    hours_hundredths: int = Field(description="Exact stored unit; 4.5 hours is 450.")
    read_back_confirmed: bool
    leader_confirmation_required: bool
    stub: bool = False


class ReportCountResponse(BaseModel):
    id: str
    status: Literal["provisional"]
    qty: int
    read_back_confirmed: bool
    leader_confirmation_required: bool
    stub: bool = False


class DisputeResponse(BaseModel):
    id: str
    member_id: str
    status: Literal["open"]
    stub: bool = False


class CallbackResponse(BaseModel):
    member_id: str
    status: Literal["callback_requested"]
    stub: bool = False


def _log(db: Session, member_id: str | None, language: str, step: str, outcome: str):
    db.add(CallLog(id=str(uuid4()), member_id=member_id, ts=datetime.utcnow(),
        language=language, steps_taken=[step], outcome=outcome))


def _append_ledger(db: Session, action: str, payload: dict):
    # Imported lazily to avoid a router import cycle during app startup.
    from app.routers.api import append_ledger
    append_ledger(db, action, payload)


def _session_member(x_voice_session: str | None = Depends(voice_session_header),
                    db: Session = Depends(get_db)) -> Member:
    member_id = read_session(x_voice_session or "")
    logger.info("voice_session_auth header_present=%s token_valid=%s",
                bool(x_voice_session), bool(member_id))
    member = db.get(Member, member_id) if member_id else None
    if not member:
        raise HTTPException(401, detail="Verify your member ID and PIN before continuing")
    privacy = db.get(MemberPrivacyState, member.id)
    if member.role == "inactive" or (privacy and privacy.status in {
            "voice_withdrawn", "withdrawal_pending", "erasure_pending", "redacted"}):
        raise HTTPException(403, detail="Member access is paused. Contact your leader to review your privacy request.")
    return member


@router.post("/consent", operation_id="record_voice_consent", response_model=ConsentResponse,
             summary="Record caller consent")
def consent(payload: ConsentRequest, db: Session = Depends(get_db)):
    """Record an explicit choice before PIN verification; no audio is recorded by this prototype."""
    language = payload.language.strip().lower()
    if language != "en":
        raise HTTPException(422, detail="Consent is currently supported in English only")
    consent_id = str(uuid4())
    row = CallLog(id=consent_id, member_id=None, ts=datetime.utcnow(), language=language,
        steps_taken=["consent_line_played", "consent_given" if payload.accepted else "consent_declined"],
        transcript_ref=None, outcome="consent_accepted" if payload.accepted else "consent_declined")
    db.add(row)
    db.commit()
    if not payload.accepted:
        return {"consent_given": False, "consent_token": None,
                "message": "Consent was declined. No member data was accessed.", "stub": False}
    return {"consent_given": True, "consent_token": issue_session("consent:" + consent_id,
                "voice_consent"), "expires_in_minutes": 30, "stub": False}


@router.post("/verify", operation_id="verify_member", response_model=VerifyResponse,
             summary="Verify member ID and PIN",
             responses={401: {"description": "Unknown member or incorrect PIN."},
                        403: {"description": "Consent token missing, invalid, expired, or already used."},
                        423: {"description": "Member PIN is locked after three failed attempts."}})
def verify(payload: VerifyRequest, db: Session = Depends(get_db)):
    claims = read_session_claims(payload.consent_token)
    if not claims or claims.get("role") != "voice_consent" or not str(claims.get("sub", "")).startswith("consent:"):
        raise HTTPException(403, detail="Give consent before verifying your member ID and PIN")
    consent_id = claims["sub"].split(":", 1)[1]
    consent_row = db.get(CallLog, consent_id)
    if not consent_row or consent_row.outcome != "consent_accepted":
        raise HTTPException(403, detail="This consent has expired or has already been used")
    member = db.get(Member, payload.member_id)
    if not member:
        _log(db, None, "en", "verify", "unknown_member")
        db.commit()
        raise HTTPException(401, detail="We could not verify those details. Please ask your leader for help.")
    privacy = db.get(MemberPrivacyState, member.id)
    if member.role == "inactive" or (privacy and privacy.status in {"erasure_pending", "redacted"}):
        raise HTTPException(403, detail="This member account is inactive or has an erasure request under review. Contact your leader.")
    if member.pin_locked:
        _log(db, member.id, member.language, "verify", "locked")
        db.commit()
        raise HTTPException(423, detail="Your PIN is locked after three failed tries. Your leader will call you.")
    if not verify_pin(payload.pin, member.pin_hash):
        member.pin_failures += 1
        if member.pin_failures >= 3:
            member.pin_locked = True
        outcome = "locked" if member.pin_locked else "failed"
        _log(db, member.id, member.language, "verify", outcome)
        db.commit()
        if member.pin_locked:
            raise HTTPException(423, detail="Your PIN is locked after three failed tries. Your leader will call you.")
        raise HTTPException(401, detail=f"PIN was not verified. Attempts remaining: {3 - member.pin_failures}.")
    member.pin_failures = 0
    if privacy and privacy.status in {"voice_withdrawn", "withdrawal_pending"}:
        privacy.status = "active"
    elif not privacy:
        privacy = MemberPrivacyState(member_id=member.id, status="active")
        db.add(privacy)
    consent_row.member_id = member.id
    consent_row.outcome = "consent_accepted_and_verified"
    member.consent_voice = True
    _log(db, member.id, member.language, "verify", "verified")
    token = issue_session(member.id, member.role)
    teams = []
    for assignment in db.query(TeamMember).filter_by(member_id=member.id).order_by(TeamMember.id).all():
        team = db.get(Team, assignment.team_id)
        order = db.get(Order, team.order_id) if team else None
        day = max(1, order.current_day) if order else 1
        if team and assignment.from_day <= day <= assignment.to_day:
            teams.append({"team_id": team.id, "stage": team.stage,
                          "role": assignment.role, "is_helper": assignment.is_helper})
    db.commit()
    return {"verified": True, "session_token": token, "expires_in_minutes": 30,
            "member_id": member.id, "role": member.role,
            "team_id": teams[0]["team_id"] if len(teams) == 1 else None,
            "teams": teams, "consent_recorded": True, "stub": False}


@router.get("/message", operation_id="get_message", response_model=MessageResponse,
            summary="Get a prepared member voice message",
            responses={401: {"description": "Missing or invalid X-Voice-Session."},
                       403: {"description": "Requested member ID does not match the authenticated member."}})
def message(member_id: str, topic: str, language: str = "en",
            member: Member = Depends(_session_member), db: Session = Depends(get_db)):
    if member_id != member.id:
        raise HTTPException(403, detail="A member can only hear her own record")
    if language != "en" or topic not in TOPICS:
        text = "Sorry, I could not find that. Your leader will call you."
        topic = "errors"
    else:
        text = _render_message(db, member, topic)
    db.add(VoiceMessage(member_id=member.id, topic=topic, language=language,
                        text=text, version=1))
    db.add(AccessLog(who=member.id, what=f"voice_message:{topic}", when=datetime.utcnow()))
    _log(db, member.id, language, "message:" + topic, "spoken")
    db.commit()
    return {"member_id": member.id, "topic": topic, "language": language,
            "text": text, "ready_to_speak": True, "stub": False}


@router.get("/privacy/data", operation_id="get_my_privacy_data",
            summary="Access your stored member data")
def get_my_privacy_data(member: Member = Depends(_session_member), db: Session = Depends(get_db)):
    """Return self-only data; secrets such as PIN hashes and session tokens are never returned."""
    assignments = db.query(TeamMember).filter_by(member_id=member.id).all()
    attendance = db.query(Attendance).filter_by(member_id=member.id).all()
    payouts = db.query(Payout).filter_by(member_id=member.id).all()
    disputes = db.query(Dispute).filter_by(member_id=member.id).all()
    calls = db.query(CallLog).filter_by(member_id=member.id).all()
    entries = db.query(TeamEntry).join(Team, TeamEntry.team_id == Team.id).filter(
        TeamEntry.reported_by == member.id).all()
    privacy = db.get(MemberPrivacyState, member.id)
    return {
        "member": {"id": member.id, "name": member.name, "language": member.language,
                   "role": member.role, "phone_number": member.phone_number,
                   "voice_consent_active": bool(member.consent_voice)},
        "team_assignments": [{"team_id": row.team_id, "role": row.role,
            "from_day": row.from_day, "to_day": row.to_day, "is_helper": row.is_helper}
            for row in assignments],
        "attendance": [{"id": row.id, "team_id": row.team_id, "day": row.day,
            "hours": _hours_text(row.hours), "status": row.status, "source": row.source}
            for row in attendance],
        "team_counts_reported": [{"id": row.id, "team_id": row.team_id, "day": row.day,
            "qty": row.qty, "status": row.status, "source": row.source}
            for row in entries],
        "payouts": [{"id": row.id, "wage_run": row.wage_run, "gross": row.gross,
            "retention": row.retention, "liability": row.liability, "net": row.net,
            "surplus_share": row.surplus_share, "status": row.status} for row in payouts],
        "disputes": [{"id": row.id, "order_id": row.order_id, "description": row.voice_note,
            "status": row.status} for row in disputes],
        "voice_activity": [{"time": row.ts.isoformat(), "language": row.language,
            "events": row.steps_taken, "outcome": row.outcome} for row in calls],
        "privacy_status": privacy.status if privacy else "active",
        "not_returned": ["PIN and PIN hash", "API keys", "consent/session tokens",
            "provider-held processing data", "shared audit-ledger contents"],
        "stub": False,
    }


@router.post("/privacy/withdraw", operation_id="withdraw_voice_consent",
             summary="Withdraw voice access consent")
def withdraw_voice_consent(member: Member = Depends(_session_member), db: Session = Depends(get_db)):
    member.consent_voice = False
    privacy = db.get(MemberPrivacyState, member.id)
    if not privacy:
        privacy = MemberPrivacyState(member_id=member.id)
        db.add(privacy)
    privacy.status = "voice_withdrawn"
    _append_ledger(db, "member_voice_consent_withdrawn", {"member_id": member.id})
    db.add(Event(type="member_voice_consent_withdrawn",
        payload={"member_id": member.id, "source": "member_self_service"}))
    db.commit()
    return {"member_id": member.id, "voice_consent_active": False,
            "privacy_status": "voice_withdrawn", "message": "Voice access is paused. You may give consent again when you next verify, or ask your leader for help.", "stub": False}


@router.post("/privacy/requests", operation_id="submit_privacy_request",
             summary="Submit a privacy or data-rights request")
def submit_privacy_request(payload: PrivacyRequestCreate,
                           member: Member = Depends(_session_member),
                           db: Session = Depends(get_db)):
    existing = db.query(PrivacyRequest).filter_by(member_id=member.id,
        request_type=payload.request_type, status="open").first()
    if existing:
        return {"id": existing.id, "request_type": existing.request_type,
                "status": existing.status, "stub": False}
    row = PrivacyRequest(id=str(uuid4()), member_id=member.id,
        request_type=payload.request_type, details=(payload.details or "").strip() or None)
    db.add(row)
    if payload.request_type in {"withdrawal", "erasure"}:
        member.consent_voice = False
        privacy = db.get(MemberPrivacyState, member.id)
        if not privacy:
            privacy = MemberPrivacyState(member_id=member.id)
            db.add(privacy)
        privacy.status = "withdrawal_pending" if payload.request_type == "withdrawal" else "erasure_pending"
    _append_ledger(db, "member_privacy_request_submitted", {
        "request_id": row.id, "member_id": member.id, "request_type": row.request_type})
    db.add(Event(type="member_privacy_request_submitted",
        payload={"request_id": row.id, "member_id": member.id,
                 "request_type": row.request_type}))
    db.commit()
    return {"id": row.id, "request_type": row.request_type, "status": row.status,
            "privacy_status": (db.get(MemberPrivacyState, member.id).status
                               if db.get(MemberPrivacyState, member.id) else "active"), "stub": False}


def _render_message(db: Session, member: Member, topic: str) -> str:
    if topic == "my_allocation":
        assignments = db.query(TeamMember).filter_by(member_id=member.id).order_by(
            TeamMember.from_day, TeamMember.id).all()
        if not assignments:
            return "You do not have a team assignment recorded yet. Please contact your leader."
        descriptions = []
        for assignment in assignments:
            assigned_team = db.get(Team, assignment.team_id)
            assigned_order = db.get(Order, assigned_team.order_id) if assigned_team else None
            if not assigned_team:
                continue
            assignment_type = "helper" if assignment.is_helper else assignment.role.replace("_", " ")
            order_label = (f" for {assigned_order.item} with {assigned_order.buyer}"
                           if assigned_order else "")
            descriptions.append(
                f"You are assigned to the {assigned_team.stage} team{order_label} as {assignment_type}, "
                f"from day {assignment.from_day} through day {assignment.to_day}.")
        return " ".join(descriptions) if descriptions else "Your team assignment is not available. Please contact your leader."
    team_row = db.query(TeamMember).filter_by(member_id=member.id).order_by(TeamMember.id).first()
    team = db.get(Team, team_row.team_id) if team_row else None
    order = db.get(Order, team.order_id) if team else None
    if topic == "todays_target":
        if not team or not order:
            return "Your team target is not available yet. Your leader can help you."
        target = db.query(DailyTarget).filter_by(
            team_id=team.id, day=max(1, order.current_day)).first()
        if not target:
            return "Your team target is not available yet. Your leader can help you."
        return (f"Today your {team.stage} team's target is {target.total_target} pieces. "
                f"This includes {target.carry_over} pieces carried over from yesterday.")
    if topic == "team_progress":
        if not team or not order:
            return "Your team progress is not available yet. Your leader can help you."
        done = sum(row.qty for row in db.query(TeamEntry).filter_by(team_id=team.id, status="approved").all())
        return f"Your {team.stage} team has finished {done} of {order.qty} pieces."
    if topic == "my_hours":
        rows = db.query(Attendance).filter_by(member_id=member.id, status="approved").all()
        pending = db.query(Attendance).filter_by(member_id=member.id, status="provisional").all()
        hours = _hours_text(sum(r.hours for r in rows))
        pending_hours = _hours_text(sum(r.hours for r in pending))
        return f"Your approved hours are {hours} hours. {pending_hours} hours are waiting for your leader to confirm."
    if topic == "my_earnings":
        payouts = db.query(Payout).filter_by(member_id=member.id).all()
        if not payouts:
            return "Your earnings are not available yet. Your leader will tell you when settlement is ready."
        amount = sum(p.net + p.surplus_share for p in payouts if p.status in {"approved", "paid_confirmed"})
        pending = sum(p.net + p.surplus_share for p in payouts if p.status in {"draft", "acknowledged"})
        return f"Your share so far is {amount} rupees. {pending} rupees are waiting for group approval."
    if topic == "payout_status":
        payout = db.query(Payout).filter_by(member_id=member.id).order_by(Payout.wage_run.desc()).first()
        if not payout:
            return "You do not have a payout recorded yet. Your leader will update you."
        return f"Your last payout of {payout.net} rupees is {payout.status.replace('_', ' ')}."
    if topic == "dispute_ack":
        return "Thank you. I have noted your problem and your leader will contact you."
    if topic == "callback_ack":
        return "I will ask your leader to call you back."
    return "Sorry, I could not find that. Your leader will call you."


@router.post("/log-hours", operation_id="log_hours", response_model=LogHoursResponse,
             summary="Report member hours",
             responses={401: {"description": "Missing or invalid X-Voice-Session."},
                        403: {"description": "Member ID or team does not match the authenticated member."},
                        409: {"description": "Read-back was not confirmed or hours already exist for this day."}})
def log_hours(payload: LogHoursRequest, member: Member = Depends(_session_member),
              db: Session = Depends(get_db)):
    if payload.member_id != member.id:
        raise HTTPException(403, detail="A member can only report her own hours")
    if not payload.read_back_confirmed:
        raise HTTPException(409, detail="Read the hours back and get a yes before saving")
    if payload.hours is None or not payload.team_id:
        raise HTTPException(422, detail="hours and team_id are required")
    hours_hundredths = _hours_to_hundredths(payload.hours)
    row = db.query(TeamMember).filter_by(member_id=member.id, team_id=payload.team_id).first()
    if not row:
        raise HTTPException(403, detail="You are not assigned to that team")
    team = db.get(Team, payload.team_id)
    order = db.get(Order, team.order_id)
    day = payload.day or max(1, order.current_day)
    if db.query(Attendance).filter_by(member_id=member.id, team_id=team.id, day=day).first():
        raise HTTPException(409, detail="Hours were already reported for this day")
    flags = {"messages": ["please re-check: hours exceed the 6-hour daily cap"]} if hours_hundredths > 600 else {}
    attendance = Attendance(id=str(uuid4()), member_id=member.id, team_id=team.id,
        day=day, hours=hours_hundredths, source="call", status="provisional", flags=flags)
    db.add(attendance)
    db.add(Event(type="attendance_logged", order_id=team.order_id,
                 payload={"attendance_id": attendance.id, "source": "call"}))
    _append_ledger(db, "attendance_logged", {"attendance_id": attendance.id,
        "member_id": member.id, "team_id": team.id, "day": day, "hours": hours_hundredths,
        "source": "call"})
    _log(db, member.id, member.language, "log_hours", "provisional")
    db.commit()
    return {"id": attendance.id, "status": "provisional", "hours": payload.hours,
            "hours_hundredths": hours_hundredths,
            "read_back_confirmed": True, "leader_confirmation_required": True, "stub": False}


@router.post("/report-count", operation_id="report_count", response_model=ReportCountResponse,
             summary="Report team piece count",
             responses={401: {"description": "Missing or invalid X-Voice-Session."},
                        403: {"description": "Member is not the authenticated team lead for this team."},
                        409: {"description": "Read-back was not confirmed."}})
def report_count(payload: ReportCountRequest, member: Member = Depends(_session_member),
                 db: Session = Depends(get_db)):
    if payload.member_id != member.id:
        raise HTTPException(403, detail="A member can only report for herself")
    if member.role != "team_lead":
        raise HTTPException(403, detail="Only a stage team lead can report the team's count")
    if not payload.read_back_confirmed:
        raise HTTPException(409, detail="Read the count back and get a yes before saving")
    if payload.qty is None or payload.qty < 0 or not payload.team_id:
        raise HTTPException(422, detail="qty and team_id are required")
    assignment = db.query(TeamMember).filter_by(member_id=member.id, team_id=payload.team_id).first()
    if not assignment or assignment.role != "team_lead":
        raise HTTPException(403, detail="You are not the lead of that team")
    team = db.get(Team, payload.team_id)
    order = db.get(Order, team.order_id)
    day = payload.day or max(1, order.current_day)
    entry = TeamEntry(id=str(uuid4()), team_id=team.id, day=day, qty=payload.qty,
        reported_by=member.id, source="call", status="provisional", flags={})
    db.add(entry)
    db.add(Event(type="team_count_reported", order_id=team.order_id,
                 payload={"entry_id": entry.id, "source": "call"}))
    _append_ledger(db, "team_count_reported", {"entry_id": entry.id,
        "team_id": team.id, "member_id": member.id, "day": day,
        "qty": payload.qty, "source": "call"})
    _log(db, member.id, member.language, "report_count", "provisional")
    db.commit()
    return {"id": entry.id, "status": "provisional", "qty": payload.qty,
            "read_back_confirmed": True, "leader_confirmation_required": True, "stub": False}


@router.post("/dispute", operation_id="open_dispute", response_model=DisputeResponse,
             summary="Open a member dispute",
             responses={401: {"description": "Missing or invalid X-Voice-Session."},
                        403: {"description": "Member ID does not match the authenticated member."}})
def open_dispute(payload: DisputeRequest, member: Member = Depends(_session_member),
                 db: Session = Depends(get_db)):
    if payload.member_id != member.id:
        raise HTTPException(403, detail="A member can only dispute her own record")
    note = payload.note.strip()
    if not note:
        raise HTTPException(422, detail="Ask the member what the concern is, then include a short explanation")
    dispute_id = str(uuid4())
    team_row = db.query(TeamMember).filter_by(member_id=member.id).first()
    team = db.get(Team, team_row.team_id) if team_row else None
    db.add(Dispute(id=dispute_id, member_id=member.id,
                   order_id=team.order_id if team else None, payout_line_id=None,
                   voice_note=note, status="open"))
    db.add(Event(type="dispute_opened", order_id=team.order_id if team else None,
                 payload={"dispute_id": dispute_id, "member_id": member.id}))
    _append_ledger(db, "dispute_opened", {"dispute_id": dispute_id,
        "member_id": member.id, "order_id": team.order_id if team else None})
    _log(db, member.id, member.language, "dispute", "open")
    db.commit()
    return {"id": dispute_id, "member_id": member.id, "status": "open", "stub": False}


@router.post("/callback", operation_id="request_callback", response_model=CallbackResponse,
             summary="Request a leader callback",
             responses={401: {"description": "Missing or invalid X-Voice-Session."},
                        403: {"description": "Member ID does not match the authenticated member."}})
def callback(payload: CallbackRequest, member: Member = Depends(_session_member),
             db: Session = Depends(get_db)):
    if payload.member_id != member.id:
        raise HTTPException(403, detail="A member can only request her own callback")
    _log(db, member.id, member.language, "callback", "callback_requested")
    _append_ledger(db, "callback_requested", {"member_id": member.id})
    db.commit()
    return {"member_id": member.id, "status": "callback_requested", "stub": False}
