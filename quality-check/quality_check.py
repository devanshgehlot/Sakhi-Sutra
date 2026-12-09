"""Team-level quality check (P1 Task 5). Everything here is deterministic code EXCEPT the optional photo model call.

Rules from PDF v2:
  * Quality is checked per STAGE TEAM, never per individual member.
  * The model only assists with counts, colour mismatch and gross errors. It does NOT detect stitch defects.
  * Humans make the final decision. A model result NEVER sets a wage deduction or liability: cause codes are chosen by the leader.
  * Below the confidence threshold the result goes to the leader.
  * The pattern flag (3+ rejections with the same tag in the recent sample) is plain code; the model may only summarise it.
  * Lyzr is used only if Person 2's feasibility test shows image input works; otherwise call a multimodal model directly.
"""
from __future__ import annotations

import json
import re
from typing import Callable

# 5-point reference-sample checklist (PDF v2 Section 5)
CHECKLIST = [
    {"id": "collar_stitching", "label": "Collar stitching"},
    {"id": "buttons", "label": "Buttons"},
    {"id": "size_label", "label": "Size label"},
    {"id": "colour_match", "label": "Colour match"},
    {"id": "packing", "label": "Packing"},
]
CAUSE_CODES = ("workmanship", "material_or_spec", "handling")                      # PDF 4.5
# Defect tags are PERSON 4's PROPOSAL (the PDF names no list). Agree with Persons 1 and 3 before the picker is built.
DEFECT_TAGS = ("uneven_collar", "missing_button", "wrong_colour", "wrong_count", "size_label", "packing", "other")
STAGES = ("cutting", "stitching", "finishing")

# ASSUMPTIONS to be tuned from the real evaluation (see evaluation/): the PDF says "a confidence threshold" but gives no value.
DEFAULT_CONFIDENCE_THRESHOLD = 0.7
DEFAULT_PATTERN_WINDOW = 10      # "recent sample": number of most recent checks looked at (assumption)
PATTERN_MIN_REJECTIONS = 3       # PDF: 3 or more rejections with the same tag


# ---------------------------------------------------------------- workflow
def plan_checks(stage: str, first_article_done: bool, day: int, daily_sample_size: int | None) -> list[dict]:
    """What must be checked for a stage team on a day. The daily sample size is NOT given in the PDF, so it must be supplied (no default)."""
    if stage not in STAGES:
        raise ValueError(f"stage must be one of {STAGES}")
    plan = []
    if not first_article_done:
        plan.append({"kind": "first_article", "pieces": 2, "stage": stage, "day": day})
    if daily_sample_size is not None:
        if not isinstance(daily_sample_size, int) or daily_sample_size <= 0:
            raise ValueError("daily_sample_size must be a positive whole number")
        plan.append({"kind": "daily_sample", "pieces": daily_sample_size, "stage": stage, "day": day})
    return plan


def build_quality_payload(team_id: str, day: int, sample_size: int, defects: int, defect_tag: str | None,
                          cause_code: str | None, photo_url: str | None, first_article: bool, decided_by: str) -> dict:
    """Body for POST /api/quality-checks using the quality_checks fields in PDF 4.6. `decided_by` must be a human (leader) id."""
    errors = []
    if not team_id:
        errors.append("team_id required")
    if not isinstance(sample_size, int) or sample_size <= 0:
        errors.append("sample_size must be a positive whole number")
    if not isinstance(defects, int) or defects < 0 or (isinstance(sample_size, int) and defects > sample_size):
        errors.append("defects must be a whole number between 0 and sample_size")
    if defects:
        if defect_tag not in DEFECT_TAGS:
            errors.append(f"defect_tag must be one of {DEFECT_TAGS} when there are defects")
        if cause_code not in CAUSE_CODES:
            errors.append(f"cause_code must be one of {CAUSE_CODES} when there are defects (the leader chooses it)")
    if not isinstance(first_article, bool):
        errors.append("first_article must be true or false")
    if not decided_by or str(decided_by).lower() in {"model", "ai", "agent", "lyzr"}:
        errors.append("decided_by must be the leader's member id: humans make the final quality decision")
    if errors:
        raise ValueError("; ".join(errors))
    return {"team_id": team_id, "day": day, "sample_size": sample_size, "defects": defects, "defect_tag": defect_tag if defects else None,
            "cause_code": cause_code if defects else None, "photo_url": photo_url, "first_article": first_article, "decided_by": decided_by}


# ---------------------------------------------------------------- structured model response
def validate_result(obj) -> dict:
    """Checks the model reply is exactly {count, issues, confidence}. Raises ValueError otherwise (caller routes to the leader)."""
    if not isinstance(obj, dict):
        raise ValueError("result must be an object")
    missing = [k for k in ("count", "issues", "confidence") if k not in obj]
    if missing:
        raise ValueError(f"result missing: {missing}")
    count, issues, conf = obj["count"], obj["issues"], obj["confidence"]
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError("count must be a whole number >= 0")
    if not isinstance(issues, list) or not all(isinstance(i, str) for i in issues):
        raise ValueError("issues must be a list of tags (text)")
    if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0 <= conf <= 1:
        raise ValueError("confidence must be a number from 0 to 1")
    return {"count": count, "issues": [i if i in DEFECT_TAGS else "other" for i in issues], "confidence": float(conf)}


