"""Voice OpenAPI contract and member-scoped API behavior."""
import unittest
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.main import voice_openapi
from app.models import Attendance, Member, Order, Team, TeamMember
from app.routers.voice import (CallbackRequest, DisputeRequest, LogHoursRequest,
                               ReportCountRequest, callback, log_hours, message,
                               open_dispute, report_count, _session_member)
from app.routers.voice_security import hash_pin, issue_session


class VoiceApiContractTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.member = Member(id="1", name="Meena", role="team_lead", pin_hash=hash_pin("1234"))
        self.other = Member(id="2", name="Sunita", role="member", pin_hash=hash_pin("1235"))
        self.order = Order(id="order-a", buyer="Buyer", item="Shirts", qty=12,
                           deadline_day=6, current_day=2, materials_unit=10)
        self.team = Team(id="team-a", order_id="order-a", stage="stitching")
        self.assignment = TeamMember(member_id="1", team_id="team-a", role="team_lead",
                                     from_day=1, to_day=6, is_helper=False)
        self.db.add_all([self.member, self.other, self.order, self.team, self.assignment])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_openapi_uses_appendix_a_operations_absolute_server_auth_and_responses(self):
        spec = voice_openapi()
        self.assertEqual(spec["servers"][0]["url"], "https://sakhi-sutra-api.onrender.com/voice")
        expected = {
            ("/verify", "post"): "verify_member",
            ("/message", "get"): "get_message",
            ("/log-hours", "post"): "log_hours",
            ("/report-count", "post"): "report_count",
            ("/dispute", "post"): "open_dispute",
            ("/callback", "post"): "request_callback",
        }
        for (path, method), operation_id in expected.items():
            operation = spec["paths"][path][method]
            self.assertEqual(operation["operationId"], operation_id)
            self.assertTrue(operation.get("security"))
            self.assertIn("200", operation["responses"])
            self.assertIn("schema", operation["responses"]["200"]["content"]["application/json"])
        self.assertIn("SakhiApiKey", spec["components"]["securitySchemes"])
        self.assertEqual(spec["paths"]["/verify"]["post"]["security"], [{"SakhiApiKey": []}])
        protected = spec["paths"]["/message"]["get"]
        self.assertEqual(protected["security"], [{"SakhiApiKey": []}])
        session_parameter = next(p for p in protected["parameters"]
                                 if p["name"] == "X-Voice-Session")
        self.assertEqual(session_parameter["in"], "header")
        self.assertTrue(session_parameter["required"])
        self.assertFalse(any(p.get("name") == "X-Voice-Session"
                             for p in spec["paths"]["/consent"]["post"].get("parameters", [])))
        self.assertEqual(spec["components"]["schemas"]["VerifyRequest"]["required"],
                         ["member_id", "pin", "consent_token"])
        hour_schema = spec["components"]["schemas"]["LogHoursRequest"]["properties"]["hours"]
        self.assertEqual(hour_schema["type"], "number")
        self.assertEqual(spec["components"]["schemas"]["LogHoursRequest"]["required"],
                         ["member_id", "team_id", "hours", "read_back_confirmed"])

    def test_decimal_hours_are_converted_exactly_to_storage_hundredths(self):
        request = LogHoursRequest(member_id="1", team_id="team-a", hours=Decimal("4.5"),
                                  read_back_confirmed=True)
        result = log_hours(request, self.member, self.db)
        saved = self.db.query(Attendance).one()
        self.assertEqual(saved.hours, 450)
        self.assertEqual(result["hours_hundredths"], 450)
        self.assertEqual(result["hours"], Decimal("4.5"))
        with self.assertRaises(ValueError):
            LogHoursRequest(member_id="1", team_id="team-a", hours=Decimal("4.567"),
                            read_back_confirmed=True)

    def test_protected_voice_requests_reject_another_members_id(self):
        with self.assertRaises(HTTPException) as denied:
            message("2", "my_hours", "en", self.member, self.db)
        self.assertEqual(denied.exception.status_code, 403)

        for handler, payload in (
            (log_hours, LogHoursRequest(member_id="2", team_id="team-a", hours=Decimal("4.5"), read_back_confirmed=True)),
            (report_count, ReportCountRequest(member_id="2", team_id="team-a", qty=5, read_back_confirmed=True)),
            (open_dispute, DisputeRequest(member_id="2", note="private")),
            (callback, CallbackRequest(member_id="2")),
        ):
            with self.subTest(handler=handler.__name__):
                with self.assertRaises(HTTPException) as denied:
                    handler(payload, self.member, self.db)
                self.assertEqual(denied.exception.status_code, 403)

    def test_session_auth_logs_presence_and_validity_without_token(self):
        token = issue_session(self.member.id, self.member.role)
        with self.assertLogs("sakhi.voice.auth", level="INFO") as captured:
            result = _session_member(token, self.db)
        self.assertEqual(result.id, self.member.id)
        log_text = "\n".join(captured.output)
        self.assertIn("header_present=True", log_text)
        self.assertIn("token_valid=True", log_text)
        self.assertNotIn(token, log_text)


if __name__ == "__main__":
    unittest.main()
