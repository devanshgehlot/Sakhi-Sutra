"""Builds one call_log record in the shared contract shape (PDF 4.6): id, member_id, ts, language, steps_taken, transcript_ref, outcome.
`id` is assigned by Person 1's database, so it is not set here. Consent is recorded as STEPS because the contract has no consent column
(see README: ask Person 1 whether to add one). This module never sends anything: Person 1's /voice routes write the row.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

# Suggested step names (Person 4's proposal, not in the PDF: agree with Persons 1, 2 and 3 so the dashboard can show them).
KNOWN_STEPS = [
    "greeting", "consent_line_played", "recording_accepted", "recording_declined", "language_chosen",
    "id_entered_keypad", "id_entered_spoken", "pin_entered_keypad", "pin_entered_spoken",
    "pin_verified", "pin_wrong", "pin_locked", "silence_retry", "silence_end", "unclear_retry", "unclear_end",
    "menu_1_target_progress", "menu_2_hours", "menu_3_earnings_payout", "menu_4_report_hours", "menu_4_report_count",
    "menu_5_something_wrong", "menu_0_callback", "readback_confirmed", "readback_rejected",
    "message_read", "dispute_opened", "callback_requested", "goodbye",
]
# Steps Person 1's backend ACTUALLY writes today (app/routers/voice.py `_log`): one call_log row per call event, each with ONE step.
BACKEND_STEPS = ["verify", "log_hours", "report_count", "dispute", "callback"]   # plus "message:<topic>"
BACKEND_OUTCOMES = ["verified", "failed", "locked", "unknown_member", "spoken", "provisional", "open", "callback_requested"]
_LONG_NUMBER = re.compile(r"\d{4,}")   # a PIN, spoken ID or Aadhaar-like number must never end up in the log


def build_call_log(member_id: str, language: str, steps: list[str], transcript_ref: str | None, outcome: str, ts: str | None = None) -> dict:
    errors = []
    if not isinstance(member_id, str) or not member_id.strip():
        errors.append("member_id is required")
    if not language:
        errors.append("language is required")
    if not outcome or not isinstance(outcome, str):
        errors.append("outcome is required")
    if not isinstance(steps, list) or not steps:
        errors.append("steps must be a non-empty list")
    else:
        for s in steps:
            if not isinstance(s, str):
                errors.append(f"step must be text: {s!r}")
            elif _LONG_NUMBER.search(s):
                errors.append(f"step {s!r} looks like it contains a PIN, ID or Aadhaar-like number: never log those")
    if transcript_ref is not None and _LONG_NUMBER.search(str(transcript_ref)) and not str(transcript_ref).strip():
        errors.append("transcript_ref invalid")
    if errors:
        raise ValueError("; ".join(errors))
    return {
        "member_id": member_id,
        "ts": ts or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "language": language,
        "steps_taken": list(steps),
        "transcript_ref": transcript_ref,   # a reference/link only, never the audio or PIN
        "outcome": outcome,
    }


def unknown_steps(steps: list[str]) -> list[str]:
    """Steps not in KNOWN_STEPS or the backend's own vocabulary (informational: lets the team notice vocabulary drift)."""
    return [s for s in steps if s not in KNOWN_STEPS and s not in BACKEND_STEPS and not s.startswith("message:")]


def normalize_backend_rows(response: dict) -> dict:
    """Reads a GET /api/calls response. TODAY that route is a STUB that always returns an empty list (even though the voice routes do write
    CallLog rows), so `available` is False and nothing is invented. When Person 1 implements it, rows are expected in the model shape:
    id, member_id, ts, language, steps_taken, transcript_ref, outcome."""
    if not isinstance(response, dict):
        raise ValueError("call log response must be an object")
    if response.get("stub") is True:
        return {"available": False, "reason": "GET /api/calls is still a stub on the backend (returns no rows)", "rows": []}
    rows = []
    for r in response.get("calls", []):
        missing = [k for k in ("member_id", "ts", "language", "steps_taken", "outcome") if k not in r]
        if missing:
            raise ValueError(f"call row missing fields: {missing}")
        rows.append({k: r.get(k) for k in ("id", "member_id", "ts", "language", "steps_taken", "transcript_ref", "outcome")})
    return {"available": True, "reason": "", "rows": rows}
