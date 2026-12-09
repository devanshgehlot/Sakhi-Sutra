"""Database adapter and read-only Recovery tool integration tests."""
import unittest
from unittest.mock import patch
import json

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.agent_traces import run_and_trace_recovery_agent
from app.config import settings
from app.database import Base
from app.models import (AgentTrace, DailyTarget, Member, MemberSkill, Order,
                        Proposal, QualityCheck, Stage, Team, TeamEntry, TeamMember)
from app.routers.api import agent_recovery_proposal, risk as risk_route
from app.routers.agent_tools import SimulateOptionRequest, get_shortfall, simulate_option
from app.risk_context import load_team_risk_context


class RiskToolIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add(Order(id="order-test", buyer="Buyer", item="Shirts", qty=200,
                          deadline_day=12, current_day=6, materials_unit=145))
        self.db.add(Stage(id="stage-stitching", order_id="order-test", stage="stitching",
                          qty=200, piece_rate=70, start_day=3, end_day=10,
                          base_daily_target=25))
        self.db.add(Team(id="team-stitching", order_id="order-test", stage="stitching"))
        counts = {3: 22, 4: 20, 5: 21, 6: 21}
        for day, qty in counts.items():
            self.db.add(TeamEntry(id=f"entry-{day}", team_id="team-stitching", day=day,
                qty=qty, reported_by="lead", source="leader", status="approved"))
        for member_id in ("1", "2", "3", "4"):
            self.db.add(Member(id=member_id, name=f"Member {member_id}", role="member"))
            self.db.add(TeamMember(member_id=member_id, team_id="team-stitching",
                role="member", from_day=3, to_day=10, is_helper=False))
        for member_id in ("5", "6"):
            self.db.add(Member(id=member_id, name=f"Member {member_id}", role="member"))
            self.db.add(MemberSkill(member_id=member_id, stage="stitching",
                skill_level=1, defect_rate=0))
            self.db.add(TeamMember(member_id=member_id, team_id="team-stitching",
                role="member", from_day=1, to_day=2, is_helper=True))
        self.db.add(QualityCheck(id="quality-1", team_id="team-stitching", day=6,
            sample_size=100, defects=5))
        for day in range(3, 11):
            self.db.add(DailyTarget(team_id="team-stitching", day=day, base_target=25,
                carry_over=0, total_target=25, actual_approved=0))
        self.db.commit()

    def tearDown(self):
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_tool_reads_quality_and_approved_count_data(self):
        result = get_shortfall("order-test", "team-stitching", self.db)
        self.assertEqual(result["actual"], 84)
        self.assertEqual(result["recent_reject_rate"], 0.05)
        self.assertEqual(result["reject_rate_source"], "recent_quality_checks")
        self.assertEqual(result["projected_finish"], 163)
        self.assertEqual(result["shortfall"], 37)

    def test_simulation_is_read_only_and_checks_bench_skill(self):
        before = self.db.query(TeamMember).count()
        request = SimulateOptionRequest(order_id="order-test", team_id="team-stitching",
            option="lend_helpers", helpers=["5", "6"])
        result = simulate_option(request, self.db)
        after = self.db.query(TeamMember).count()
        self.assertEqual(result["projected_finish"], 194)
        self.assertEqual(result["shortfall"], 6)
        self.assertEqual(result["who_is_affected"], ["5", "6"])
        self.assertEqual(before, after)

    def test_no_helpers_are_offered_when_bench_is_assigned_elsewhere(self):
        self.db.add(Team(id="team-finishing", order_id="order-test", stage="finishing"))
        for member_id in ("5", "6"):
            self.db.add(TeamMember(member_id=member_id, team_id="team-finishing",
                role="member", from_day=7, to_day=10, is_helper=False))
        self.db.commit()
        result = get_shortfall("order-test", "team-stitching", self.db)
        self.assertEqual(result["available_helpers"], [])

    def test_helper_assigned_to_another_team_cannot_be_simulated(self):
        self.db.add(Team(id="team-finishing", order_id="order-test", stage="finishing"))
        self.db.add(TeamMember(member_id="5", team_id="team-finishing",
            role="member", from_day=7, to_day=10, is_helper=False))
        self.db.commit()
        request = SimulateOptionRequest(order_id="order-test", team_id="team-stitching",
            option="lend_helpers", helpers=["5"])
        with self.assertRaises(HTTPException) as raised:
            simulate_option(request, self.db)
        self.assertEqual(raised.exception.status_code, 409)

    def test_one_day_extension_uses_the_tool_computed_result(self):
        result = simulate_option(SimulateOptionRequest(order_id="order-test",
            team_id="team-stitching", option="extend_deadline", extend_days=1), self.db)
        self.assertEqual(result["days_left_after_option"], 5)
        self.assertEqual(result["projected_finish"], 182)
        self.assertEqual(result["shortfall"], 18)

    def test_higher_recent_rejection_rate_increases_projected_shortfall(self):
        check = self.db.get(QualityCheck, "quality-1")
        check.defects = 50
        self.db.commit()
        result = get_shortfall("order-test", "team-stitching", self.db)
        self.assertEqual(result["recent_reject_rate"], 0.5)
        self.assertEqual(result["shortfall"], 75)

    def test_order_risk_route_uses_the_same_engine_result(self):
        result = risk_route("order-test", self.db, {"role": "leader"})
        stitching = next(row for row in result["teams"] if row["stage"] == "stitching")
        self.assertFalse(result["stub"])
        self.assertEqual(stitching["shortfall"], 37)
        self.assertEqual(stitching["risk_band"], "high")

    def test_no_quality_samples_are_reported_as_unmeasured(self):
        self.db.query(QualityCheck).delete()
        self.db.commit()
        context = load_team_risk_context(self.db, "order-test", "team-stitching")
        self.assertEqual(context["reject_rate_source"], "no_recent_sample")
        self.assertEqual(context["risk"]["recent_reject_rate"], 0)

    def test_each_agent_retry_is_saved_as_a_trace(self):
        tools = {"options": {"lend_helpers": {
            "projected_finish": 194, "shortfall": 6, "risk_band": "low",
            "helpers_added": 2, "who_is_affected": ["5", "6"]}}}
        valid = {"options": [{"type": "lend_helpers", "projected_finish": 194,
            "shortfall": 6, "risk_band": "low", "who_is_affected": ["5", "6"],
            "explanation": "Two helpers address the shortfall."}],
            "recommended": "lend_helpers", "buyer_message_draft": None}
        calls = []

        def invoke(errors):
            calls.append(errors)
            if len(calls) == 1:
                invalid = {**valid, "options": [{**valid["options"][0], "shortfall": 9}]}
                return invalid
            return valid

        result = run_and_trace_recovery_agent(self.db,
            inputs={"order_id": "order-test", "team_id": "team-stitching"},
            tool_calls=[{"name": "get_shortfall"}, {"name": "simulate_option"}],
            tool_results=tools, invoke=invoke)
        self.assertTrue(result["accepted"])
        traces = sorted(self.db.query(AgentTrace).all(), key=lambda row: row.inputs["attempt"])
        self.assertEqual(len(traces), 2)
        self.assertEqual([row.inputs["attempt"] for row in traces], [1, 2])
        self.assertIn('"valid": false', traces[0].validator_result)

    def test_agent_proposal_is_traced_persisted_and_still_waits_for_leader(self):
        # An inactive earlier stage can have a larger risk percentage than
        # stitching; recovery must select a team with active members today.
        self.db.add(Stage(id="stage-cutting", order_id="order-test", stage="cutting",
            qty=200, piece_rate=12, start_day=1, end_day=2, base_daily_target=50))
        self.db.add(Team(id="team-cutting", order_id="order-test", stage="cutting"))
        # Finishing is currently scheduled and staffed, but has no recorded
        # production pace; it must not outrank stitching based only on a 100%
        # empty-stage shortfall.
        self.db.add(Stage(id="stage-finishing", order_id="order-test", stage="finishing",
            qty=200, piece_rate=13, start_day=5, end_day=12, base_daily_target=25))
        self.db.add(Team(id="team-finishing", order_id="order-test", stage="finishing"))
        self.db.add(Member(id="7", name="Member 7", role="member"))
        self.db.add(TeamMember(member_id="7", team_id="team-finishing", role="member",
            from_day=5, to_day=12, is_helper=False))
        self.db.commit()
        before_members = self.db.query(TeamMember).count()
        output = {"options": [
            {"type": "lend_helpers", "projected_finish": 194, "shortfall": 6,
             "risk_band": "low", "who_is_affected": ["5", "6"],
             "explanation": "Lending the available helpers is the strongest choice."},
            {"type": "add_hours", "projected_finish": 189, "shortfall": 11,
             "risk_band": "medium", "who_is_affected": [],
             "explanation": "Adding working time is another feasible choice."},
            {"type": "extend_deadline", "projected_finish": 200, "shortfall": 0,
             "risk_band": "low", "who_is_affected": [],
             "explanation": "The extension completes the order within the revised window."},
        ], "recommended": "lend_helpers", "buyer_message_draft": None}
        old_key, old_agent = settings.lyzr_api_key, settings.lyzr_agent_id
        settings.lyzr_api_key, settings.lyzr_agent_id = "configured", "test-agent"
        try:
            with patch("app.routers.api.call_recovery_agent", return_value=json.dumps(output)):
                result = agent_recovery_proposal("order-test", self.db,
                    {"sub": "leader", "role": "leader"})
        finally:
            settings.lyzr_api_key, settings.lyzr_agent_id = old_key, old_agent
        self.assertTrue(result["requires_leader_approval"])
        self.assertEqual(result["team_id"], "team-stitching")
        self.assertEqual(result["recommended"], "lend_helpers")
        self.assertEqual(result["options"]["lend_helpers"]["helpers"], ["5", "6"])
        self.assertEqual(self.db.query(Proposal).count(), 1)
        self.assertEqual(self.db.query(AgentTrace).count(), 1)
        self.assertEqual(self.db.query(TeamMember).count(), before_members)

    def test_no_shortfall_stops_before_lyzr_and_creates_no_proposal(self):
        self.db.add(TeamEntry(id="entry-completes-stage", team_id="team-stitching",
            day=6, qty=116, reported_by="lead", source="leader", status="approved"))
        self.db.commit()
        old_key, old_agent = settings.lyzr_api_key, settings.lyzr_agent_id
        settings.lyzr_api_key, settings.lyzr_agent_id = "configured", "test-agent"
        try:
            with patch("app.routers.api.call_recovery_agent") as call_agent:
                with self.assertRaises(HTTPException) as raised:
                    agent_recovery_proposal("order-test", self.db,
                        {"sub": "leader", "role": "leader"})
        finally:
            settings.lyzr_api_key, settings.lyzr_agent_id = old_key, old_agent
        self.assertEqual(raised.exception.status_code, 409)
        call_agent.assert_not_called()
        self.assertEqual(self.db.query(Proposal).count(), 0)

    def test_invalid_agent_action_retries_then_stops_without_mutation(self):
        before_members = self.db.query(TeamMember).count()
        output = {"options": [
            {"type": "lend_helpers", "projected_finish": 194, "shortfall": 6,
             "risk_band": "low", "who_is_affected": ["5", "6"],
             "explanation": "Two helpers reduce the remaining shortfall to 6 pieces."},
        ], "recommended": "lend_helpers", "buyer_message_draft": None,
            "execute_now": True}
        old_key, old_agent = settings.lyzr_api_key, settings.lyzr_agent_id
        settings.lyzr_api_key, settings.lyzr_agent_id = "configured", "test-agent"
        try:
            with patch("app.routers.api.call_recovery_agent",
                       return_value=json.dumps(output)) as call_agent:
                with self.assertRaises(HTTPException) as raised:
                    agent_recovery_proposal("order-test", self.db,
                        {"sub": "leader", "role": "leader"})
        finally:
            settings.lyzr_api_key, settings.lyzr_agent_id = old_key, old_agent
        self.assertEqual(raised.exception.status_code, 502)
        self.assertEqual(call_agent.call_count, 2)
        self.assertEqual(self.db.query(Proposal).count(), 0)
        self.assertEqual(self.db.query(TeamMember).count(), before_members)
        self.assertEqual(self.db.query(AgentTrace).count(), 2)

    def test_no_helper_scenario_retries_with_exact_available_option_allowlist(self):
        for member_id in ("5", "6"):
            self.db.add(TeamMember(member_id=member_id, team_id="team-stitching",
                role="member", from_day=3, to_day=10, is_helper=False))
        self.db.commit()
        calls = []

        def fake_lyzr(*, session_id, message):
            calls.append(message)
            trusted_text = message.split("Trusted tool results:\n", 1)[1]
            trusted_text = trusted_text.split("\n\nYour previous JSON was rejected.", 1)[0]
            trusted = json.loads(trusted_text)
            if len(calls) == 1:
                return json.dumps({"options": [{"type": "lend_helpers",
                    "projected_finish": 200, "shortfall": 0, "risk_band": "low",
                    "who_is_affected": ["5", "6"], "explanation": "Use helpers."}],
                    "recommended": "lend_helpers", "buyer_message_draft": None})
            options = []
            for kind, result in trusted["options"].items():
                options.append({"type": kind,
                    "projected_finish": result["projected_finish"],
                    "shortfall": result["shortfall"],
                    "risk_band": result["risk_band"],
                    "who_is_affected": result["who_is_affected"],
                    "explanation": "This option matches its simulation."})
            return json.dumps({"options": options,
                "recommended": options[0]["type"], "buyer_message_draft": None})

        old_key, old_agent = settings.lyzr_api_key, settings.lyzr_agent_id
        settings.lyzr_api_key, settings.lyzr_agent_id = "configured", "test-agent"
        try:
            with patch("app.routers.api.call_recovery_agent", side_effect=fake_lyzr):
                result = agent_recovery_proposal("order-test", self.db,
                    {"sub": "leader", "role": "leader"})
        finally:
            settings.lyzr_api_key, settings.lyzr_agent_id = old_key, old_agent

        self.assertEqual(len(calls), 2)
        self.assertIn("return any option type other than: add_hours, extend_deadline", calls[0])
        self.assertIn("Eligible helper IDs are exactly: none", calls[0])
        self.assertIn("previous JSON was rejected", calls[1])
        self.assertEqual(set(result["options"]), {"add_hours", "extend_deadline"})
        self.assertEqual(self.db.query(AgentTrace).count(), 2)


if __name__ == "__main__":
    unittest.main()
