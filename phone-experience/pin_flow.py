"""PIN capture helpers for spoken digits or keypad input.

Only four-digit values are sent to the verification callback. Silence and
unclear speech do not count as failed PIN attempts.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

SAY = {
    "wrong_pin_1": "That PIN did not match. Please try again.",
    "wrong_pin_2": "That PIN still did not match. Please try once more.",
    "locked": "I could not verify your PIN. Your leader will call you.",
    "silence_1": "I did not hear anything. Please try again.",
    "unclear_keypad": "Please enter your four digits on the keypad.",
    "unclear_spoken": "I could not understand those digits. Please say them again.",
    "readback_yes_no": "Is that right? Please say yes or no.",
    "confirm_unclear": "I could not understand. Please say yes or no.",
}

_DIGITS = {"zero": "0", "oh": "0", "o": "0", "one": "1", "two": "2", "three": "3",
           "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9"}
_FILLERS = {"my", "pin", "is", "the", "number", "digits", "are", "please", "enter", "i", "said"}


def parse_spoken_digits(text: str | None, expected_length: int | None = None) -> dict:
    if not isinstance(text, str) or not text.strip():
        return {"status": "empty", "digits": ""}
    words = re.findall(r"[a-z]+|\d+", text.lower())
    result = []
    for word in words:
        if word in _DIGITS:
            result.append(_DIGITS[word])
        elif word.isdigit():
            result.extend(word)
        elif word in _FILLERS:
            continue
        else:
            return {"status": "unclear", "digits": ""}
    digits = "".join(result)
    if not digits or (expected_length is not None and len(digits) != expected_length):
        return {"status": "unclear", "digits": ""}
    return {"status": "ok", "digits": digits}


def read_back(digits: str, kind: str = "number", mask: bool = False) -> str:
    value = str(digits)
    if mask or kind == "pin":
        return f"I heard {len(value)} numbers. Is that right? Please say yes or no."
    return f"I heard {', '.join(value)}. Is that right? Please say yes or no."


def interpret_yes_no(text: str | None) -> str:
    if not isinstance(text, str):
        return "unclear"
    words = set(re.findall(r"[a-z]+", text.lower()))
    yes, no = bool(words & {"yes", "yeah", "correct", "right"}), bool(words & {"no", "nope", "wrong"})
    if yes == no:
        return "unclear"
    return "yes" if yes else "no"


@dataclass
class Step:
    action: str
    say: str
    end_call: bool = False
    session_token: str | None = None


class PinSession:
    def __init__(self, verify, keypad: bool = False):
        self.verify = verify
        self.keypad = keypad
        self.attempts = 0
        self.silences = 0
        self.unclear_count = 0
        self.locked = False
        self.steps: list[str] = []

    def submit(self, member_id: str, pin: str | None) -> Step:
        if self.locked:
            return Step("locked", SAY["locked"], True)
        parsed = parse_spoken_digits(pin, expected_length=4)
        if parsed["status"] != "ok":
            key = "unclear_keypad" if self.keypad else "unclear_spoken"
            return Step("retry", SAY[key])
        result = self.verify(str(member_id), parsed["digits"]) or {}
        if result.get("verified"):
            self.steps.append("pin_verified")
            return Step("verified", "", False, result.get("session_token"))
        if result.get("locked"):
            self.locked = True
            self.steps.append("pin_locked")
            return Step("locked", SAY["locked"], True)
        self.attempts += 1
        self.steps.append("pin_wrong")
        if self.attempts >= 3:
            self.locked = True
            self.steps.append("pin_locked")
            return Step("locked", SAY["locked"], True)
        key = "wrong_pin_1" if self.attempts == 1 else "wrong_pin_2"
        return Step("retry", SAY[key])

    def on_silence(self) -> Step:
        self.silences += 1
        if self.silences == 1:
            return Step("retry", SAY["silence_1"])
        return Step("callback_and_end", SAY["locked"], True)

    def on_unclear(self) -> Step:
        self.unclear_count += 1
        if self.unclear_count >= 3:
            return Step("callback_and_end", SAY["locked"], True)
        key = "unclear_keypad" if self.keypad else "unclear_spoken"
        return Step("retry", SAY[key])
