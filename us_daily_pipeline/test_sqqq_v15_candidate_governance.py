"""v1.5 research governance tests: no order enabling, no future schedule leakage."""
import pathlib
import sys
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import sqqq_v15_candidate_governance as gov
from sqqq_v14_leading_risk import risk_flags, make_schedule, full_week_endpoints
from test_sqqq_v12_optimize import fixture


class ResearchGovernanceTests(unittest.TestCase):
    def setUp(self):
        self.bars=fixture(510,lambda i:100+i*.03 if i<300 else 60.)
        self.flags=risk_flags(self.bars,full_week_endpoints(self.bars))

    def test_candidate_menu_user_60_and_no_daily_symmetric(self):
        self.assertEqual(gov.TARGET,.60)
        self.assertEqual(gov.CANDIDATES["REFERENCE_MA200_20"],(None,.2,0))
        self.assertEqual(gov.CANDIDATES["CHALLENGER_MA100_20"],("MA100",.2,0))
        self.assertEqual(gov.CANDIDATES["CHALLENGER_W02_LOSS8_20"],("W02_08",.2,0))

    def test_lag_uses_only_previous_completed_week(self):
        original=make_schedule(self.flags,"MA100",.20,0)
        delayed=gov.shift_one_completed_week(original)
        dates=sorted(original)
        self.assertIsNone(delayed[dates[0]]["cap"])
        for i,d in enumerate(dates[1:],1):
            self.assertEqual(delayed[d]["cap"],original[dates[i-1]]["cap"])
            self.assertEqual(delayed[d]["known_at_close"],dates[i-1])
            self.assertLess(delayed[d]["known_at_close"],d)

    def test_borrow_cost_pressure_cannot_improve_same_portfolio_equity(self):
        definition=("MA100",.20,0)
        a=gov.run_case(self.bars,self.flags,definition,borrow=0.)
        b=gov.run_case(self.bars,self.flags,definition,borrow=5.)
        self.assertGreater(a["full"]["terminal_wealth"],b["full"]["terminal_wealth"])
        self.assertFalse(b["audit"]["orders_enabled"])
        self.assertTrue(b["audit"]["guard_reductions"]>0)

    def test_extra_commission_reduces_outcome(self):
        definition=("W02_08",.20,0)
        a=gov.run_case(self.bars,self.flags,definition,trade_bps=3.6)
        b=gov.run_case(self.bars,self.flags,definition,trade_bps=30.)
        self.assertGreater(a["full"]["terminal_wealth"],b["full"]["terminal_wealth"])

    def test_lag_case_reports_guard_signal_only_after_previous_week(self):
        definition=("MA100",.20,0)
        a=gov.run_case(self.bars,self.flags,definition,lag=0)
        b=gov.run_case(self.bars,self.flags,definition,lag=1)
        self.assertNotEqual(a["full"]["terminal_wealth"],b["full"]["terminal_wealth"])
        with self.assertRaisesRegex(ValueError,"UNSUPPORTED_LAG"):
            gov.run_case(self.bars,self.flags,definition,lag=2)

    def test_gate_rejects_recent_underperformance(self):
        metric={"cagr":.35,"mdd":-.34,"calmar":1.0,
                "cdar95":-.31,"realized_vol_annual":.3}
        fold_names=("covid_2020_2021","bear_2022_2023","recent_2024_2026")
        def case(mdd,calmar,trades,recent_calmar):
            full=dict(metric,mdd=mdd,calmar=calmar)
            folds={}
            for name in fold_names:
                f=dict(metric,calmar=recent_calmar if name=="recent_2024_2026" else 1.)
                folds[name]={"test":f}
            return {"reference":{"full":full,
                     "audit":{"ruin":False},"guard_reductions":trades,"folds":folds}}
        cases={"REFERENCE_MA200_20":case(-.52,.6,50,1.),
               "CHALLENGER_MA100_20":case(-.35,.85,80,.6),
               "CHALLENGER_W02_LOSS8_20":case(-.41,.84,53,1.)}
        result=gov.pass_gates(cases)
        self.assertFalse(result["CHALLENGER_MA100_20"]["passed_all_historical_gates"])
        self.assertTrue(result["CHALLENGER_W02_LOSS8_20"]["passed_all_historical_gates"])


if __name__=="__main__":
    unittest.main()
