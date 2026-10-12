"""Market-relative study: benchmark matched dates, no fake alpha or orders."""
import csv
import datetime as dt
import json
import pathlib
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import market_relative_study as m
import historical_event_study as study
ROOT=pathlib.Path(__file__).resolve().parent

class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.spy={
            "2026-01-02":{"open":"100","close":"100"},
            "2026-01-03":{"open":"105","close":"105"},
            "2026-01-04":{"open":"108","close":"108"}
        }
    def test_market_excess_has_consistent_cost_for_same_spy(self):
        event={"symbol":"SPY","strategy_id":"03_turtle","signal_index":230,
               "signal_date":"2026-01-01","entry_date":"2026-01-02","direction":"LONG",
               "actual_trade":False,
               "horizons":{"1":{"exit_date":"2026-01-03","gross_return":0.05,"net_return":0.047}}}
        rows,missing=m.enrich([event],self.spy)
        self.assertEqual(missing,0)
        self.assertEqual(len(rows),1)
        self.assertAlmostEqual(rows[0]["gross_minus_spy_gross"],0)
        self.assertAlmostEqual(rows[0]["net_minus_spy_gross"],-0.003)
    def test_short_benchmark_sign_reversed(self):
        event={"symbol":"AAPL","strategy_id":"09_macd_rsi","signal_index":230,
               "signal_date":"2026-01-01","entry_date":"2026-01-02","direction":"SHORT",
               "actual_trade":False,
               "horizons":{"1":{"exit_date":"2026-01-03","gross_return":0.02,"net_return":0.017}}}
        rows,_=m.enrich([event],self.spy)
        self.assertAlmostEqual(rows[0]["hypothetical_benchmark_signed_gross"],-0.05)
        self.assertAlmostEqual(rows[0]["net_minus_spy_gross"],0.067)
    def test_missing_benchmark_dates_not_fabricated(self):
        event={"symbol":"AAPL","strategy_id":"03_turtle","signal_index":230,
               "signal_date":"2026-01-01","entry_date":"2026-01-02","direction":"LONG",
               "actual_trade":False,
               "horizons":{"5":{"exit_date":"2026-01-07","gross_return":0.05,"net_return":0.047}}}
        rows,missing=m.enrich([event],self.spy)
        self.assertEqual(rows,[])
        self.assertEqual(missing,1)
    def test_overlap_adjusts_count(self):
        rows=[]
        for index in [230,231,240]:
            rows.append({"strategy_id":"03_turtle","symbol":"AAPL",
                "signal_index":index,"signal_date":"2026-01-03",
                "horizon":5,"gross_minus_spy_gross":0.04,
                "net_minus_spy_gross":0.037,
                "research_candidate_gross":0.05,
                "hypothetical_benchmark_signed_gross":0.01})
        result=m.summarize(rows,5)
        self.assertEqual(result["matched_event_count"],3)
        self.assertEqual(result["nonoverlap_matched_event_count"],2)
        self.assertEqual(result["net_fee_stress"]["15"],0.047)
    def test_exclude_spy_from_comparison(self):
        rows=[
         {"symbol":"SPY","strategy_id":"03_turtle","signal_index":230,"signal_date":"2026-01-03","horizon":20,"net_minus_spy_gross":-0.003,"gross_minus_spy_gross":0,"research_candidate_gross":0.05,"hypothetical_benchmark_signed_gross":0.05},
         {"symbol":"AAPL","strategy_id":"03_turtle","signal_index":230,"signal_date":"2026-01-03","horizon":20,"net_minus_spy_gross":0.04,"gross_minus_spy_gross":0.043,"research_candidate_gross":0.06,"hypothetical_benchmark_signed_gross":0.017}
        ]
        self.assertEqual(m.summarize(rows,20,exclude_spy=True)["matched_event_count"],1)
        self.assertAlmostEqual(m.summarize(rows,20,exclude_spy=True)["mean_net_minus_spy_gross"],0.04)
    def test_actual_trading_prohibited(self):
        event={"actual_trade":True,"direction":"LONG","entry_date":"2026-01-02",
               "horizons":{}}
        with self.assertRaisesRegex(ValueError,"invalid historical nontrading event"):
            m.enrich([event],self.spy)
    def test_provenance_and_no_alpha_integration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            (root/"output").mkdir()
            (root/"source").mkdir()
            for name in ["strategy_registry.json","supplemental_assumptions_v1.json"]:
                shutil.copy(ROOT/name,root/name)
            shutil.copy(ROOT/"source"/"top_10_trading_systems.md",root/"source"/"top_10_trading_systems.md")
            bars=[]
            for i in range(225):
                date=(dt.date(2025,1,1)+dt.timedelta(days=i)).isoformat()
                bars.append({"date":date,"open":100.0,"high":101.0,"low":99.0,"close":100.0,"volume":1000})
            with (root/"output"/"SPY.csv").open("w",newline="") as f:
                writer=csv.DictWriter(f,fieldnames=["date","open","high","low","close","volume"])
                writer.writeheader();writer.writerows(bars)
            audit={"status":"PASS","provider":"alpaca","feed":"sip",
                   "symbols":[{"symbol":"SPY","date":bars[-1]["date"],"bars":len(bars),"close":100.0}]}
            (root/"output"/"alpaca_audit.json").write_text(json.dumps(audit))
            study.run(root)
            result=m.run(root)
            self.assertEqual(result["status"],"PASS_EXPLORATORY_NOT_ALPHA")
            self.assertFalse(result["orders_enabled"])
            self.assertFalse(result["alpha_claim_allowed"])
            self.assertTrue((root/"output"/"market_relative_study.md").is_file())
if __name__=="__main__":
    unittest.main()
