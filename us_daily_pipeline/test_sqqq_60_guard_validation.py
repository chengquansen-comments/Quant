"""SQQQ 60% + QQQ MA200 guard research: unit source/time/parameter gates."""
import pathlib
import sys
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import sqqq_60_guard_validation as subject
from test_sqqq_v12_optimize import fixture
from sqqq_v12_optimize import build_guard_schedules
from sqqq_v12_weekly import simulate


class Guard60Tests(unittest.TestCase):
    def setUp(self):
        self.bars=fixture(520,lambda i:110. if i<300 else 70.)
        self.schedules=build_guard_schedules(self.bars)

    def test_only_sixty_is_user_selected_candidate(self):
        self.assertEqual(subject.WEEKLY_TOP_UP_TARGET,.60)
        self.assertIn(("QQQ_MA200_FLAT",.20),subject.POLICIES)
        self.assertIn(("QQQ_MA200_FLAT",.30),subject.POLICIES)
        self.assertIn(("QQQ_MA200_FLAT",.40),subject.POLICIES)

    def test_defense_is_lower_than_normal_topup_target(self):
        with self.assertRaisesRegex(ValueError,"INVALID_DEFENSIVE_POLICY"):
            subject.defense_schedule(self.schedules,"QQQ_MA200_FLAT",.60)
        with self.assertRaisesRegex(ValueError,"INVALID_DEFENSIVE_POLICY"):
            subject.defense_schedule(self.schedules,"QQQ_MA200_FLAT",-1.)
        self.assertIsNone(subject.defense_schedule(self.schedules,"NONE",None))
        with self.assertRaisesRegex(ValueError,"NO_GUARD"):
            subject.defense_schedule(self.schedules,"NONE",.2)

    def test_guard_only_changes_after_known_week_close(self):
        s=subject.defense_schedule(self.schedules,"QQQ_MA200_FLAT",.20)
        for day, features in s.items():
            self.assertEqual(features["known_at_close"],day)
            self.assertIn(features["cap"],(None,.20))
        a,account,ledger,weeks,_=simulate(self.bars,target=.60,guard_schedule=s)
        self.assertTrue(any(o["action"]=="GUARD_REDUCE" for o in ledger))
        self.assertFalse(account["orders_enabled"])
        self.assertTrue(all(o["execution_open"]>o["signal_week_close"]
               for o in ledger if o["action"]=="GUARD_REDUCE"))

    def test_rising_sqqq_does_not_produce_symmetric_automatic_cover(self):
        bars=fixture(520,lambda i:120.)
        path,audit,orders,weeks,_=simulate(bars,target=.60,trend_risk=False)
        self.assertEqual(audit["guard_reductions"],0)
        self.assertFalse(any(r["shares_delta"]<0
                             for r in orders if r["action"]!="TERMINAL_LIQUIDATION_RESEARCH_ONLY"))

    def test_cost_sensitivity_and_no_champion(self):
        self.assertEqual(subject.BORROW_SENSITIVITY,(0.,5.,10.))
        self.assertEqual(len(subject.CORE_CASES),3)
        self.assertEqual(len(subject.POLICIES),11)
        self.assertIn("20261013",subject.VERSION)


if __name__=="__main__":
    unittest.main()
