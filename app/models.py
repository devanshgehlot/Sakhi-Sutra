"""SQLAlchemy tables from the shared handoff contract (Section 4.6).

Money values are integer rupees. Flexible contract payloads use JSON so the API
can publish useful stubs before each engine is implemented.
"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Member(Base):
    __tablename__ = "members"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    pin_hash: Mapped[str] = mapped_column(String, default="")
    language: Mapped[str] = mapped_column(String, default="en")
    role: Mapped[str] = mapped_column(String, default="member")
    phone_number: Mapped[str | None] = mapped_column(String, nullable=True)
    consent_voice: Mapped[bool] = mapped_column(Boolean, default=False)
    pin_failures: Mapped[int] = mapped_column(Integer, default=0)
    pin_locked: Mapped[bool] = mapped_column(Boolean, default=False)


class MemberSkill(Base):
    __tablename__ = "member_skills"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), index=True)
    stage: Mapped[str] = mapped_column(String)
    skill_level: Mapped[int] = mapped_column(Integer, default=1)  # scaled integer until engine validation
    defect_rate: Mapped[int] = mapped_column(Integer, default=0)  # percentage points


class Availability(Base):
    __tablename__ = "availability"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), index=True)
    date: Mapped[str] = mapped_column(String)
    available: Mapped[bool] = mapped_column(Boolean, default=True)


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    buyer: Mapped[str] = mapped_column(String)
    item: Mapped[str] = mapped_column(String)
    qty: Mapped[int] = mapped_column(Integer)
    deadline_day: Mapped[int] = mapped_column(Integer)
    current_day: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String, default="draft")
    materials_unit: Mapped[int] = mapped_column(Integer, default=145)
    offer: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quote: Mapped[int | None] = mapped_column(Integer, nullable=True)
    payment_terms: Mapped[str] = mapped_column(String, default="A")
    reference_photo: Mapped[str | None] = mapped_column(String, nullable=True)
    checklist: Mapped[list] = mapped_column(JSON, default=list)


class BuyerOrderState(Base):
    """Buyer-visible milestone state, separate from private order costing data."""
    __tablename__ = "buyer_order_state"
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), primary_key=True)
    sample_status: Mapped[str] = mapped_column(String, default="not_available")
    delivery_status: Mapped[str] = mapped_column(String, default="not_available")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow,
                                                  onupdate=datetime.utcnow)


class BuyerOrderRequest(Base):
    """Buyer-submitted order proposal awaiting a leader accept-or-negotiate decision."""
    __tablename__ = "buyer_order_requests"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    buyer: Mapped[str] = mapped_column(String, nullable=False)
    item: Mapped[str] = mapped_column(String, nullable=False)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    deadline_day: Mapped[int] = mapped_column(Integer, nullable=False)
    offer: Mapped[int | None] = mapped_column(Integer, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String, default="pending", index=True)
    leader_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    counter_offer: Mapped[int | None] = mapped_column(Integer, nullable=True)
    buyer_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    buyer_counter_offer: Mapped[int | None] = mapped_column(Integer, nullable=True)
    order_id: Mapped[str | None] = mapped_column(ForeignKey("orders.id"), nullable=True)
    intake_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Stage(Base):
    __tablename__ = "stages"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), index=True)
    stage: Mapped[str] = mapped_column(String)
    qty: Mapped[int] = mapped_column(Integer)
    piece_rate: Mapped[int] = mapped_column(Integer)
    start_day: Mapped[int] = mapped_column(Integer)
    end_day: Mapped[int] = mapped_column(Integer)
    base_daily_target: Mapped[int] = mapped_column(Integer)


class Team(Base):
    __tablename__ = "teams"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), index=True)
    stage: Mapped[str] = mapped_column(String)


class TeamMember(Base):
    __tablename__ = "team_members"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), index=True)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), index=True)
    role: Mapped[str] = mapped_column(String, default="member")
    from_day: Mapped[int] = mapped_column(Integer, default=1)
    to_day: Mapped[int] = mapped_column(Integer, default=12)
    is_helper: Mapped[bool] = mapped_column(Boolean, default=False)


class DailyTarget(Base):
    __tablename__ = "daily_targets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), index=True)
    day: Mapped[int] = mapped_column(Integer)
    base_target: Mapped[int] = mapped_column(Integer)
    carry_over: Mapped[int] = mapped_column(Integer, default=0)
    total_target: Mapped[int] = mapped_column(Integer)
    actual_approved: Mapped[int] = mapped_column(Integer, default=0)


class TeamEntry(Base):
    __tablename__ = "team_entries"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), index=True)
    day: Mapped[int] = mapped_column(Integer)
    qty: Mapped[int] = mapped_column(Integer)
    reported_by: Mapped[str] = mapped_column(String)
    source: Mapped[str] = mapped_column(String)
    photo_url: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, default="provisional")
    flags: Mapped[dict] = mapped_column(JSON, default=dict)
    idempotency_key: Mapped[str | None] = mapped_column(String, nullable=True, unique=True)


class Attendance(Base):
    __tablename__ = "attendance"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), index=True)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), index=True)
    day: Mapped[int] = mapped_column(Integer)
    hours: Mapped[int] = mapped_column(Integer)  # hundredths of an hour; avoids floating point
    source: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="provisional")
    flags: Mapped[dict] = mapped_column(JSON, default=dict)


class QualityCheck(Base):
    __tablename__ = "quality_checks"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), index=True)
    day: Mapped[int] = mapped_column(Integer)
    sample_size: Mapped[int] = mapped_column(Integer, default=0)
    defects: Mapped[int] = mapped_column(Integer, default=0)
    defect_tag: Mapped[str | None] = mapped_column(String, nullable=True)
    cause_code: Mapped[str | None] = mapped_column(String, nullable=True)
    photo_url: Mapped[str | None] = mapped_column(String, nullable=True)
    first_article: Mapped[bool] = mapped_column(Boolean, default=False)
    decided_by: Mapped[str | None] = mapped_column(String, nullable=True)


class Rule(Base):
    __tablename__ = "rules"
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), primary_key=True)
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Vote(Base):
    __tablename__ = "votes"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    order_id: Mapped[str | None] = mapped_column(ForeignKey("orders.id"), nullable=True, index=True)
    type: Mapped[str] = mapped_column(String)
    options: Mapped[dict] = mapped_column(JSON, default=dict)
    cast: Mapped[dict] = mapped_column(JSON, default=dict)
    quorum_met: Mapped[bool] = mapped_column(Boolean, default=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    passed: Mapped[bool] = mapped_column(Boolean, default=False)


class Proposal(Base):
    __tablename__ = "proposals"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    agent: Mapped[str] = mapped_column(String)
    type: Mapped[str] = mapped_column(String)
    options: Mapped[dict] = mapped_column(JSON, default=dict)
    chosen: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, default="proposed")
    approval_id: Mapped[str | None] = mapped_column(String, nullable=True)


class Payout(Base):
    __tablename__ = "payouts"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), index=True)
    wage_run: Mapped[str] = mapped_column(String)
    gross: Mapped[int] = mapped_column(Integer, default=0)
    retention: Mapped[int] = mapped_column(Integer, default=0)
    liability: Mapped[int] = mapped_column(Integer, default=0)
    net: Mapped[int] = mapped_column(Integer, default=0)
    surplus_share: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String, default="draft")


class Dispute(Base):
    __tablename__ = "disputes"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    payout_line_id: Mapped[str | None] = mapped_column(ForeignKey("payouts.id"), nullable=True, index=True)
    member_id: Mapped[str | None] = mapped_column(ForeignKey("members.id"), nullable=True, index=True)
    order_id: Mapped[str | None] = mapped_column(ForeignKey("orders.id"), nullable=True, index=True)
    voice_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String, default="open")


class VoiceMessage(Base):
    __tablename__ = "voice_messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), index=True)
    topic: Mapped[str] = mapped_column(String)
    language: Mapped[str] = mapped_column(String)
    text: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class CallLog(Base):
    __tablename__ = "call_log"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    member_id: Mapped[str | None] = mapped_column(ForeignKey("members.id"), nullable=True, index=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    language: Mapped[str] = mapped_column(String, default="en")
    steps_taken: Mapped[list] = mapped_column(JSON, default=list)
    transcript_ref: Mapped[str | None] = mapped_column(String, nullable=True)
    outcome: Mapped[str] = mapped_column(String, default="started")


class LedgerEntry(Base):
    __tablename__ = "ledger"
    seq: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    actor: Mapped[str] = mapped_column(String)
    action: Mapped[str] = mapped_column(String)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    prev_hash: Mapped[str] = mapped_column(String, default="")
    hash: Mapped[str] = mapped_column(String, default="")


class FairnessHistory(Base):
    __tablename__ = "fairness_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), index=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), index=True)
    stage: Mapped[str] = mapped_column(String)
    value_received: Mapped[int] = mapped_column(Integer, default=0)


class Event(Base):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    type: Mapped[str] = mapped_column(String, index=True)
    order_id: Mapped[str | None] = mapped_column(ForeignKey("orders.id"), nullable=True)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AgentTrace(Base):
    __tablename__ = "agent_traces"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    agent: Mapped[str] = mapped_column(String)
    inputs: Mapped[dict] = mapped_column(JSON, default=dict)
    tool_calls: Mapped[list] = mapped_column(JSON, default=list)
    output: Mapped[dict] = mapped_column(JSON, default=dict)
    validator_result: Mapped[str] = mapped_column(String, default="not_run")


class AccessLog(Base):
    __tablename__ = "access_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    who: Mapped[str] = mapped_column(String)
    what: Mapped[str] = mapped_column(String)
    when: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ReliabilityRecord(Base):
    __tablename__ = "reliability_records"
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), primary_key=True)
    delivered_on_time: Mapped[bool] = mapped_column(Boolean, nullable=False)
    source: Mapped[str] = mapped_column(String, default="leader")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class MemberPrivacyState(Base):
    """Current member rights state; operational records remain in their source tables."""
    __tablename__ = "member_privacy_state"
    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), primary_key=True)
    status: Mapped[str] = mapped_column(String, default="active")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow,
                                                  onupdate=datetime.utcnow)


class PrivacyRequest(Base):
    """Member-submitted request for leader review; details are intentionally bounded."""
    __tablename__ = "privacy_requests"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), index=True)
    request_type: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="open", index=True)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
