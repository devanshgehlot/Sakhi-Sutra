"""Create a one-time Lyzr voice test member in the isolated Render staging DB.

Run from a trusted machine after setting SAKHI_ENVIRONMENT=staging and
SAKHI_DATABASE_URL to the staging database's external connection string.
The generated PIN is shown once and only its salted hash is stored.
"""
import argparse
import os
import secrets
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-staging", action="store_true",
                        help="confirm that this command targets the separate staging database")
    parser.add_argument("--rotate-pin", action="store_true",
                        help="rotate the PIN for the existing dedicated test member instead of creating fixtures")
    parser.add_argument("--pin-length", type=int, choices=range(4, 9), default=8,
                        help="generated PIN length (4 through 8 digits; default: 8)")
    args = parser.parse_args()

    if not args.confirm_staging:
        parser.error("pass --confirm-staging after checking the Render service/database name")
    if os.getenv("SAKHI_ENVIRONMENT", "").lower() != "staging":
        parser.error("SAKHI_ENVIRONMENT must be exactly 'staging'")
    database_url = os.getenv("SAKHI_DATABASE_URL", "")
    if not database_url.startswith(("postgres://", "postgresql://")):
        parser.error("SAKHI_DATABASE_URL must be the staging Render Postgres URL")
    from urllib.parse import urlsplit
    host = urlsplit(database_url).hostname or ""
    if not host.endswith(".render.com"):
        parser.error("database host must be a Render Postgres host (*.render.com)")

    # Import only after environment checks so the app cannot accidentally bind
    # to the local default database before staging credentials are selected.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app.database import Base, SessionLocal, engine
    from app.models import DailyTarget, Member, Order, Stage, Team, TeamMember
    from app.routers.voice_security import hash_pin

    member_id = "lyzr-staging-voice-001"
    order_id = "lyzr-staging-test-order"
    team_id = "team-staging-cutting"
    Base.metadata.create_all(bind=engine)
    lower = 10 ** (args.pin_length - 1)
    pin = str(secrets.randbelow(9 * lower) + lower)
    db = SessionLocal()
    try:
        existing_member = db.get(Member, member_id)
        if args.rotate_pin:
            if not existing_member:
                parser.error("dedicated staging member not found; refusing to create a duplicate")
            existing_member.pin_hash = hash_pin(pin)
            existing_member.pin_failures = 0
            existing_member.pin_locked = False
            existing_member.consent_voice = False
        else:
            if existing_member or db.get(Order, order_id) or db.get(Team, team_id):
                parser.error("the dedicated staging fixture already exists; use --rotate-pin to change only its PIN")
            db.add(Member(id=member_id, name="Lyzr Integration Test", pin_hash=hash_pin(pin),
                          language="en", role="team_lead", consent_voice=False,
                          pin_failures=0, pin_locked=False))
            db.add(Order(id=order_id, buyer="Staging Test Buyer", item="voice test pieces",
                         qty=10, deadline_day=12, current_day=0, status="in_progress",
                         materials_unit=0, offer=0, quote=0, payment_terms="A", checklist=[]))
            db.flush()
            db.add(Stage(id="stage-staging-cutting", order_id=order_id, stage="cutting",
                         qty=10, piece_rate=1, start_day=1, end_day=12, base_daily_target=1))
            db.add(Team(id=team_id, order_id=order_id, stage="cutting"))
            db.flush()
            db.add(TeamMember(member_id=member_id, team_id=team_id, role="team_lead",
                              from_day=1, to_day=12, is_helper=False))
            for day in range(1, 13):
                db.add(DailyTarget(team_id=team_id, day=day, base_target=1,
                                   carry_over=0, total_target=1, actual_approved=0))
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    print("Staging voice test credentials (shown once):")
    print(f"member_id: {member_id}")
    print(f"PIN: {pin}")
    if not args.rotate_pin:
        print(f"team_id: {team_id}")
        print(f"order_id: {order_id}")
    print("Use these only with the sakhi-sutra-api-staging service.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
