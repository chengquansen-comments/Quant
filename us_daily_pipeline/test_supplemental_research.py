"""Supplemented policy is source-labeled, reproducible and never a live order."""
import copy
import datetime as dt
import pathlib
import sys
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import daily_report
import supplemental_research

ROOT=pathlib.Path(__file__).resolve().parent

def fixtures(breakout=False):
    bars=[]
    for i in range(235):
        close=100+0.15*((i%7)-3)
        bars.append({"date":(dt.date(2025,1,1)+dt.timedelta(days=i)).isoformat(),
                     "open":close,"high":close+1,"low":close-1,
                     "close":close,"volume":10000})
    if breakout:
        bars[-1].update({"open":101,"high":115,"low":99,"close":111,"volume":20000})
    return bars

class SupplementalResearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry=daily_report.read_json(ROOT/"strategy_registry.json")
        cls.config=daily_report.read_json(ROOT/"supplemental_assumptions_v1.json")
    def test_all_ten_have_labeled_parameters(self):
        self.assertEqual(set(self.config["strategies"]),
                         {s["id"] for s in self.registry["strategies"]})
        for sid,entry in self.config["strategies"].items():
            self.assertGreater(len(entry["parameters"]),1)
            for key,value in entry["parameters"].items():
                self.assertIn(value["tag"],("原文明确","原文示例","新增假设"))
                self.assertTrue(value["meaning"])
    def test_full_universe_snapshot_is_nontrading(self):
        outputs=supplemental_research.evaluate_all(self.registry,fixtures(),self.config)
        self.assertEqual(len(outputs),10)
        self.assertEqual(len(set(x["strategy_id"] for x in outputs)),10)
        self.assertTrue(all(not x["orders_enabled"] and not x["confirmed_trade_signal"] for x in outputs))
    def test_turtle_breakout_excludes_current_high_from_prior(self):
        outputs=supplemental_research.evaluate_all(self.registry,fixtures(breakout=True),self.config)
        turtle=next(x for x in outputs if x["strategy_id"]=="03_turtle")
        self.assertTrue(turtle["research_candidate"])
        self.assertEqual(turtle["status"],"OHLCV_BREAKOUT_OBSERVATION")
        self.assertLess(turtle["evidence"]["turtle20_entry_level"],115)
        self.assertTrue(turtle["evidence"]["turtle20_touch"])
        self.assertFalse(turtle["orders_enabled"])
    def test_original_sepa_data_still_missing(self):
        outputs=supplemental_research.evaluate_all(self.registry,fixtures(breakout=True),self.config)
        sepa=outputs[0]
        self.assertEqual(sepa["strategy_id"],"01_sepa")
        self.assertTrue(sepa["missing_required_evidence"])
        self.assertFalse(sepa["confirmed_trade_signal"])
    def test_bad_policy_purpose_rejected(self):
        config=copy.deepcopy(self.config)
        config["purpose"]="production"
        with self.assertRaisesRegex(ValueError,"PRODUCTION_UNAUTHORIZED"):
            supplemental_research.evaluate_all(self.registry,fixtures(),config)
    def test_unlabeled_parameter_rejected(self):
        config=copy.deepcopy(self.config)
        config["strategies"]["03_turtle"]["parameters"]["entry_1"]["tag"]="unsupported"
        with self.assertRaisesRegex(ValueError,"UNTAGGED_ASSUMPTION"):
            supplemental_research.evaluate_all(self.registry,fixtures(),config)
    def test_does_not_use_future_bar(self):
        prefix=fixtures(breakout=True)
        earlier=supplemental_research.evaluate_all(self.registry,prefix,self.config)
        future=copy.deepcopy(prefix)
        future.append({"date":"2025-09-01","open":900,"high":1000,"low":1,"close":500,"volume":10**9})
        earlier_again=supplemental_research.evaluate_all(self.registry,future[:-1],self.config)
        self.assertEqual(earlier,earlier_again)
    def test_flat_price_is_no_candidate_and_no_nan(self):
        bars=fixtures()
        for bar in bars:
            bar.update({"open":100,"high":100,"low":100,"close":100,"volume":1000})
        result=supplemental_research.evaluate_all(self.registry,bars,self.config)
        self.assertTrue(all(not x["research_candidate"] for x in result))
        self.assertTrue(all(x["orders_enabled"] is False for x in result))
    def test_short_history_blocks_everything(self):
        result=supplemental_research.evaluate_all(self.registry,fixtures()[:25],self.config)
        self.assertEqual(len(result),10)
        self.assertTrue(all(x["status"]=="INSUFFICIENT_HISTORY" for x in result))

if __name__=="__main__":
    unittest.main()
