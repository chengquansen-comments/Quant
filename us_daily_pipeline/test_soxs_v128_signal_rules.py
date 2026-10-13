"""SOXS v12.8 pre-registered candidate signals remain as-of only."""
import unittest
from soxs_v128_signal_rules import evaluate,RULES

class RulesTests(unittest.TestCase):
    def f(self,n=None,a=None,c=None):
        def value(x):return {"status":"EXACT_DATE_VINTAGE_PASS","delta4":x} if x is not None else {"status":"NO_VINTAGE_VALUES"}
        return {"NFCI":value(n),"ANFCI":value(a),"NFCICREDIT":value(c)}
    def test_four_hypotheses(self):self.assertEqual(len(RULES),4)
    def test_all_unknown(self):self.assertTrue(all(v is None for v in evaluate(self.f(),{}).values()))
    def test_threshold_edge_true(self):
        self.assertTrue(all(evaluate(self.f(.15,.20,.15),{"soxx_rel_qqq4w":-.03}).values()))
    def test_unknown_credit_is_not_false(self):
        self.assertIsNone(evaluate(self.f(.2,.2),{"soxx_rel_qqq4w":-.04})["CREDIT_EARLY_SEMI_DIVERGENCE"])
    def test_missing_price_is_not_false(self):
        self.assertIsNone(evaluate(self.f(c=.2),{})["CREDIT_EARLY_SEMI_DIVERGENCE"])
    def test_known_zero_is_false(self):
        x=evaluate(self.f(0,0,0),{"soxx_rel_qqq4w":0})
        self.assertEqual(set(x.values()),{False})
    def test_unverified_numeric_cannot_leak(self):
        x={"NFCI":{"status":"STALE_INDEX","delta4":99}}
        self.assertIsNone(evaluate(x,{})["NFCI_4W_TIGHTEN"])
    def test_nan_not_true(self):
        self.assertIsNone(evaluate(self.f(n=float("nan")),{})["NFCI_4W_TIGHTEN"])
    def test_no_future_outcome_dependency(self):
        x=evaluate(self.f(.20,.30,.40),{"soxx_rel_qqq4w":-.04})
        y=evaluate(self.f(.20,.30,.40),{"soxx_rel_qqq4w":-.04,"future_NAV_min20":-50,"future_SOXS_max20":99})
        self.assertEqual(x,y)
    def test_miss_positive_credit_trigger(self):
        self.assertFalse(evaluate(self.f(c=.099),{"soxx_rel_qqq4w":-.04})["CREDIT_EARLY_SEMI_DIVERGENCE"])

if __name__=="__main__":unittest.main()
