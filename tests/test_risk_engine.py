"""Pure risk-engine contract tests based on the shared handoff examples."""
import unittest

from app.engines.risk import (
    evaluate_risk,
    projected_finish,
    recent_daily_rate,
    risk_band,
    shortfall,
    simulate_option,
)


class RiskEngineTests(unittest.TestCase):
    def setUp(self):
        self.stage_qty = 200
        self.done = 84
        self.rate = recent_daily_rate([22, 20, 21, 21])
        self.reject_rate = 0.05  # explicit scenario input, not a measured seed value
        self.days_left = 4

    def test_recent_daily_rate_uses_last_three_working_days(self):
        self.assertAlmostEqual(self.rate, 62 / 3)

    def test_s1_baseline_is_approximately_handoff_value(self):
        result = evaluate_risk(stage_qty=200,
            approved_counts={3: 22, 4: 20, 5: 21, 6: 21},
            current_day=6, stage_end_day=10, recent_reject_rate=0.05)
        self.assertEqual(result["done"], 84)
        self.assertEqual(result["projected_finish"], 163)
        self.assertEqual(result["shortfall"], 37)
        self.assertEqual(result["risk_band"], "high")
        self.assertLessEqual(abs(result["projected_finish"] - 162), 1)
        self.assertLessEqual(abs(result["shortfall"] - 38), 1)

    def test_s1_lend_two_helpers(self):
        result = simulate_option(option="lend_helpers", stage_qty=self.stage_qty,
            done=self.done, recent_rate=self.rate, days_left=self.days_left,
            recent_reject_rate=self.reject_rate, team_size=4,
            helpers=["5", "6"], helper_factor=0.8)
        self.assertEqual((result["projected_finish"], result["shortfall"], result["risk_band"]),
                         (194, 6, "low"))

    def test_s1_add_hours_to_daily_cap(self):
        result = simulate_option(option="add_hours", stage_qty=self.stage_qty,
            done=self.done, recent_rate=self.rate, days_left=self.days_left,
            recent_reject_rate=self.reject_rate, team_size=4,
            current_hours_per_member=4.5, extra_hours=1.5, daily_hours_cap=6)
        self.assertEqual((result["projected_finish"], result["shortfall"], result["risk_band"]),
                         (189, 11, "medium"))

    def test_s1_extend_two_days(self):
        result = simulate_option(option="extend_deadline", stage_qty=self.stage_qty,
            done=self.done, recent_rate=self.rate, days_left=self.days_left,
            recent_reject_rate=self.reject_rate, team_size=4, extend_days=2)
        self.assertEqual((result["projected_finish"], result["shortfall"], result["risk_band"]),
                         (200, 0, "low"))

    def test_quality_reject_rate_reduces_projection(self):
        normal = projected_finish(done=84, daily_rate=self.rate, days_left=4,
                                  recent_reject_rate=0.05)
        elevated = projected_finish(done=84, daily_rate=self.rate, days_left=4,
                                    recent_reject_rate=0.25)
        self.assertLess(elevated, normal)

    def test_risk_band_boundaries(self):
        self.assertEqual(risk_band(0.0499), "low")
        self.assertEqual(risk_band(0.05), "medium")
        self.assertEqual(risk_band(0.15), "medium")
        self.assertEqual(risk_band(0.1501), "high")

    def test_shortfall_never_negative(self):
        self.assertEqual(shortfall(stage_qty=200, projected=220), 0)

    def test_bad_inputs_rejected(self):
        for bad in (-1, True, 1.5):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                recent_daily_rate([bad, 2, 3])
        with self.assertRaises(ValueError):
            simulate_option(option="lend_helpers", stage_qty=200, done=84,
                recent_rate=self.rate, days_left=4, recent_reject_rate=0.05,
                team_size=4, helpers=[])


if __name__ == "__main__":
    unittest.main()
