"""Deterministic engine tests; run with `py -m unittest discover -s tests -v`."""
import unittest

from app.engines.cashflow import plan_cashflow
from app.engines.costing import compute_costing, evaluate_offer, recompute_material_cost
from app.engines.rules import PRESETS, resolve_rules, tally_vote
from app.engines.settlement import apportion, split_stage_pool
from app.engines.teams import make_daily_targets, score_candidate


class CostingTests(unittest.TestCase):
    def test_golden_costs(self):
        result = compute_costing(qty=200, materials_unit=145)
        self.assertEqual((result["floor_price"], result["target_price"]), (252, 285))
        self.assertEqual((result["materials_total"], result["wages_total"], result["overhead_total"]),
                         (29000, 19000, 2400))

    def test_golden_quote_surplus(self):
        result = compute_costing(qty=200, materials_unit=145)
        self.assertEqual(result["quote_surplus_total"], 5600)

    def test_golden_loss_offer(self):
        result = evaluate_offer(offer=230, qty=200, floor_price=252)
        self.assertEqual((result["profit_unit"], result["total"], result["requires_override"]),
                         (-22, -4400, True))

    def test_offer_at_floor_needs_no_override(self):
        result = evaluate_offer(offer=252, qty=200, floor_price=252)
        self.assertFalse(result["requires_override"])

    def test_price_shock(self):
        result = recompute_material_cost(qty=200, old_materials_unit=145,
                                         new_materials_unit=155, quote=280)
        self.assertEqual((result["old"]["quote_surplus_total"], result["new"]["quote_surplus_total"]),
                         (5600, 3400))


def _invalid_cost_case(name, args):
    def test(self):
        with self.assertRaises(ValueError):
            compute_costing(**args)
    test.__name__ = name
    return test


for i, args in enumerate([
    {"qty": 0, "materials_unit": 145}, {"qty": -1, "materials_unit": 145},
    {"qty": True, "materials_unit": 145}, {"qty": 200, "materials_unit": -1},
    {"qty": 200, "materials_unit": 1.5}, {"qty": 200, "materials_unit": 145, "cutting_rate": -1},
    {"qty": 200, "materials_unit": 145, "stitching_rate": -1},
    {"qty": 200, "materials_unit": 145, "finishing_rate": -1},
    {"qty": 200, "materials_unit": 145, "cutting_rate": True},
    {"qty": 200, "materials_unit": 145, "stitching_rate": 1.2},
]):
    setattr(CostingTests, f"test_invalid_cost_input_{i:02d}", _invalid_cost_case(f"test_invalid_cost_input_{i:02d}", args))


class CashflowTests(unittest.TestCase):
    def test_terms_a_material_gap(self):
        self.assertEqual(plan_cashflow(qty=200, materials_unit=145, quote=280, terms="A")["material_funding_gap"], 12200)

    def test_terms_b_material_gap(self):
        self.assertEqual(plan_cashflow(qty=200, materials_unit=145, quote=280, terms="B")["material_funding_gap"], 1000)

    def test_full_order_gap_is_separate(self):
        result = plan_cashflow(qty=200, materials_unit=145, quote=280, terms="B")
        self.assertEqual(result["full_order_peak_gap"], 10500)

    def test_custom_payment_total_must_match(self):
        with self.assertRaises(ValueError):
            plan_cashflow(qty=200, materials_unit=145, quote=280, terms="custom",
                          custom_payments=[{"day": 0, "amount": 10}])

    def test_schedule_rejects_negative_day(self):
        with self.assertRaises(ValueError):
            plan_cashflow(qty=200, materials_unit=145, quote=280, terms="custom",
                          custom_payments=[{"day": -1, "amount": 56000}])


