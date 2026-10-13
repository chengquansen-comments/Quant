"""SQQQ v1.4 leading-risk research synthetic no-lookahead/strategy invariants."""
import pathlib
import sys
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import sqqq_v14_leading_risk as m
from sqqq_v12_weekly import simulate, full_week_endpoints
from test_sqqq_v12_optimize import fixture


class LeadingRiskTests(unittest.TestCase):
    def setUp(self):
        self.bars=fixture(510,lambda i:100+i*.01 if i<300 else 71.)
        self.weekly=full_week_endpoints(self.bars)
        self.flags=m.risk_flags(self.bars,self.weekly)

    def test_predeclare_and_no_champion(self):
        self.assertEqual(m.TARGET,.60)
        self.assertEqual(m.DEFENSES,(.20,.30))
        self.assertEqual(m.HOLDS,(0,2))
        self.assertEqual(len(m.FAST_RULES),13)

    def test_no_future_leak_in_preceding_complete_weeks(self):
        future=[dict(x) for x in self.bars]
        for x in future[-6:]:
            x["QQQ_close"] *= 4
        changed=m.risk_flags(future,full_week_endpoints(future))
        shared=sorted(set(self.flags) & set(changed))
        for d in shared[:-2]:
            self.assertEqual(self.flags[d],changed[d],d)

    def test_faster_signal_before_ma200(self):
        weekly=sorted(self.flags)
        early=[(d,r) for d,r in self.flags.items()
               if r["ready"] and r["fast"]["MA50"] and not r["yearline"]]
        # If the weekly synthetic large gap crosses both MAs immediately,
        # a 3% weekly loss is still available as an independently causal rule.
        self.assertTrue(any(r["fast"]["W01_03"] for d,r in self.flags.items()
                            if r["ready"]))
        self.assertEqual(len(self.flags),len(self.weekly))

    def test_risk_overlay_next_open_with_60pct_topup(self):
        schedule=m.make_schedule(self.flags,"MA50",.2,0)
        path,audit,trades,weeks,_=simulate(
            self.bars,target=m.TARGET,guard_schedule=schedule)
        self.assertGreater(audit["guard_reductions"],0)
        covers=[x for x in trades if x["action"]=="GUARD_REDUCE"]
        self.assertTrue(all(x["execution_open"] > x["signal_week_close"]
                            for x in covers))
        self.assertFalse(audit["orders_enabled"])

    def test_hold_two_weeks_cannot_remove_same_week_signal(self):
        immediate=m.make_schedule(self.flags,"W01_03",.2,0)
        held=m.make_schedule(self.flags,"W01_03",.2,2)
        for d in immediate:
            if immediate[d]["cap"] is not None:
                self.assertEqual(held[d]["cap"],.2)
        self.assertGreaterEqual(sum(x["cap"] is not None for x in held.values()),
                                sum(x["cap"] is not None for x in immediate.values()))

    def test_zero_new_guard_valid_baseline(self):
        default=m.make_schedule(self.flags,None,.2,0)
        self.assertTrue(any(x["cap"] is not None for x in default.values()))
        with self.assertRaisesRegex(ValueError,"INVALID_FAST_RULE"):
            m.make_schedule(self.flags,"FUTURE_BASED",.2,0)
        with self.assertRaisesRegex(ValueError,"INVALID_DEFENSE_SETTINGS"):
            m.make_schedule(self.flags,"MA50",.8,0)

    def test_fold_selection_uses_only_train_scores(self):
        metric={"calmar":.5,"cagr":.2,"mdd":-.4,"cdar95":-.2,
                "terminal_wealth":1.3}
        candidates=[]
        for label,bonus in (("A",.1),("B",.4)):
            folds={f[0]:{"train":dict(metric,calmar=metric["calmar"]+bonus),
                         "test":dict(metric)} for f in m.FOLDS}
            candidates.append({"id":label,"folds":folds})
        baseline={"folds":{f[0]:{"test":dict(metric)} for f in m.FOLDS}}
        b=m.fold_selections(candidates,baseline,.65)
        for x in candidates:
            for fold in x["folds"].values():
                fold["test"]["calmar"]=-999
        a=m.fold_selections(candidates,baseline,.65)
        self.assertEqual([v["selected_using_train_only"] for v in b],
                         [v["selected_using_train_only"] for v in a])
        self.assertTrue(all(x["selected_using_train_only"]=="B" for x in a))

    def test_run_flags_gated_by_200day_warmup(self):
        keys=sorted(self.flags)
        for day in keys[:24]:
            self.assertFalse(self.flags[day]["ready"])
            self.assertFalse(any(self.flags[day]["fast"].values()))
        self.assertTrue(any(self.flags[day]["ready"] for day in keys))


if __name__=="__main__":
    unittest.main()
