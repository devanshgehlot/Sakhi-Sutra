"""Drives one phone call against Person 1's real /voice routes (Person 4's call logic, testable without Lyzr).

The Lyzr voice agent (Person 2) calls the same /voice routes through the OpenAPI tools. This module is the scripted/rehearsal version and the
reference for the exact words and rules: PIN lockout wording, verbatim reading of backend sentences, read-back before saving.

Rules enforced here:
  * Every call sends X-API-Key (from the environment) and, after verify, X-Voice-Session.
  * Backend text from GET /voice/message is spoken VERBATIM. Nothing is added, rounded or calculated.
  * Nothing personal is read before verification. Three wrong PINs: the backend locks the member (HTTP 423) and the call ends kindly.
  * Hours/counts are saved only after the caller says yes to the read-back (read_back_confirmed=true is sent only then).
  * Hours are converted from the digits she said into the backend's integer hundredths with exact decimal parsing (no floats, no LLM).
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "integration"))
import backend_conformance  # noqa: E402
import pin_flow  # noqa: E402
import renderer  # noqa: E402
import sakhi_client as sc  # noqa: E402

TOPICS = ("todays_target", "team_progress", "my_hours", "my_earnings", "payout_status", "dispute_ack", "callback_ack", "errors")
MAX_HOURS_HUNDREDTHS = 2400   # assumption: nobody works more than 24 hours; the backend itself only flags more than 6 hours (600)

# Local sentences (Person 4's draft wording, marked as such in call-flow.md). None contains a computed number.
LOCAL_SAY = {
    "hours_unclear": "I did not understand the hours. Please say the number of hours again.",
    "count_unclear": "I did not understand the number. Please say how many pieces again.",
    "ask_again_hours": "Okay. Please say your hours again.",
    "ask_again_count": "Okay. Please say the number of pieces again.",
    "saved": "Thank you. Your leader will confirm it.",
    "already_saved": "Your hours for today are already saved. Your leader will confirm them.",
}


def hours_to_hundredths(value) -> int:
    """'4.5' -> 450, '4' -> 400, 4 -> 400. Exact decimal parsing; at most 2 decimals; floats and negatives refused."""
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError("pass hours as text or a whole number, never a float")
    s = str(value).strip()
    if not re.fullmatch(r"\d+(\.\d{1,2})?", s):
        raise ValueError(f"not a valid number of hours: {s!r}")
    hundredths = int(Decimal(s) * 100)
    if hundredths > MAX_HOURS_HUNDREDTHS:
        raise ValueError("more than 24 hours is not possible in a day")
    return hundredths


def format_hours(hundredths: int) -> str:
    """Same text rule as the backend's _hours_text (450 -> '4.5', 400 -> '4'). Used only for the read-back sentence."""
    whole, rem = divmod(hundredths, 100)
    return str(whole) if rem == 0 else f"{whole}.{rem:02d}".rstrip("0")


def parse_count(value) -> int:
    s = str(value).strip()
    if isinstance(value, bool) or not re.fullmatch(r"\d{1,4}", s):
        raise ValueError(f"not a valid piece count: {s!r}")
    return int(s)


@dataclass
class Spoken:
    text: str
    ok: bool
    source: str                 # backend | local
    status: str = "ok"
    end_call: bool = False
    conformance: dict | None = None   # informational only; never changes `text`


