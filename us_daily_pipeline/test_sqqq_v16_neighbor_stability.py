"""v1.6 neighbor parameter perturbation: parity, provenance and invariants."""
import pathlib
import sys
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import sqqq_v16_neighbor_stability as m
from test_sqqq_v12_optimize import fixture
from sqqq_v12_weekly import simulate,full_week_endpoints
from sqqq_v14_leading_risk import risk_flags,make_schedule


class WeeklyNeighborStabilityTests(unittest.TestCase):
    def setUp(self):
        self.bars=fixture(520,lambda i:100+i*.02 if i<275 else 85.)
        self.weekly=m.precompute_qqq_week_returns(self.bars)

    def test_research_grid_is_108_and_original_target_unchanged(self):
        self.assertEqual(m.TARGET,.60)
        self.assertEqual(len(m.THRESHOLDS)*len(m.CAPS)*len(m.HOLDS),108)
        self.assertIn(m.BASE, m.NEIGHBORHOOD)
        self.assertEqual(len(m.NEIGHBORHOOD),9)
        self.assertEqual(len(set(m.NEIGHBORHOOD)),9)

    def test_original_8pct_20pct_qqq_guard_exact(self):
        proven=m.baseline_parity(self.bars,self.weekly)
        self.assertEqual(proven["status"],"PASS_EXACT_SIGNAL_PARITY")
        original=risk_flags(self.bars,full_week_endpoints(self.bars))
        a=m.schedule(self.weekly,*m.BASE)
        b=make_schedule(original,"W02_08",.20,0)
        self.assertEqual({k:x["cap"] for k,x in a.items()},
                         {k:x["cap"] for k,x in b.items()})

    def test_later_qqq_prices_dont_rewrite_earlier_scheduled_shares(self):
        later=[dict(x) for x in self.bars]
        for b in later[-5:]: b["QQQ_close"]*=7
        replaced=m.precompute_qqq_week_returns(later)
        a=m.schedule(self.weekly,-.08,.2,0)
        c=m.schedule(replaced,-.08,.2,0)
        shared=sorted(set(a)&set(c))
        for day in shared[:-2]:
            self.assertEqual(a[day]["cap"],c[day]["cap"],day)

    def test_guard_applies_next_session_open_only(self):
        schedule=m.schedule(self.weekly,-.08,.2,0)
        _,account,orders,weekly,_=simulate(
            self.bars,target=m.TARGET,guard_schedule=schedule)
        self.assertFalse(account["orders_enabled"])
        self.assertTrue(all(row["execution_open"]>row["signal_week_close"]
            for row in orders if row["action"] in ("GUARD_REDUCE","GUARD_REFILL")))

    def test_declining_sqqq_not_covered_automatically_without_guard(self):
        _,audit,trades,_,_=simulate(self.bars,target=m.TARGET,trend_risk=False)
        self.assertEqual(audit["guard_reductions"],0)
        self.assertFalse(any(x["shares_delta"]<0 for x in trades
            if x["action"]!="TERMINAL_LIQUIDATION_RESEARCH_ONLY"))

    def test_neighborhood_hard_validity_and_no_final_production(self):
        for args in [(-.08,.60,0),(-.08,-.1,0),(.1,.2,0),(-.08,.2,3)]:
            with self.assertRaisesRegex(ValueError,"INVALID_PARAMETER_NEIGHBORHOOD"):
                m.schedule(self.weekly,*args)
        self.assertEqual(m.MAIN_BORROW,5.)
        self.assertTrue(m.SCHEMA.startswith("SQQQ_V16_"))

    def test_borrow_fee_and_commission_stress(self):
        a=m.study_case(self.bars,self.weekly,-.08,.2,0,borrow=0.,trade_bps=3.6)
        b=m.study_case(self.bars,self.weekly,-.08,.2,0,borrow=10.,trade_bps=3.6)
        c=m.study_case(self.bars,self.weekly,-.08,.2,0,borrow=0.,trade_bps=30.)
        self.assertGreater(a["full"]["terminal_wealth"],b["full"]["terminal_wealth"])
        self.assertGreater(a["full"]["terminal_wealth"],c["full"]["terminal_wealth"])


if __name__=="__main__":
    unittest.main()
