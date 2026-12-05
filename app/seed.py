"""Canonical Section 5 demo seed and reset helpers."""
from app.models import Member, MemberSkill, Order, Stage, Team, TeamMember, DailyTarget
from app.routers.voice_security import hash_pin

MEMBERS = [
    ("1", "Meena", "member", [("stitching", 3), ("finishing", 3)]),
    ("2", "Sunita", "team_lead", [("stitching", 5)]),
    ("3", "Rekha", "member", [("stitching", 9)]),
    ("4", "Lakshmi", "member", [("stitching", 4)]),
    ("5", "Kavita", "member", [("stitching", 6), ("finishing", 6)]),
    ("6", "Savitri", "member", [("stitching", 3)]),
    ("7", "Radha", "team_lead", [("cutting", 2)]),
    ("8", "Geeta", "member", [("cutting", 3), ("finishing", 3)]),
    ("9", "Anita", "team_lead", [("finishing", 4)]),
    ("10", "Pooja", "member", [("finishing", 5)]),
]


def reset_seed(db):
    """Reset all prototype state and restore the shared demo order and teams."""
    from app.database import Base
    Base.metadata.drop_all(bind=db.get_bind())
    Base.metadata.create_all(bind=db.get_bind())

    for member_id, name, role, skills in MEMBERS:
        # Demo PINs 1001–1010 correspond to member IDs 1–10. Change these
        # before any non-demo use; only salted hashes are stored.
        pin = f"{1000 + int(member_id):04d}"
        db.add(Member(id=member_id, name=name, pin_hash=hash_pin(pin), language="en",
                      role=role, consent_voice=False, pin_failures=0, pin_locked=False))
        for stage, defect_rate in skills:
            db.add(MemberSkill(member_id=member_id, stage=stage, skill_level=1, defect_rate=defect_rate))

    order_id = "order-school-shirts"
    db.add(Order(
        id=order_id, buyer="Little Scholars School", item="school uniform shirts",
        qty=200, deadline_day=12, current_day=0, status="draft", materials_unit=145,
        offer=230, quote=280, payment_terms="A", checklist=[
            "collar stitching", "buttons", "size label", "colour match", "packing",
        ],
    ))
    stage_data = [
        ("cutting", 12, 1, 4, 50, ["7", "8"], "7"),
        ("stitching", 70, 3, 10, 25, ["1", "2", "3", "4", "5", "6"], "2"),
        ("finishing", 13, 5, 12, 25, ["9", "10"], "9"),
    ]
    for name, rate, start, end, target, people, lead in stage_data:
        team_id = f"team-{name}"
        db.add(Stage(id=f"stage-{name}", order_id=order_id, stage=name, qty=200,
                     piece_rate=rate, start_day=start, end_day=end, base_daily_target=target))
        db.add(Team(id=team_id, order_id=order_id, stage=name))
        for member_id in people:
            is_helper = member_id in {"5", "6"} and name == "stitching"
            db.add(TeamMember(member_id=member_id, team_id=team_id,
                               role="team_lead" if member_id == lead else "member",
                               from_day=1 if is_helper else start,
                               to_day=start - 1 if is_helper else end,
                               is_helper=is_helper))
        for day in range(start, end + 1):
            db.add(DailyTarget(team_id=team_id, day=day, base_target=target,
                               carry_over=0, total_target=target, actual_approved=0))
    db.commit()
    return {"ok": True, "seed": "section-5-v1", "members": len(MEMBERS), "orders": 1,
            "order_id": order_id, "teams": 3}
