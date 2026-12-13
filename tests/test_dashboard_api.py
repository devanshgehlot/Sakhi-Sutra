"""Read-only dashboard endpoints expose existing backend records."""
import unittest
import os

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import (AgentTrace, CallLog, Event, Member, Order, Payout,
                        QualityCheck, Team, TeamMember)
from app.routers.api import (agent_traces, calls, complete_voice_callback,
                             list_quality_checks, report, today_queue)


class DashboardReadEndpointsTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add(Order(id="order-a", buyer="Buyer", item="Shirts", qty=10,
                          deadline_day=4, materials_unit=2))
        self.db.add(Team(id="team-a", order_id="order-a", stage="stitching"))
        self.db.add(Member(id="member-a", name="Meena"))
        self.db.add(TeamMember(member_id="member-a", team_id="team-a", role="team_lead"))
        self.db.add(CallLog(id="call-a", member_id="member-a", language="en",
            steps_taken=["verify"], transcript_ref=None, outcome="verified"))
        self.db.add(QualityCheck(id="quality-a", team_id="team-a", day=1,
            sample_size=10, defects=1, decided_by="leader"))
        self.db.add(AgentTrace(id="trace-a", agent="recovery_agent",
            inputs={"order_id": "order-a"}, tool_calls=[], output={"ok": True},
            validator_result="{}"))
        self.db.add(AgentTrace(id="trace-other", agent="recovery_agent",
            inputs={"order_id": "other"}, tool_calls=[], output={}, validator_result="{}"))
        self.db.commit()

    def tearDown(self):
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_calls_returns_persisted_event_contract_and_no_recording_claim(self):
        result = calls(limit=10, db=self.db, identity={"role": "leader"})
        self.assertFalse(result["stub"])
        self.assertEqual(result["calls"][0]["member_name"], "Meena")
        self.assertEqual(result["calls"][0]["steps_taken"], ["verify"])
        self.assertIsNone(result["calls"][0]["transcript_ref"])

    def test_quality_and_trace_reads_are_scoped_to_order(self):
        quality = list_quality_checks(order_id="order-a", limit=10, db=self.db,
                                      identity={"role": "leader"})
        traces = agent_traces(order_id="order-a", limit=10, db=self.db,
                              identity={"role": "leader"})
        self.assertEqual(quality["checks"][0]["stage"], "stitching")
        self.assertEqual([row["id"] for row in traces["traces"]], ["trace-a"])

    def test_reads_validate_limits_and_unknown_orders(self):
        with self.assertRaises(HTTPException) as invalid:
            calls(limit=0, db=self.db, identity={"role": "leader"})
        self.assertEqual(invalid.exception.status_code, 422)
        with self.assertRaises(HTTPException) as missing:
            agent_traces(order_id="missing", limit=10, db=self.db,
                         identity={"role": "leader"})
        self.assertEqual(missing.exception.status_code, 404)

    def test_voice_callback_is_queued_and_leader_can_complete_it(self):
        self.db.add(CallLog(id="callback-a", member_id="member-a", language="en",
            steps_taken=["callback_requested"], outcome="callback_requested"))
        self.db.commit()

        result = today_queue("order-a", limit=5, db=self.db, identity={"role": "leader"})
        item = next(row for row in result["items"] if row["kind"] == "callback_request")
        self.assertEqual(item["evidence"]["member_name"], "Meena")
        self.assertEqual(item["actions"][0]["path"],
                         "/api/calls/callback-a/callback-complete?order_id=order-a")

        completed = complete_voice_callback("callback-a", "order-a", db=self.db,
                                             identity={"role": "leader"})
        self.assertEqual(completed["status"], "callback_completed")
        self.assertEqual(self.db.query(Event).filter_by(type="callback_completed").count(), 1)
        refreshed = today_queue("order-a", limit=5, db=self.db, identity={"role": "leader"})
        self.assertFalse(any(row["kind"] == "callback_request" for row in refreshed["items"]))

    def test_report_download_uses_saved_settlement_without_mutating_it(self):
        self.db.add(Event(type="wage_run", order_id="order-a", payload={
            "wage_run": "order-a-week-1", "stage_pools": {"stitching": 100},
            "unallocated_stage_pools": {"stitching": 100}, "surplus_total": None,
        }))
        self.db.add(Payout(id="payout-a", member_id="member-a", wage_run="order-a-week-1",
            gross=0, retention=0, liability=0, net=0, surplus_share=0, status="draft"))
        self.db.commit()
        before = self.db.query(Event).count()
        identity = {"role": "leader", "sub": "leader"}

        for fmt, magic in (("xlsx", b"PK"), ("pdf", b"%PDF")):
            response = report("order-a", fmt, db=self.db, identity=identity)
            try:
                with open(response.path, "rb") as stream:
                    self.assertTrue(stream.read(4).startswith(magic))
                self.assertEqual(response.headers["content-disposition"].split("filename=")[1].strip('"'),
                                 f"order-a_backend_report.{fmt}")
            finally:
                if os.path.exists(response.path):
                    os.unlink(response.path)
        self.assertEqual(self.db.query(Event).count(), before)

    def test_report_requires_saved_payouts(self):
        with self.assertRaises(HTTPException) as missing:
            report("order-a", "xlsx", db=self.db, identity={"role": "leader"})
        self.assertEqual(missing.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
