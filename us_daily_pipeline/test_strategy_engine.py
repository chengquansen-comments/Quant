"""Original Markdown provenance and price-only Turtle tests."""
import datetime as dt
import pathlib
import sys
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import daily_report
import strategy_engine

HERE=pathlib.Path(__file__).resolve().parent

class OriginalStrategyTests(unittest.TestCase):
    def test_original_source_sha_and_ten_quotes(self):
        registry=daily_report.read_json(HERE/"strategy_registry.json")
        source=daily_report.inspect_source(registry,HERE)
        self.assertEqual(source["status"],"PRIMARY_SOURCE_MAPPED")
        self.assertEqual(source["verified"],10)
    def test_turtle_uses_previous_bars_only(self):
        rows=[]
        for i in range(56):
            rows.append({"date":(dt.date(2025,1,1)+dt.timedelta(days=i)).isoformat(),
                         "high":100.0,"low":50.0,"close":75.0,"open":75.0,"volume":100.0})
        rows[-1]["high"]=101.0
        rows[-1]["low"]=49.0
        evidence=strategy_engine.observe_turtle(rows)
        self.assertTrue(evidence["breakout_20_high_crossed"])
        self.assertTrue(evidence["breakout_55_high_crossed"])
        self.assertTrue(evidence["reverse_10_low_crossed"])
        self.assertTrue(evidence["reverse_20_low_crossed"])
        self.assertEqual(evidence["prior_20_high"],100.0)
        self.assertEqual(evidence["prior_55_high"],100.0)
    def test_turtle_not_trade_execution(self):
        registry=daily_report.read_json(HERE/"strategy_registry.json")
        rows=[{"date":"2026-01-01","high":10.0,"low":9.0,"close":9.5,"open":9.5,"volume":100}]*56
        result=strategy_engine.analyze(registry["strategies"][2],rows)
        self.assertEqual(result["status"],"PRICE_OBSERVATION_ONLY")
        self.assertFalse(result["tradable"])
        self.assertIsNone(result["entry"])
    def test_all_other_strategies_manual_only(self):
        registry=daily_report.read_json(HERE/"strategy_registry.json")
        rows=[{"date":"2026-01-01","high":10.0,"low":9.0,"close":9.5,"open":9.5,"volume":100}]*56
        for spec in registry["strategies"]:
            result=strategy_engine.analyze(spec,rows)
            self.assertFalse(result["tradable"])
            if spec["id"]!="03_turtle":
                self.assertEqual(result["status"],"MANUAL_CONFIRMATION_REQUIRED")

if __name__=="__main__":
    unittest.main()
