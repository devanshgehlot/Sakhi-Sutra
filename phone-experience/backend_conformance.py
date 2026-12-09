"""Checks a sentence returned by Person 1's GET /voice/message against the approved templates in voice_templates.yaml (PDF Appendix C).

WHY: Person 1's backend writes its own sentences (app/routers/voice.py `_render_message`); it does not call renderer.py. This module detects
drift between the two so the team can fix ONE place. It only reads and compares text: it never changes what the voice agent says
(the agent reads the backend's text verbatim) and never calculates anything.
"""
from __future__ import annotations

import re
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
import renderer  # noqa: E402

_SPLIT = re.compile(r"(?<=[.?!])\s+")
_TYPE_RX = {"integer": r"\d+", "hours": r"\d+(?:\.\d+)?", "stage": r"cutting|stitching|finishing", "text": r".+?"}
# Raw backend statuses (Payout.status with "_" replaced by a space). Person 1's payout_status sentence currently speaks these as-is.
RAW_STATUS_WORDS = {"draft", "acknowledged", "approved", "paid confirmed", "paused dispute"}


def split_sentences(text: str) -> list[str]:
    return [s for s in _SPLIT.split((text or "").strip()) if s]


def _sentence_regex(sentence: str, variables: dict, band_words: dict) -> re.Pattern:
    out, pos = "", 0
    for m in re.finditer(r"\{(\w+)\}", sentence):
        out += re.escape(sentence[pos:m.start()])
        kind = variables.get(m.group(1), "text")
        rx = "|".join(re.escape(w) for w in band_words.values()) if kind == "band_word" else _TYPE_RX.get(kind, r".+?")
        out += f"(?P<{m.group(1)}>{rx})"
        pos = m.end()
    return re.compile(out + re.escape(sentence[pos:]))


def check_sentence(topic: str, text: str, templates: dict | None = None) -> dict:
    """Returns {topic, matches, missing_template_sentences, unexpected_sentences, variables, notes}."""
    t = templates or renderer.load_templates()
    if topic not in t["topics"]:
        return {"topic": topic, "matches": False, "missing_template_sentences": [], "unexpected_sentences": split_sentences(text),
                "variables": {}, "notes": ["unknown topic"]}
    spec = t["topics"][topic]
    rxs = [(s, _sentence_regex(s, spec["variables"], t["band_words"])) for s in split_sentences(spec["templates"]["en"])]
    heard = split_sentences(text)
    variables, found = {}, set()
    for tpl_sentence, rx in rxs:
        for h in heard:
            m = rx.fullmatch(h)
            if m:
                variables.update(m.groupdict()); found.add(tpl_sentence); break
    missing = [s for s, _ in rxs if s not in found]
    unexpected = [h for h in heard if not any(rx.fullmatch(h) for _, rx in rxs)]
    notes = []
    if topic == "payout_status" and variables.get("status_word", "").lower() in RAW_STATUS_WORDS:
        notes.append(f"status_word {variables['status_word']!r} is a raw backend status; agree friendlier wording with Person 1")
    return {"topic": topic, "matches": not missing and not unexpected, "missing_template_sentences": missing,
            "unexpected_sentences": unexpected, "variables": variables, "notes": notes}


def check_all(sentences_by_topic: dict, templates: dict | None = None) -> dict:
    return {topic: check_sentence(topic, text, templates) for topic, text in sentences_by_topic.items()}