@dataclass
class VoiceCall:
    client: sc.SakhiClient
    language: str = "en"
    session: sc.VoiceSession | None = None
    steps: list = field(default_factory=list)
    consent_token: sc.ConsentToken | None = field(default=None, repr=False)

    def __post_init__(self):
        self.templates = renderer.load_templates()
        self.pin = pin_flow.PinSession(verify=self._verify)

    # ---------------------------------------------------------------- local sentences
    def _errors_sentence(self) -> str:
        return renderer.render(self.session.member_id if self.session else "unknown", "errors", self.language, {})

    def _not_verified(self) -> Spoken:
        fb = self.templates["fallbacks"]["not_verified"]
        return Spoken(fb["en"], False, "local", "not_verified")

    # ---------------------------------------------------------------- login
    def _verify(self, member_id: str, pin: str) -> dict:
        try:
            if not self.consent_token:
                return {"verified": False}
            session, resp = self.client.voice_verify(member_id, pin, self.consent_token)
        except sc.PinLocked:
            return {"verified": False, "locked": True}
        except sc.VerifyFailed:
            return {"verified": False}
        self.session = session
        self.consent_token = None  # the token is one-use after a successful verification
        return {"verified": True, "session_token": session.token, "role": session.role}

    def consent(self, accepted: bool) -> Spoken:
        """Record the caller's answer after the consent sentence has been read aloud."""
        try:
            token, result = self.client.voice_consent(accepted, self.language)
        except sc.SakhiError:
            return Spoken(self._errors_sentence(), False, "local", "consent_unavailable", True)
        if not accepted:
            self.steps.append("consent_declined")
            return Spoken(result.get("message", "Consent was declined. Goodbye."), True,
                          "backend", "consent_declined", True)
        if token is None:
            return Spoken(self._errors_sentence(), False, "local", "bad_consent_reply", True)
        self.consent_token = token
        self.steps += ["consent_line_played", "consent_given"]
        return Spoken("Thank you. Please enter your member ID and PIN.", True, "local", "consent_given")

    def login(self, member_id: str, pin: str) -> pin_flow.Step:
        """Call once per PIN try. The backend counts failures and locks at three (HTTP 423); pin_flow mirrors it with the exact words.
        A network failure is NOT a wrong PIN: it ends the call with the callback sentence."""
        if self.consent_token is None:
            return pin_flow.Step("consent_required", "Please listen to the consent information before entering your ID and PIN.")
        try:
            step = self.pin.submit(member_id, pin)
        except sc.SakhiError:    # server down, bad service key, unexpected reply: NOT a wrong PIN, so it is never counted as one
            return pin_flow.Step("callback_and_end", self._errors_sentence(), True)
        self.steps += self.pin.steps[len(self.steps):]
        return step

    # ---------------------------------------------------------------- read a prepared sentence (menu 1, 2, 3)
    def read(self, topic: str) -> Spoken:
        if not self.session:
            return self._not_verified()
        try:
            r = self.client.voice_message(self.session, self.session.member_id, topic, self.language)
        except sc.SessionRequired:
            self.session = None
            return self._not_verified()
        except sc.SakhiError:
            return Spoken(self._errors_sentence(), False, "local", "backend_unavailable")
        text = r.get("text")
        if not isinstance(text, str) or not text.strip() or r.get("ready_to_speak") is not True or r.get("member_id") != self.session.member_id:
            return Spoken(self._errors_sentence(), False, "local", "bad_backend_reply")
        self.steps.append(f"message:{r.get('topic', topic)}")
        conf = backend_conformance.check_sentence(r["topic"], text, self.templates) if r.get("topic") in TOPICS else None
        return Spoken(text, True, "backend", "ok", conformance=conf)   # text is exactly what the backend returned

    # ---------------------------------------------------------------- reporting (menu 4)
    def prepare_hours(self, said: str) -> dict:
        try:
            h = hours_to_hundredths(said)
        except ValueError:
            return {"ok": False, "say": LOCAL_SAY["hours_unclear"]}
        return {"ok": True, "hundredths": h, "say": f"You said {format_hours(h)} hours. Is that right? {pin_flow.SAY['readback_yes_no'].split('? ')[-1]}"}

    def prepare_count(self, said: str) -> dict:
        try:
            q = parse_count(said)
        except ValueError:
            return {"ok": False, "say": LOCAL_SAY["count_unclear"]}
        return {"ok": True, "qty": q, "say": f"You said {q} pieces. Is that right? {pin_flow.SAY['readback_yes_no'].split('? ')[-1]}"}

    def _answer(self, answer: str, again_key: str):
        yn = pin_flow.interpret_yes_no(answer)
        if yn == "no":
            return Spoken(LOCAL_SAY[again_key], False, "local", "declined")
        if yn == "unclear":
            return Spoken(pin_flow.SAY["confirm_unclear"], False, "local", "unclear")
        return None

    def submit_hours(self, team_id: str, hundredths: int, answer: str, day: int | None = None) -> Spoken:
        if not self.session:
            return self._not_verified()
        early = self._answer(answer, "ask_again_hours")
        if early:
            return early
        try:
            r = self.client.voice_log_hours(self.session, self.session.member_id, team_id, hundredths, True, day)
        except sc.Conflict as e:
            ok_text = "already" in e.detail.lower()
            return Spoken(LOCAL_SAY["already_saved"] if ok_text else self._errors_sentence(), False, "local", "conflict")
        except sc.SessionRequired:
            self.session = None
            return self._not_verified()
        except sc.SakhiError:
            return Spoken(self._errors_sentence(), False, "local", "error")
        if r.get("status") != "provisional":
            return Spoken(self._errors_sentence(), False, "local", "bad_backend_reply")
        self.steps.append("log_hours")
        return Spoken(LOCAL_SAY["saved"], True, "local", "provisional")

    def submit_count(self, team_id: str, qty: int, answer: str, day: int | None = None) -> Spoken:
        if not self.session:
            return self._not_verified()
        early = self._answer(answer, "ask_again_count")
        if early:
            return early
        try:
            r = self.client.voice_report_count(self.session, self.session.member_id, team_id, qty, True, day)
        except sc.SessionRequired:
            self.session = None
            return self._not_verified()
        except sc.SakhiError:          # includes 403 when she is not the team lead
            return Spoken(self._errors_sentence(), False, "local", "error")
        if r.get("status") != "provisional":
            return Spoken(self._errors_sentence(), False, "local", "bad_backend_reply")
        self.steps.append("report_count")
        return Spoken(LOCAL_SAY["saved"], True, "local", "provisional")

    # ---------------------------------------------------------------- something is wrong (5) / callback (0)
    def _record_then_ack(self, action, step: str, ack_topic: str) -> Spoken:
        if not self.session:
            return self._not_verified()
        try:
            action()
        except sc.SessionRequired:
            self.session = None
            return self._not_verified()
        except sc.SakhiError:
            return Spoken(self._errors_sentence(), False, "local", "error")
        self.steps.append(step)
        spoken = self.read(ack_topic)       # the acknowledgement sentence comes from the backend, verbatim
        if not spoken.ok:                   # backend text unavailable: the SAME approved sentence from voice_templates.yaml
            return Spoken(renderer.render(self.session.member_id, ack_topic, self.language, {}), True, "local", "recorded")
        return spoken

    def dispute(self, note: str | None = None) -> Spoken:
        return self._record_then_ack(lambda: self.client.voice_dispute(self.session, self.session.member_id, note), "dispute", "dispute_ack")

    def callback(self) -> Spoken:
        return self._record_then_ack(lambda: self.client.voice_callback(self.session, self.session.member_id), "callback", "callback_ack")
