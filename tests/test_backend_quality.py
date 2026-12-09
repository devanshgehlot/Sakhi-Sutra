import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for sub in ("quality-check", "integration", "phone-experience"):
    sys.path.insert(0, str(ROOT / sub))
sys.path.insert(0, str(Path(__file__).parent))
import backend_quality as bq  # noqa: E402
import quality_check as q  # noqa: E402
import sakhi_client as sc  # noqa: E402
from fake_backend import FakeBackend, KEY  # noqa: E402

ORDER = {"checklist": ["collar stitching", "buttons", "size label", "colour match", "packing"]}


def payload(**kw):
    base = dict(team_id="team-stitching", day=6, sample_size=5, defects=1, defect_tag="uneven_collar", cause_code="workmanship", photo_url=None, first_article=False, decided_by="leader")
    base.update(kw)
    return q.build_quality_payload(**base)


class BackendQualityTests(unittest.TestCase):
    def test_backend_checklist_is_the_five_points(self):
        self.assertEqual([c["id"] for c in bq.checklist_from_order(ORDER)], ["collar_stitching", "buttons", "size_label", "colour_match", "packing"])
        for bad in ({"checklist": ["collar stitching"]}, {"checklist": ORDER["checklist"] + ["extra"]}, {}):
            with self.assertRaises(ValueError):
                bq.checklist_from_order(bad)

    def test_body_matches_backend_fields_and_drops_decided_by(self):
        body = bq.to_backend_body(payload())
        self.assertNotIn("decided_by", body)
        self.assertEqual(sorted(body), ["cause_code", "day", "defect_tag", "defects", "first_article", "photo_url", "sample_size", "team_id"])

    def test_a_machine_cannot_be_the_decider(self):
        with self.assertRaises(ValueError):
            payload(decided_by="model")

    def test_seed_team_ids(self):
        self.assertEqual(bq.seed_team_id("stitching"), "team-stitching")
        with self.assertRaises(ValueError):
            bq.seed_team_id("weaving")

    def test_record_sends_to_backend_with_leader_session(self):
        with FakeBackend() as be:
            c = sc.SakhiClient(be.url, KEY); leader = c.leader_login()
            r = bq.record_quality_check(c, leader, payload())
            self.assertEqual((r["defects"], r["stub"]), (1, False))
            self.assertEqual(be.state.quality[0]["defect_tag"], "uneven_collar")
            self.assertEqual(be.state.quality[0]["decided_by"], "leader")

    def test_record_surfaces_backend_validation_errors(self):
        with FakeBackend() as be:
            c = sc.SakhiClient(be.url, KEY); leader = c.leader_login()
            with self.assertRaises(sc.Unprocessable):
                bq.record_quality_check(c, leader, payload(team_id="team-unknown"))
            with self.assertRaises(sc.SessionRequired):
                bq.record_quality_check(c, "", payload())

    def test_stub_or_mismatched_echo_is_never_treated_as_success(self):
        class Stub:
            def post_quality_check(self, token, body): return {"stub": True}
        class Wrong:
            def post_quality_check(self, token, body): return {"stub": False, "team_id": "team-cutting", "sample_size": 5, "defects": 1}
        for c in (Stub(), Wrong()):
            with self.assertRaises(sc.ApiError):
                bq.record_quality_check(c, "t", payload())

    def test_uncertain_photo_result_goes_to_the_leader_and_is_not_recorded(self):
        with FakeBackend() as be:
            adapter = q.DirectMultimodalAdapter(lambda prompt, images: '{"count": 5, "issues": ["wrong_colour"], "confidence": 0.4}')
            r = bq.evaluate_for_leader(adapter, ORDER, "ref", "sample", expected_count=5)
            self.assertEqual((r["route"], r["result"]["count"], r["result"]["issues"], r["result"]["confidence"]), ("leader_review", 5, ["wrong_colour"], 0.4))
            self.assertIn("low_confidence", r["reasons"])
            self.assertEqual(be.state.quality, [])                       # nothing written without a human decision

    def test_prompt_uses_the_orders_five_points(self):
        seen = {}
        adapter = q.DirectMultimodalAdapter(lambda prompt, images: seen.setdefault("p", prompt) and '{"count": 1, "issues": [], "confidence": 0.9}')
        bq.evaluate_for_leader(adapter, ORDER, "ref", "sample")
        for point in ("collar_stitching", "buttons", "size_label", "colour_match", "packing"):
            self.assertIn(point, seen["p"])

    def test_lyzr_stub_still_refuses(self):
        with self.assertRaises(q.NotConfigured):
            bq.evaluate_for_leader(q.LyzrImageAdapter(), ORDER, "ref", "sample", expected_count=5)

    def flag(self, day, defects, tag="uneven_collar", team="team-stitching"):
        return {"kind": "quality_flag", "team_id": team, "day": day, "evidence": {"defects": defects, "defect_tag": tag, "sample_size": 5, "cause_code": "workmanship"}}

    def test_pattern_flag_from_the_today_queue_is_deterministic(self):
        today = {"items": [self.flag(3, 1), self.flag(4, 1), self.flag(5, 1), {"kind": "attendance_confirmation"}], "has_more": False}
        res = bq.pattern_flags_from_today(today)
        self.assertEqual([(f["team_id"], f["defect_tag"], f["rejections"]) for f in res["flags"]], [("team-stitching", "uneven_collar", 3)])
        self.assertTrue(res["complete"])

    def test_two_rejections_or_mixed_tags_do_not_flag(self):
        self.assertEqual(bq.pattern_flags_from_today({"items": [self.flag(3, 1), self.flag(4, 1)], "has_more": False})["flags"], [])
        self.assertEqual(bq.pattern_flags_from_today({"items": [self.flag(3, 1), self.flag(4, 1, "missing_button"), self.flag(5, 1, "wrong_colour")], "has_more": False})["flags"], [])

    def test_capped_queue_is_reported_as_possibly_incomplete(self):
        res = bq.pattern_flags_from_today({"items": [self.flag(3, 1)], "has_more": True})
        self.assertFalse(res["complete"])
        self.assertTrue(any("capped" in n for n in res["notes"]))

    def test_pattern_via_real_http_today_route(self):
        with FakeBackend() as be:
            be.state.today = {"order_id": "o", "current_day": 6, "items": [self.flag(3, 2), self.flag(4, 1)], "total_count": 2, "has_more": False, "stub": False}
            c = sc.SakhiClient(be.url, KEY)
            self.assertEqual(len(bq.pattern_flags_from_today(c.get_today("o", c.leader_login()))["flags"]), 1)


if __name__ == "__main__":
    unittest.main()
