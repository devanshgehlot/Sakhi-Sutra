"""Connects the quality-check module to Person 1's backend (verified against api-contract.md and app/routers/api.py).

What the backend actually offers: ONE write route, POST /api/quality-checks (leader session, body {"data": {...}}), and the Today queue
(GET /api/orders/{id}/today), which lists checks that had defects as `quality_flag` cards. There is NO photo-evaluation endpoint (none is
invented here), NO route to list past checks, and NO route to queue a "needs leader review" item.
Humans decide: the server stamps `decided_by` from the leader session, and the photo model never sets a cause code or a deduction.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "integration"))
import quality_check as q  # noqa: E402
import sakhi_client as sc  # noqa: E402


def seed_team_id(stage: str) -> str:
    """Team ids in Person 1's seed are 'team-<stage>' (app/seed.py). That is a seed convention, not a guarantee: prefer ids from the API."""
    if stage not in q.STAGES:
        raise ValueError(f"stage must be one of {q.STAGES}")
    return f"team-{stage}"


def checklist_from_order(order: dict) -> list[dict]:
    """Maps the order's checklist (GET /api/orders/{id}) onto the five-point checklist. Raises if the backend list differs from the five points."""
    norm = lambda s: " ".join(str(s).lower().replace("_", " ").split())
    by_label = {norm(c["label"]): c for c in q.CHECKLIST}
    got = [norm(x) for x in order.get("checklist", [])]
    if sorted(got) != sorted(by_label):
        raise ValueError(f"order checklist {got} differs from the five-point checklist {sorted(by_label)}")
    return [by_label[g] for g in got]


def to_backend_body(payload: dict) -> dict:
    """quality_check.build_quality_payload output -> the backend body. `decided_by` is dropped on purpose: the server derives it from the leader session."""
    if not payload.get("decided_by"):
        raise ValueError("a human decided_by is required before anything is sent")
    return {k: v for k, v in payload.items() if k != "decided_by"}


def record_quality_check(client: sc.SakhiClient, leader_token: str, payload: dict) -> dict:
    """Sends a leader-confirmed check. Raises on a stub reply or an echo that does not match what was sent (never assume success)."""
    body = to_backend_body(payload)
    r = client.post_quality_check(leader_token, body)
    if r.get("stub") is not False:
        raise sc.ApiError(200, "backend marked the quality-check response as a stub: it was not stored")
    for key in ("team_id", "sample_size", "defects"):
        if r.get(key) != body[key]:
            raise sc.ApiError(200, f"backend echoed {key}={r.get(key)!r}, expected {body[key]!r}")
    return r


def evaluate_for_leader(adapter, order: dict, reference_photo, sample_photo, expected_count: int | None = None) -> dict:
    """Runs the photo adapter with the ORDER'S five-point checklist and returns the routing decision (count, issues, confidence, route).
    Low confidence, an invalid reply or a count mismatch gives route 'leader_review'. Nothing is written to the backend here: only a human-confirmed
    check is recorded (record_quality_check). The backend has no pending-review queue, so showing this to the leader is Person 3's UI (see CHANGELOG)."""
    checklist = checklist_from_order(order)
    return adapter.check(reference_photo, sample_photo, checklist, expected_count=expected_count)


def history_from_today(today: dict) -> dict:
    """Turns quality_flag cards from GET /api/orders/{id}/today into check rows. LIMITATIONS: only checks with defects appear, and the queue is capped
    (limit 5), so `complete` is False when has_more is true. A proper GET /api/quality-checks is needed from Person 1."""
    rows = []
    for item in today.get("items", []):
        if item.get("kind") != "quality_flag":
            continue
        ev = item.get("evidence", {})
        rows.append({"team_id": item.get("team_id"), "day": item.get("day") or 0, "defects": ev.get("defects", 0),
                     "defect_tag": ev.get("defect_tag"), "sample_size": ev.get("sample_size", 0), "cause_code": ev.get("cause_code")})
    return {"rows": rows, "complete": not today.get("has_more", False)}


def pattern_flags_from_today(today: dict, window: int = q.DEFAULT_PATTERN_WINDOW) -> dict:
    """Deterministic 3-or-more-same-tag rule on whatever the Today queue exposes. The model never decides this."""
    h = history_from_today(today)
    notes = [] if h["complete"] else ["Today queue is capped: more items exist than were returned, so this pattern check may be incomplete."]
    notes.append("Only checks with defects are visible; the window counts recent defect checks, not all checks.")
    return {"flags": q.detect_pattern(h["rows"], window=window), "complete": h["complete"], "notes": notes}
