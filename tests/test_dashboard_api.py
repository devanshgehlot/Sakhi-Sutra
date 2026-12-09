"""Read-only dashboard endpoints expose existing backend records."""
import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import AgentTrace, CallLog, Member, Order, QualityCheck, Team
from app.routers.api import agent_traces, calls, list_quality_checks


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


if __name__ == "__main__":
    unittest.main()