class RuleTests(unittest.TestCase):
    def test_preset_retention_percentages(self):
        self.assertEqual([PRESETS[name]["retention_pct"] for name in ("protective", "balanced", "strict")], [0, 5, 10])

    def test_balanced_resolves_default_quorum(self):
        self.assertEqual(resolve_rules({})["quorum"], {"leader": True, "members_min": 2})

    def test_invalid_preset_rejected(self):
        with self.assertRaises(ValueError):
            resolve_rules({"rework_preset": "invented"})

    def test_vote_requires_leader_and_two_members(self):
        result = tally_vote([
            {"actor_id": "l", "role": "leader", "choice": True},
            {"actor_id": "a", "role": "member", "choice": True},
            {"actor_id": "b", "role": "member", "choice": True},
        ], {"leader": True, "members_min": 2})
        self.assertTrue(result["passed"])

    def test_duplicate_actor_rejected(self):
        with self.assertRaises(ValueError):
            tally_vote([{"actor_id": "x", "role": "member", "choice": True},
                        {"actor_id": "x", "role": "member", "choice": False}],
                       {"leader": False, "members_min": 0})


class SettlementTests(unittest.TestCase):
    def test_stitching_golden_split(self):
        result = split_stage_pool(14000, {"Meena": 40, "Sunita": 40, "Rekha": 30, "Lakshmi": 30}, 0)
        self.assertEqual([result[n]["gross"] for n in ("Meena", "Sunita", "Rekha", "Lakshmi")],
                         [4000, 4000, 3000, 3000])

    def test_balanced_retention_reconciles(self):
        result = split_stage_pool(14000, {"a": 40, "b": 40, "c": 30, "d": 30}, 5)
        self.assertEqual(sum(row["retention"] for row in result.values()), 700)
        self.assertEqual(sum(row["net"] for row in result.values()), 13300)

    def test_zero_hours_are_not_assigned(self):
        result = split_stage_pool(100, {"a": 0, "b": 0}, 5)
        self.assertEqual(result, {})


def _apportion_case(total):
    def test(self):
        weights = {"a": total + 1, "b": total + 2, "c": total + 3}
        split = apportion(total, weights)
        self.assertEqual(sum(split.values()), total)
        self.assertTrue(all(isinstance(value, int) and value >= 0 for value in split.values()))
    return test


for total in range(1, 21):
    setattr(SettlementTests, f"test_largest_remainder_conserves_{total:02d}", _apportion_case(total))


class TeamTargetTests(unittest.TestCase):
    def test_seed_cutting_carry_over(self):
        rows = make_daily_targets(start_day=1, end_day=4, base_target=50, approved_counts={})
        self.assertEqual([row["total_target"] for row in rows], [50, 100, 150, 200])

    def test_carry_over_reduces_after_approved_output(self):
        rows = make_daily_targets(start_day=1, end_day=2, base_target=50,
                                  approved_counts={1: 30, 2: 70})
        self.assertEqual([row["carry_over"] for row in rows], [0, 20])
        self.assertEqual(rows[1]["carry_over"] + rows[1]["base_target"], 70)

    def test_upstream_cap(self):
        rows = make_daily_targets(start_day=3, end_day=4, base_target=25,
            approved_counts={}, upstream_counts={3: 20, 4: 35}, prior_stage=True)
        self.assertEqual([row["total_target"] for row in rows], [20, 35])

    def test_ineligible_skill(self):
        self.assertFalse(score_candidate(skill=0, available=True, defect_rate_pct=0,
                                         fairness_debt=None)["eligible"])

    def test_unavailable_candidate(self):
        self.assertFalse(score_candidate(skill=100, available=False, defect_rate_pct=0,
                                         fairness_debt=None)["eligible"])


def _carry_case(base, actual):
    def test(self):
        rows = make_daily_targets(start_day=1, end_day=2, base_target=base,
                                  approved_counts={1: actual})
        self.assertEqual(rows[1]["carry_over"], max(0, base - actual))
    return test


for i in range(10):
    setattr(TeamTargetTests, f"test_carry_edge_{i:02d}", _carry_case(10 + i, i * 2))


if __name__ == "__main__":
    unittest.main()
