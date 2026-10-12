"""Fail-closed SOXS frozen-replay Alpaca adapter unit tests; no credentials needed."""
import csv
import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import soxs_forward_bridge as m


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.temp.name)
        days = [m.OVERLAP] + m.sessions(m.FIRST, dt.date(2026, 8, 28))
        self.rows = {}
        for symbol in m.SYMBOLS:
            rows = []
            for i, day in enumerate(days):
                if day == m.OVERLAP:
                    o = c = m.FROZEN[symbol]
                elif day == m.FIRST:
                    o, c = m.AUG7[symbol]
                else:
                    o = c = m.AUG7[symbol][1] + 0.1 * i
                rows.append({"date": day.isoformat(), "open": o,
                             "high": max(o, c) + 1, "low": min(o, c) - 1,
                             "close": c, "volume": 1000})
            self.rows[symbol] = rows
            self.write_symbol(symbol)
        self.audit = {
            "status": "PASS", "provider": "alpaca", "feed": "sip",
            "adjustment": "split", "latest_complete_ny": days[-1].isoformat(),
            "symbols": [
                {"symbol": symbol, "bars": len(days), "date": days[-1].isoformat(),
                 "close": self.rows[symbol][-1]["close"]}
                for symbol in m.SYMBOLS
            ],
            "failures": [],
        }
        self.save_audit()

    def tearDown(self):
        self.temp.cleanup()

    def write_symbol(self, symbol):
        with (self.root / (symbol + ".csv")).open("w", newline="") as fd:
            writer = csv.DictWriter(fd, fieldnames=m.RAW_FIELDS)
            writer.writeheader()
            writer.writerows(self.rows[symbol])

    def save_audit(self):
        (self.root / "alpaca_audit.json").write_text(json.dumps(self.audit))

    def test_positive_normalization_and_v112_schema(self):
        audit = m.convert(self.root, self.root / "normalized.csv")
        self.assertEqual(audit["status"], "PASS")
        self.assertEqual(audit["sessions"], 16)
        self.assertFalse(audit["orders_enabled"])
        with (self.root / "normalized.csv").open() as fd:
            rows = list(csv.DictReader(fd))
        self.assertEqual(tuple(rows[0]), m.REPLAY_FIELDS)
        self.assertEqual(rows[0]["date"], "2026-08-07")
        self.assertEqual(rows[-1]["date"], "2026-08-28")
        self.assertTrue(all(x["quality"] == "source_verified" for x in rows))

    def test_reject_non_sip(self):
        self.audit["feed"] = "iex"
        self.save_audit()
        with self.assertRaisesRegex(ValueError, "ALPACA_SIP"):
            m.convert(self.root, self.root / "normalized.csv")

    def test_reject_wrong_adjustment(self):
        self.audit["adjustment"] = "all"
        self.save_audit()
        with self.assertRaisesRegex(ValueError, "ALPACA_SIP"):
            m.convert(self.root, self.root / "normalized.csv")

    def test_reject_frozen_price_break(self):
        self.rows["SOXS"][0].update(open=22.38, high=23.38, low=21.38, close=22.38)
        self.write_symbol("SOXS")
        with self.assertRaisesRegex(ValueError, "FROZEN_PRICE_BREAK"):
            m.convert(self.root, self.root / "normalized.csv")

    def test_reject_historical_session_gap(self):
        self.rows["SOXS"].pop(4)
        self.write_symbol("SOXS")
        self.audit["symbols"][0]["bars"] -= 1
        self.save_audit()
        with self.assertRaisesRegex(ValueError, "MISSING_OR_EXTRA_SESSIONS"):
            m.convert(self.root, self.root / "normalized.csv")

    def test_reject_duplicate(self):
        self.rows["QQQ"].insert(3, dict(self.rows["QQQ"][3]))
        self.write_symbol("QQQ")
        self.audit["symbols"][2]["bars"] += 1
        self.save_audit()
        with self.assertRaisesRegex(ValueError, "DUPLICATE_OR_UNSORTED"):
            m.convert(self.root, self.root / "normalized.csv")

    def test_reject_incomplete_session(self):
        self.audit["latest_complete_ny"] = "2026-08-27"
        self.save_audit()
        with self.assertRaisesRegex(ValueError, "UNFINISHED_SESSION"):
            m.convert(self.root, self.root / "normalized.csv")

    def test_reject_stale_symbol_end(self):
        self.rows["SOXS"].pop()
        self.write_symbol("SOXS")
        self.audit["symbols"][0].update(
            bars=self.audit["symbols"][0]["bars"] - 1,
            date="2026-08-27", close=self.rows["SOXS"][-1]["close"]
        )
        self.save_audit()
        with self.assertRaisesRegex(ValueError, "UNALIGNED_LATEST_SESSION"):
            m.convert(self.root, self.root / "normalized.csv")

    def test_immutable_result(self):
        m.convert(self.root, self.root / "normalized.csv")
        with self.assertRaises(FileExistsError):
            m.convert(self.root, self.root / "normalized.csv")


if __name__ == "__main__":
    unittest.main()
