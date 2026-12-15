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

    def test_positive_in_memory_normalization_and_v112_schema(self):
        rows, audit = m.load_verified_alpaca(self.root)
        self.assertEqual(audit["status"], "PASS")
        self.assertEqual(audit["sessions"], 16)
        self.assertFalse(audit["orders_enabled"])
        self.assertFalse(audit["generated_price_csv"])
        self.assertEqual(tuple(rows[0]), ("date", "source", "quality",
                          "SOXS_open", "SOXS_close", "SOXX_open", "SOXX_close",
                          "QQQ_open", "QQQ_close"))
        self.assertEqual(rows[0]["date"], "2026-08-07")
        self.assertEqual(rows[-1]["date"], "2026-08-28")
        self.assertTrue(all(x["quality"] == "source_verified" for x in rows))
        self.assertFalse((self.root / "soxs_forward_alpaca.csv").exists())
        m.audit_direct(self.root)
        self.assertTrue((self.root / "soxs_forward_audit.json").exists())
        self.assertFalse((self.root / "soxs_forward_alpaca.csv").exists())

    def test_reject_non_sip(self):
        self.audit["feed"] = "iex"
        self.save_audit()
        with self.assertRaisesRegex(ValueError, "ALPACA_SIP"):
            m.load_verified_alpaca(self.root)

    def test_reject_wrong_adjustment(self):
        self.audit["adjustment"] = "all"
        self.save_audit()
        with self.assertRaisesRegex(ValueError, "ALPACA_SIP"):
            m.load_verified_alpaca(self.root)

    def test_reject_frozen_price_break(self):
        self.rows["SOXS"][0].update(open=22.38, high=23.38, low=21.38, close=22.38)
        self.write_symbol("SOXS")
        with self.assertRaisesRegex(ValueError, "FROZEN_PRICE_BREAK"):
            m.load_verified_alpaca(self.root)

    def test_reject_historical_session_gap(self):
        self.rows["SOXS"].pop(4)
        self.write_symbol("SOXS")
        self.audit["symbols"][0]["bars"] -= 1
        self.save_audit()
        with self.assertRaisesRegex(ValueError, "MISSING_OR_EXTRA_SESSIONS"):
            m.load_verified_alpaca(self.root)

    def test_reject_duplicate(self):
        self.rows["QQQ"].insert(3, dict(self.rows["QQQ"][3]))
        self.write_symbol("QQQ")
        self.audit["symbols"][2]["bars"] += 1
        self.save_audit()
        with self.assertRaisesRegex(ValueError, "DUPLICATE_OR_UNSORTED"):
            m.load_verified_alpaca(self.root)

    def test_reject_incomplete_session(self):
        self.audit["latest_complete_ny"] = "2026-08-27"
        self.save_audit()
        with self.assertRaisesRegex(ValueError, "UNFINISHED_SESSION"):
            m.load_verified_alpaca(self.root)

    def test_reject_stale_symbol_end(self):
        self.rows["SOXS"].pop()
        self.write_symbol("SOXS")
        self.audit["symbols"][0].update(
            bars=self.audit["symbols"][0]["bars"] - 1,
            date="2026-08-27", close=self.rows["SOXS"][-1]["close"]
        )
        self.save_audit()
        with self.assertRaisesRegex(ValueError, "UNALIGNED_LATEST_SESSION"):
            m.load_verified_alpaca(self.root)

    def test_no_price_file_created(self):
        m.audit_direct(self.root)
        self.assertFalse((self.root / "soxs_forward_alpaca.csv").exists())
        self.assertFalse((self.root / "normalized.csv").exists())
        self.assertTrue((self.root / "soxs_forward_audit.json").exists())

    def test_direct_dataframe_has_expected_columns(self):
        try:
            import pandas as pd
        except ImportError:
            self.skipTest("pandas not installed")
        frame = m.load_verified_alpaca_frame(self.root)
        self.assertEqual(tuple(frame.columns), m.REPLAY_FIELDS)
        self.assertEqual(len(frame), 16)


    def test_frozen_runner_passes_existing_collector_data_in_memory(self):
        import soxs_v112_direct_runner as runner
        fake = self.root / "v112_forward_engine.py"
        fake.write_text(
            "from pathlib import Path\n"
            "def load_data(path):\n"
            "    raise AssertionError('MUST_USE_DIRECT_IN_MEMORY_DATA')\n"
            "def output_replay(path):\n"
            "    x=load_data(path)\n"
            "    assert len(x)==16\n"
            "    assert x.iloc[0].date == '2026-08-07'\n"
            "    Path(__file__).with_name('frozen_runner_called.ok').write_text('OK')\n",
            encoding="utf-8",
        )
        audit = runner.run(self.root, fake)
        self.assertEqual(audit["status"], "PASS")
        self.assertTrue((self.root / "frozen_runner_called.ok").is_file())
        self.assertFalse((self.root / "soxs_forward_alpaca.csv").exists())
        self.assertFalse((self.root / "normalized.csv").exists())



    def split_fixture(self):
        for item in self.audit["symbols"]:
            symbol = item["symbol"]
            rows = self.rows[symbol]
            if symbol == "SOXX":
                for bar in rows:
                    for key in ("open","high","low","close"):
                        bar[key] = round(bar[key]/3, 2)
            for day in m.sessions(dt.date(2026,8,31), dt.date(2026,11,5)):
                price = rows[-1]["close"]
                if symbol == "SOXX":
                    price = {"2026-11-04":150.14,"2026-11-05":131.90}.get(str(day),price)
                rows.append(dict(date=str(day),open=price,high=price+1,low=price-1,
                                 close=price,volume=1000))
            item.update(bars=len(rows),date=rows[-1]["date"],close=rows[-1]["close"])
            self.write_symbol(symbol)
        self.audit["latest_complete_ny"] = "2026-11-05"
        self.save_audit()

    def test_split_units_only_for_monitoring(self):
        self.split_fixture()
        rows,audit = m.load_verified_alpaca(self.root)
        self.assertEqual(audit["soxx_anchor_multiplier"],3)
        self.assertEqual(rows[0]["SOXX_open"],181.73)
        self.assertFalse(audit["orders_enabled"])
        with self.assertRaisesRegex(ValueError,"FROZEN_PRICE_BREAK_OR_SPLIT"):
            m.load_verified_alpaca_frame(self.root)

    def test_split_keeps_original_anchor_tolerance(self):
        self.split_fixture()
        self.rows["SOXX"][1]["open"] += .02
        self.write_symbol("SOXX")
        with self.assertRaisesRegex(ValueError,"FIRST_NEW_ANCHOR_MISMATCH"):
            m.load_verified_alpaca(self.root)

    def test_reject_mixed_split_units(self):
        self.split_fixture()
        bar = self.rows["SOXX"][-2]
        for key in ("open","high","low","close"):
            bar[key] *= 3
        self.write_symbol("SOXX")
        with self.assertRaisesRegex(ValueError,"SOXX_SPLIT_BOUNDARY_MISMATCH"):
            m.load_verified_alpaca(self.root)

if __name__ == "__main__":
    unittest.main()
