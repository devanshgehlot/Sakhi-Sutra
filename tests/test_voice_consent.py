"""Consent must be recorded before a member PIN can be verified."""
import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import CallLog, Member, Order, Team, TeamMember
from app.routers.voice import ConsentRequest, VerifyRequest, consent, verify
from app.routers.voice_security import hash_pin


class VoiceConsentTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add(Member(id="1", name="Meena", role="member", pin_hash=hash_pin("1234")))
        self.db.add(Order(id="order-a", buyer="Buyer", item="Shirts", qty=12,
                          deadline_day=6, current_day=2, materials_unit=10))
        self.db.add(Team(id="team-a", order_id="order-a", stage="stitching"))
        self.db.add(TeamMember(member_id="1", team_id="team-a", role="team_lead",
                               from_day=1, to_day=6, is_helper=False))
        self.db.commit()

    def tearDown(self):
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_decline_is_logged_without_member_lookup_or_consent_token(self):
        result = consent(ConsentRequest(accepted=False), self.db)
        row = self.db.query(CallLog).one()
        self.assertFalse(result["consent_given"])
        self.assertIsNone(result["consent_token"])
        self.assertIsNone(row.member_id)
        self.assertEqual(row.outcome, "consent_declined")
        with self.assertRaises(HTTPException) as denied:
            verify(VerifyRequest(member_id="1", pin="1234", consent_token="not-a-valid-consent-token"), self.db)
        self.assertEqual(denied.exception.status_code, 403)

    def test_accepted_consent_is_bound_to_successful_pin_and_used_once(self):
        result = consent(ConsentRequest(accepted=True), self.db)
        row = self.db.query(CallLog).one()
        self.assertIsNone(row.member_id)
        self.assertEqual(row.outcome, "consent_accepted")
        verified = verify(VerifyRequest(member_id="1", pin="1234",
            consent_token=result["consent_token"]), self.db)
        self.assertTrue(verified["consent_recorded"])
        self.assertEqual(verified["team_id"], "team-a")
        self.assertEqual(verified["teams"][0]["role"], "team_lead")
        self.assertTrue(self.db.get(Member, "1").consent_voice)
        self.assertEqual(row.member_id, "1")
        self.assertEqual(row.outcome, "consent_accepted_and_verified")
        with self.assertRaises(HTTPException) as replay:
            verify(VerifyRequest(member_id="1", pin="1234",
                consent_token=result["consent_token"]), self.db)
        self.assertEqual(replay.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
