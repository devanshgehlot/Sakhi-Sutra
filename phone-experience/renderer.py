"""Render safe, prepared sentences for the member phone workflow."""
from __future__ import annotations

import json
import re
from pathlib import Path

TEMPLATE_PATH = Path(__file__).with_name("voice_templates.yaml")
PROTECTED_TOPICS = {"todays_target", "team_progress", "my_hours", "my_earnings", "payout_status"}
_STAGES = {"cutting", "stitching", "finishing"}
_BANDS = {"ahead", "on track", "at risk", "late"}


def load_templates() -> dict:
    # JSON is a subset of YAML, so this file remains human-editable YAML without
    # adding a parser dependency to the phone workflow.
    data = json.loads(TEMPLATE_PATH.read_text(encoding="utf-8"))
    if not isinstance(data.get("topics"), dict) or not data.get("fallbacks"):
        raise ValueError("voice template file is missing topics or fallbacks")
    return data


def _fallback(data: dict, status: str, language: str) -> dict:
    text = data["fallbacks"]["not_verified"]["en"] if status == "not_verified" else data["topics"]["errors"]["templates"]["en"]
    return {"text": text, "status": status, "language": language}


def _valid_value(kind: str, value, band_words: dict) -> bool:
    if kind == "stage":
        return isinstance(value, str) and value in _STAGES
    if kind == "band_word":
        return isinstance(value, str) and value in (set(band_words.values()) | _BANDS)
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool) and value >= 0
    if kind == "hours":
        return (isinstance(value, int) and not isinstance(value, bool) and value >= 0) or (
            isinstance(value, str) and re.fullmatch(r"\d+(?:\.\d{1,2})?", value) is not None
        )
    if kind == "text":
        return isinstance(value, str) and bool(value.strip()) and not re.search(r"\d", value)
    return False


def render_detailed(member_id: str, topic: str, language: str, data: dict | None = None,
                    session_verified: bool = False) -> dict:
    templates = load_templates()
    values = data if isinstance(data, dict) else {}
    language_status = "ok" if language in {"en"} else "unsupported_language"
    if topic not in templates["topics"]:
        return _fallback(templates, "unknown_topic", language)
    if topic in PROTECTED_TOPICS and not session_verified:
        return _fallback(templates, "not_verified", language)
    if values.get("member_id") is not None and str(values["member_id"]) != str(member_id):
        return _fallback(templates, "member_mismatch", language)

    spec = templates["topics"][topic]
    template = spec["templates"].get(language) or spec["templates"]["en"]
    status = language_status
    rendered_values = {}
    for name, kind in spec["variables"].items():
        if name not in values or not _valid_value(kind, values[name], templates.get("band_words", {})):
            return _fallback(templates, "missing_or_invalid_data", language)
        rendered_values[name] = values[name]
    try:
        text = template.format(**rendered_values)
    except (KeyError, ValueError):
        return _fallback(templates, "missing_or_invalid_data", language)
    return {"text": text, "status": status, "topic": topic, "language": language}


def render(member_id: str, topic: str, language: str, data: dict | None = None,
           session_verified: bool = False) -> str:
    return render_detailed(member_id, topic, language, data, session_verified)["text"]
