"""Read-only dashboard endpoints expose existing backend records."""
import unittest
import os

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import AgentTrace, CallLog, Event, Member, Order, Payout, QualityCheck, Team
from app.routers.api import agent_traces, calls, list_quality_checks, report


class DashboardReadEndpointsTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add(Order(id="order-a", buyer="Buyer", item="Shirts", qty=10,
                          deadline_day=4, materials_unit=2))
        self.db.add(Team(id="team-a", order_id="order-a", stage="stitching"))
        self.db.add(Member(id="member-a", name="Meena"))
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
