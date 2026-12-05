from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.dependencies import require_api_key

router = APIRouter(prefix="/voice", dependencies=[Depends(require_api_key)])


class VerifyRequest(BaseModel):
    member_id: str
    pin: str


class MessageRequest(BaseModel):
    member_id: str
    topic: str
    language: str = "en"


class EntryRequest(BaseModel):
    member_id: str
    hours: int | None = None  # hundredths of an hour
    team_id: str | None = None
    qty: int | None = None
    read_back_confirmed: bool = False


class NoteRequest(BaseModel):
    member_id: str
    note: str = ""


@router.post("/verify")
def verify(payload: VerifyRequest):
    return {"stub": True, "verified": payload.member_id in {"1", "2", "3", "4", "7", "9"},
            "session_token": "stub-session-token", "failures_remaining": 3}


@router.get("/message")
def message(member_id: str, topic: str, language: str = "en"):
    sentences = {
        "todays_target": "Today your stitching team's target is 25 pieces. This includes 0 pieces carried over from yesterday.",
        "team_progress": "Your stitching team has finished 84 of 200 pieces. The team is late on time.",
        "my_hours": "This week you worked 40 hours. 0 hours are waiting for your leader to confirm.",
        "my_earnings": "Your share so far is 4000 rupees. 0 rupees are waiting for group approval.",
        "payout_status": "Your last payout of 0 rupees is not yet paid.",
        "dispute_ack": "Thank you. I have noted your problem and your leader will contact you.",
        "callback_ack": "I will ask your leader to call you back.",
        "errors": "Sorry, I could not find that. Your leader will call you.",
    }
    return {"stub": True, "member_id": member_id, "topic": topic, "language": language,
            "text": sentences.get(topic, sentences["errors"]), "ready_to_speak": True}


@router.post("/log-hours")
def log_hours(payload: EntryRequest):
    return {"stub": True, "id": "attendance-001", "status": "provisional",
            "hours": payload.hours, "read_back_confirmed": payload.read_back_confirmed,
            "leader_confirmation_required": True}


@router.post("/report-count")
def report_count(payload: EntryRequest):
    return {"stub": True, "id": "entry-001", "status": "provisional", "qty": payload.qty,
            "read_back_confirmed": payload.read_back_confirmed, "leader_confirmation_required": True}


@router.post("/dispute")
def open_dispute(payload: NoteRequest):
    return {"stub": True, "id": "dispute-001", "member_id": payload.member_id, "status": "open"}


@router.post("/callback")
def callback(payload: NoteRequest):
    return {"stub": True, "member_id": payload.member_id, "status": "callback_requested"}
