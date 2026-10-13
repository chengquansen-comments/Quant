"""SOXS v12.7 research-only fixed signal definitions and leak prevention."""
import unittest
from soxs_v127_structure_rules import RULES, evaluate

class StructuralRuleTests(unittest.TestCase):
    def f(self, **d):
        x = {"soxx_rel_qqq4w": -.04, "soxx_vs_ma10": -.05,
             "qqq_vs_ma10": .01, "soxs_ret5": .10, "soxs_vol20": .08}
        x.update(d)
        return x

    def test_ten_hypotheses_frozen(self):
        self.assertEqual(len(RULES), 10)
        self.assertEqual(len(set(RULES)), 10)
    def test_empty_is_unknown_not_zero(self):
        self.assertTrue(all(v is None for v in evaluate({}, {}).values()))
    def test_edge_relative_weakness(self):
        self.assertTrue(evaluate(self.f(), {})["SEMIS_RELATIVE_WEAK4"])
    def test_above_relative_threshold(self):
        self.assertFalse(evaluate(self.f(soxx_rel_qqq4w=-.039), {})["SEMIS_RELATIVE_WEAK4"])
    def test_edge_ma_break(self):
        self.assertTrue(evaluate(self.f(), {})["SEMIS_DECISIVE_MA_BREAK"])
    def test_ma_no_break(self):
        self.assertFalse(evaluate(self.f(soxx_vs_ma10=-.049), {})["SEMIS_DECISIVE_MA_BREAK"])
    def test_semis_weak_while_nasdaq_up(self):
        self.assertTrue(evaluate(self.f(), {})["SEMIS_WEAK_WHILE_NASDAQ_UP"])
    def test_no_semis_weak_if_nasdaq_below(self):
        self.assertFalse(evaluate(self.f(qqq_vs_ma10=-.01), {})["SEMIS_WEAK_WHILE_NASDAQ_UP"])
    def test_broad_confirmation(self):
        self.assertTrue(evaluate(self.f(qqq_vs_ma10=-.02), {})["BROAD_CONFIRMATION"])
    def test_no_broad_confirmation(self):
        self.assertFalse(evaluate(self.f(), {})["BROAD_CONFIRMATION"])
    def test_ret5(self):
        self.assertTrue(evaluate(self.f(), {})["SOXS_UP10_5D"])
    def test_vol20(self):
        self.assertTrue(evaluate(self.f(), {})["SOXS_VOL20_GE8"])
    def test_lead_divergence(self):
        self.assertTrue(evaluate(self.f(), {})["SEMI_LEAD_DIVERGENCE"])
    def test_composite_requires_concurrent_risk(self):
        self.assertTrue(evaluate(self.f(qqq_vs_ma10=-.01), {})["SYSTEMIC_COMPOSITE"])
        self.assertFalse(evaluate(self.f(), {})["SYSTEMIC_COMPOSITE"])
    def test_unknown_macro_is_not_false(self):
        r = evaluate(self.f(), {})
        self.assertIsNone(r["RATE_FALL_AND_SEMIS_WEAK"])
        self.assertIsNone(r["VIX30_AND_SEMIS_WEAK"])
    def test_known_false_macro(self):
        r = evaluate(self.f(), {"YIELD_FALL30":False,"VIX_HIGH30":False})
        self.assertFalse(r["RATE_FALL_AND_SEMIS_WEAK"])
        self.assertFalse(r["VIX30_AND_SEMIS_WEAK"])
    def test_known_true_macro(self):
        r = evaluate(self.f(), {"YIELD_FALL30":True,"VIX_HIGH30":True})
        self.assertTrue(r["RATE_FALL_AND_SEMIS_WEAK"])
        self.assertTrue(r["VIX30_AND_SEMIS_WEAK"])
    def test_missing_price_rejected_with_known_macro(self):
        r = evaluate({}, {"YIELD_FALL30":True,"VIX_HIGH30":True})
        self.assertIsNone(r["RATE_FALL_AND_SEMIS_WEAK"])
        self.assertIsNone(r["VIX30_AND_SEMIS_WEAK"])
    def test_frozen_deterministic(self):
        self.assertEqual(evaluate(self.f(), {}),evaluate(self.f(), {}))
    def test_no_future_outcomes_dependency(self):
        base = evaluate(self.f(), {})
        self.assertEqual(base,evaluate(self.f(future_SOXS_peak_20d=3,future_NAV_crash_20d=True),{}))

if __name__ == "__main__":
    unittest.main()