def route_result(raw, expected_count: int | None = None, threshold: float = DEFAULT_CONFIDENCE_THRESHOLD) -> dict:
    """Decide who looks next. NEVER auto-accepts or rejects: the leader always records the final decision.
    route: 'leader_review' (low confidence, invalid reply, or count mismatch) | 'assist_ready' (leader still decides)."""
    try:
        res = validate_result(raw)
    except ValueError as e:
        return {"route": "leader_review", "reasons": [f"invalid_model_reply: {e}"], "result": None}
    reasons = []
    if res["confidence"] < threshold:
        reasons.append("low_confidence")
    if expected_count is not None and res["count"] != expected_count:
        reasons.append("count_mismatch")        # simple code comparison, no model involved
    if res["issues"]:
        reasons.append("issues_reported")
    route = "leader_review" if ("low_confidence" in reasons or "count_mismatch" in reasons) else "assist_ready"
    return {"route": route, "reasons": reasons, "result": res, "threshold": threshold}


# ---------------------------------------------------------------- pattern flag (deterministic)
def detect_pattern(checks: list[dict], window: int = DEFAULT_PATTERN_WINDOW, min_rejections: int = PATTERN_MIN_REJECTIONS) -> list[dict]:
    """Flags a stage team when `min_rejections`+ rejected pieces share one defect_tag within its most recent `window` checks.
    Counts the `defects` field of quality_checks rows (pieces rejected). Per TEAM, never per member. Code decides, the model never does."""
    by_team: dict[str, list[dict]] = {}
    for c in checks:
        by_team.setdefault(c["team_id"], []).append(c)
    flags = []
    for team_id, rows in by_team.items():
        recent = sorted(rows, key=lambda r: (r["day"], r.get("seq", 0)), reverse=True)[:window]
        tally: dict[str, int] = {}
        for r in recent:
            if r.get("defects", 0) > 0 and r.get("defect_tag"):
                tally[r["defect_tag"]] = tally.get(r["defect_tag"], 0) + r["defects"]
        for tag, n in sorted(tally.items()):
            if n >= min_rejections:
                flags.append({"team_id": team_id, "defect_tag": tag, "rejections": n, "window_checks": len(recent), "event": "quality_flag"})
    return flags


def summary_prompt(flag: dict) -> str:
    """Optional: text for a model to SUMMARISE a flag the code already raised. The model must not add or change numbers."""
    return (f"Write one plain sentence for an SHG leader. Facts (do not change any number): the {flag['team_id']} team had "
            f"{flag['rejections']} rejected pieces tagged '{flag['defect_tag']}' in its last {flag['window_checks']} checks. "
            "Suggest re-checking this stage before more material is cut. Do not mention money or blame any person.")


# ---------------------------------------------------------------- photo check adapters
def build_prompt(checklist=CHECKLIST) -> str:
    items = "\n".join(f"- {c['id']}: {c['label']}" for c in checklist)
    tags = ", ".join(DEFECT_TAGS)
    return (
        "You assist a team leader. Image 1 is the buyer's reference sample. Image 2 is today's sample from a stage team.\n"
        f"Compare image 2 with image 1 on this checklist:\n{items}\n"
        "You can only help with: counting pieces, colour mismatch, a missing button, and gross errors. Do NOT judge stitch quality.\n"
        f"Reply with JSON only, no other text: {{\"count\": whole number of pieces visible, \"issues\": [tags from: {tags}], "
        "\"confidence\": number from 0 to 1}}. Use an empty list if you see no issue. "
        "Never mention money, wages, deductions or who is to blame. A human makes the decision."
    )


def parse_model_reply(text: str) -> dict:
    """Extracts the JSON object from a model reply (strips code fences). Raises ValueError if it cannot."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise ValueError("no JSON object in reply")
    return json.loads(m.group(0))


class NotConfigured(RuntimeError):
    pass


class LyzrImageAdapter:
    """Use ONLY if Person 2's Day 1 test confirms Lyzr agents accept images. Not implemented here: no Lyzr call was available to test,
    and Person 2 owns the Lyzr agent configuration. Raises so nothing silently pretends to work."""
    def check(self, reference_photo, sample_photo, checklist=CHECKLIST, expected_count: int | None = None):
        raise NotConfigured("Lyzr image input is not confirmed (Person 2 feasibility test pending). Use DirectMultimodalAdapter.")


class DirectMultimodalAdapter:
    """Direct multimodal model call. `model_call(prompt: str, images: list[bytes|str]) -> str` is supplied by you (any provider);
    no vendor SDK or key is included in this project."""
    def __init__(self, model_call: Callable[[str, list], str], threshold: float = DEFAULT_CONFIDENCE_THRESHOLD):
        self.model_call, self.threshold = model_call, threshold

    def check(self, reference_photo, sample_photo, checklist=CHECKLIST, expected_count: int | None = None) -> dict:
        try:
            reply = self.model_call(build_prompt(checklist), [reference_photo, sample_photo])
            raw = parse_model_reply(reply)
        except Exception as e:  # any failure goes to the leader, never a guess
            return {"route": "leader_review", "reasons": [f"model_call_failed: {e}"], "result": None}
        return route_result(raw, expected_count, self.threshold)
