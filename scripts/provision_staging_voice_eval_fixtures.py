"""Add isolated, synthetic fixtures needed for the Lyzr voice evaluation matrix.

This is additive and idempotent: it never resets the staging database and it
refuses to run unless explicitly pointed at a Render Postgres DB in staging.
Generated PINs are printed once; only salted hashes are stored.
"""
import argparse
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import urlsplit


def new_pin(length: int) -> str:
    low = 10 ** (length - 1)
    return str(secrets.randbelow(9 * low) + low)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-staging", action="store_true",
                        help="confirm this targets the isolated staging database")
    parser.add_argument("--pin-length", type=int, choices=range(4, 9), default=6)
    parser.add_argument("--rotate-evaluation-pins", action="store_true",
                        help="reset lockout and rotate only the two evaluation-member PINs")
    args = parser.parse_args()

    if not args.confirm_staging:
        parser.error("pass --confirm-staging after checking the Render staging database")
    if os.getenv("SAKHI_ENVIRONMENT", "").lower() != "staging":
        parser.error("SAKHI_ENVIRONMENT must be exactly 'staging'")
    database_url = os.getenv("SAKHI_DATABASE_URL", "")
    if not database_url.startswith(("postgres://", "postgresql://")):
        parser.error("SAKHI_DATABASE_URL must be the staging Render Postgres URL")
    if not (urlsplit(database_url).hostname or "").endswith(".render.com"):
        parser.error("database host must be a Render Postgres host (*.render.com)")

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app.database import Base, SessionLocal, engine
    from app.models import Attendance, Member, Order, Payout, Team, TeamMember
    from app.routers.voice_security import hash_pin

    primary_id = "lyzr-staging-voice-001"
    order_id = "lyzr-staging-test-order"
    team_id = "team-staging-cutting"
    regular_id = "lyzr-staging-voice-member-002"
    lockout_id = "lyzr-staging-lockout-001"
    earnings_id = "lyzr-staging-earnings-001"
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    generated: dict[str, str] = {}
    try:
        if not db.get(Member, primary_id) or not db.get(Order, order_id) or not db.get(Team, team_id):
            parser.error("run scripts/provision_staging_voice_member.py first")

        for member_id, name, role in (
            (regular_id, "Lyzr Evaluation Member", "member"),
            (lockout_id, "Lyzr Lockout Evaluation", "member"),
            (earnings_id, "Lyzr Earnings Evaluation", "member"),
        ):
            member = db.get(Member, member_id)
            if member is None:
                pin = new_pin(args.pin_length)
                member = Member(id=member_id, name=name, pin_hash=hash_pin(pin),
                                language="en", role=role, consent_voice=False,
                                pin_failures=0, pin_locked=False)
                db.add(member)
                generated[member_id] = pin
            elif args.rotate_evaluation_pins:
                pin = new_pin(args.pin_length)
                member.pin_hash = hash_pin(pin)
                member.pin_failures = 0
                member.pin_locked = False
                member.consent_voice = False
                generated[member_id] = pin

            if member_id in {regular_id, earnings_id} and not db.query(TeamMember).filter_by(
                    member_id=member_id, team_id=team_id).first():
                db.add(TeamMember(member_id=member_id, team_id=team_id, role="member",
                                  from_day=1, to_day=12, is_helper=False))

        # Materialize all referenced members and team assignments before
        # creating dependent earnings rows. SQLAlchemy may otherwise flush
        # Attendance before the new Member because the FK dependency is not
        # represented as an ORM relationship.
        db.flush()

        # Keep positive earnings fixtures on a separate account so existing
        # primary-member entries and real evaluation results remain untouched.
        if not db.get(Attendance, "lyzr-staging-eval-attendance"):
            db.add(Attendance(id="lyzr-staging-eval-attendance", member_id=earnings_id,
                              team_id=team_id, day=12, hours=450,
                              source="synthetic_evaluation_fixture", status="approved",
                              flags={"synthetic": True}))
        if not db.get(Payout, "lyzr-staging-eval-payout"):
            db.add(Payout(id="lyzr-staging-eval-payout", member_id=earnings_id,
                          wage_run="zz-lyzr-staging-evaluation", gross=5000,
                          retention=250, liability=0, net=4750, surplus_share=250,
                          status="approved"))

        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    print("Synthetic evaluation fixtures are ready in staging only.")
    print("The earnings test member has 4.5 approved synthetic hours and an approved synthetic payout.")
    print("Expected synthetic earnings: Rs 5,000; expected last payout: Rs 4,750.")
    print(f"Regular-member test ID: {regular_id}")
    print(f"Lockout test ID: {lockout_id}")
    print(f"Earnings test ID: {earnings_id}")
    if generated:
        print("New/rotated PINs (shown once; do not save in the repository):")
        for member_id, pin in generated.items():
            print(f"{member_id}: {pin}")
    else:
        print("PINs were unchanged; use the PINs recorded when these fixtures were first provisioned.")
    print("Do not use these synthetic records as real wage or participant data.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
