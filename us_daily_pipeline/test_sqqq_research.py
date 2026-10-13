"""Synthetic-source tests only. No claims about actual SQQQ results."""
import csv
import datetime as dt
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sqqq_research as m


class SQQQResearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.days = [dt.date.fromisoformat(s) for s in (
            "2026-09-28", "2026-09-29", "2026-09-30", "2026-10-01",
            "2026-10-02", "2026-10-05", "2026-10-06", "2026-10-07")]
        self.prices = {"SQQQ": [100, 99, 98, 97, 96, 95, 94, 93],
                       "QQQ": [100, 101, 102, 103, 104, 105, 106, 107]}
        self.audit = {"status": "PASS", "provider": "alpaca", "feed": "sip",
                      "adjustment": "split", "latest_complete_ny": "2026-10-07",
                      "failures": [], "symbols": []}
        self.write_all()

    def tearDown(self):
        self.tmp.cleanup()

    def write_all(self):
        self.audit["symbols"] = []
        for sym in m.SYMBOLS:
            with (self.root / (sym + ".csv")).open("w", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=m.SCHEMA)
                writer.writeheader()
                for day, px in zip(self.days, self.prices[sym]):
                    writer.writerow({"date": day.isoformat(), "open": px,
                                     "high": px + 1, "low": px - 1,
                                     "close": px, "volume": 100000})
            self.audit["symbols"].append({"symbol": sym, "bars": len(self.days),
                "date": self.days[-1].isoformat(), "close": self.prices[sym][-1]})
        (self.root / "alpaca_audit.json").write_text(json.dumps(self.audit))

    def test_positive_source_gate_no_extra_prices(self):
        bars, meta = m.read_verified(self.root, min_sessions=6)
        self.assertEqual(len(bars), 8)
        self.assertEqual(meta["feed"], "sip")
        self.assertEqual(set(p.name for p in self.root.iterdir()),
                         {"SQQQ.csv", "QQQ.csv", "alpaca_audit.json"})

    def test_wrong_feed_or_adjustment_rejected(self):
        for key, val in (("feed", "iex"), ("adjustment", "raw")):
            self.audit[key] = val
            self.write_all()
            with self.assertRaisesRegex(ValueError, "REQUIRE_ALPACA"):
                m.read_verified(self.root, min_sessions=6)
            self.audit[key] = "sip" if key == "feed" else "split"

    def test_gap_or_duplicate_rejected(self):
        self.days.pop(4)
        for sym in m.SYMBOLS: self.prices[sym].pop(4)
        self.write_all()
        with self.assertRaisesRegex(ValueError, "GAP_OR_NON_EXCHANGE"):
            m.read_verified(self.root, min_sessions=6)
        self.days.insert(4, self.days[3])
        for sym in m.SYMBOLS: self.prices[sym].insert(4, self.prices[sym][3])
        self.write_all()
        with self.assertRaisesRegex(ValueError, "DUPLICATE_OR_UNSORTED"):
            m.read_verified(self.root, min_sessions=6)

    def test_borrow_cost_reduces_equity(self):
        bars, _ = m.read_verified(self.root, min_sessions=6)
        clean, _ = m.replay(bars, .5)
        costly, _ = m.replay(bars, .5, trade_bps=15, borrow_annual_pct=15)
        self.assertGreater(clean[-1][1], costly[-1][1])
        self.assertGreater(clean[-1][1], 1)

    def test_flat_position_no_pnl(self):
        bars, _ = m.read_verified(self.root, min_sessions=6)
        flat, _ = m.replay(bars, 0, 30, 15)
        self.assertTrue(all(v == 1 for _, v in flat))

    def test_first_day_no_forward_look_and_final_liquidation(self):
        bars, _ = m.read_verified(self.root, min_sessions=6)
        path, fees = m.replay(bars, .5, 15)
        self.assertEqual(path[0][1], 1)
        self.assertGreater(fees["transaction_cost_paid"], .5 * .0015)
        self.assertLess(path[-1][1], m.replay(bars, .5)[0][-1][1])

    def test_fail_closed_on_partial_or_wrong_calendar(self):
        self.audit["status"] = "PARTIAL_OR_FAILED"
        self.write_all()
        with self.assertRaisesRegex(ValueError, "REQUIRE_ALPACA"):
            m.research(self.root, min_sessions=6)

    def test_output_disclaims_returns_and_orders(self):
        result = m.research(self.root, min_sessions=6)
        self.assertFalse(result["alpha_claim_allowed"])
        self.assertFalse(result["economic_performance_verified"])
        self.assertFalse(result["automatic_orders_enabled"])
        self.assertEqual(len(result["backtests"]), 21)
        self.assertEqual(result["objective_diagnostics"]["status"], "EXPLORATORY_PRICE_ONLY")
        self.assertIn("MISSING", result["dividend_cashflows"])
        self.assertFalse((self.root / "normalized.csv").exists())


if __name__ == "__main__":
    unittest.main()
