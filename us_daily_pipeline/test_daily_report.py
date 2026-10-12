"""Tests for data and primary-source gates; no fabricated trade signals."""
import csv
import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import daily_report

HERE = pathlib.Path(__file__).resolve().parent

class ReportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.temp.name)
        out = self.root / "output"
        out.mkdir()
        (self.root / "strategy_registry.json").write_text(
            (HERE / "strategy_registry.json").read_text(encoding="utf-8"), encoding="utf-8")
        rows = []
        for i in range(225):
            day = (dt.date(2025, 1, 1) + dt.timedelta(days=i)).isoformat()
            rows.append([day, "10", "11", "9", "10", "1000"])
        with (out / "AAPL.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["date", "open", "high", "low", "close", "volume"])
            w.writerows(rows)
        (out / "alpaca_audit.json").write_text(json.dumps({
            "status": "PASS", "provider": "alpaca", "feed": "sip",
            "symbols": [{"symbol": "AAPL", "bars": 225, "date": rows[-1][0], "close": 10}],
        }), encoding="utf-8")
    def tearDown(self):
        self.temp.cleanup()
    def test_original_source_missing_never_produces_signals(self):
        report = daily_report.run(self.root)
        self.assertEqual(report["source"]["status"], "PRIMARY_SOURCE_MISSING")
        self.assertEqual(report["confirmed_signals"], 0)
        self.assertFalse(report["orders_enabled"])
        entries = json.loads((self.root / "output" / "strategy_results.json").read_text())
        self.assertEqual(len(entries), 10)
        self.assertTrue(all(not x["tradable"] and x["status"] == "NOT_VERIFIED" for x in entries))
        self.assertIn("不是“今日无交易机会”", (self.root / "output" / "daily_report.md").read_text())
    def test_failed_audit_is_rejected(self):
        path = self.root / "output" / "alpaca_audit.json"
        audit = json.loads(path.read_text())
        audit["status"] = "FAIL"
        path.write_text(json.dumps(audit))
        with self.assertRaisesRegex(ValueError, "DATA_GATE_FAILED"):
            daily_report.run(self.root)
    def test_modified_close_is_rejected(self):
        path = self.root / "output" / "alpaca_audit.json"
        audit = json.loads(path.read_text())
        audit["symbols"][0]["close"] = 99
        path.write_text(json.dumps(audit))
        with self.assertRaisesRegex(ValueError, "close mismatch"):
            daily_report.run(self.root)
    def test_source_present_without_mapping_remains_blocked(self):
        (self.root / "source").mkdir()
        (self.root / "source" / "top_10_trading_systems.md").write_text("# test fixture")
        report = daily_report.run(self.root)
        self.assertEqual(report["source"]["status"], "SOURCE_PRESENT_UNMAPPED")
        self.assertEqual(report["confirmed_signals"], 0)
    def test_fake_verified_record_is_rejected(self):
        path = self.root / "strategy_registry.json"
        registry = json.loads(path.read_text())
        registry["strategies"][0]["verified"] = True
        path.write_text(json.dumps(registry))
        with self.assertRaisesRegex(ValueError, "verified rules without original MD"):
            daily_report.run(self.root)

if __name__ == "__main__":
    unittest.main()
