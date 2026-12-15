"""SOXS pre-existing strategy MONITOR history gates; no new strategies or trades."""
import datetime as dt
import math
import unittest

from soxs_monitor_indicators import START, SYMBOLS, compute_metrics, sessions, weeks_from_dates

class SOXSMonitorIndicatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.days=sessions(START,dt.date(2026,10,12))
        cls.values={}
        for k,sym in enumerate(SYMBOLS):
            cls.values[sym]={d:100+(n+1)*(1+k*.1) for n,d in enumerate(cls.days)}

    def test_full_2025_backfill_enough_history(self):
        self.assertGreater(len(self.days),350)
        self.assertEqual(self.days[0],START)

    def test_complete_week_excludes_current_monday(self):
        weekly=weeks_from_dates(self.days,self.values["SOXX"])
        self.assertEqual(weekly[-1][0],dt.date(2026,10,9))
        self.assertGreater(len(weekly),75)

    def test_partial_early_week_not_used(self):
        weekly=weeks_from_dates(self.days,self.values["SOXS"])
        self.assertEqual(weekly[0][0],dt.date(2025,1,10))

    def test_holiday_friday_exchanges_close_thursday(self):
        days=sessions(dt.date(2025,6,30),dt.date(2025,7,7))
        weekly=weeks_from_dates(days,{d:float(i+1) for i,d in enumerate(days)})
        self.assertIn(dt.date(2025,7,3),[d for d,_ in weekly])

    def test_expected_current_week_rollup(self):
        x=compute_metrics(self.days,self.values)
        self.assertEqual(x["status"],"PASS")
        self.assertEqual(x["latest_daily_session"],"2026-10-12")
        for symbol in SYMBOLS:
            m=x["metrics"][symbol]
            self.assertEqual(m["last_complete_week"],"2026-10-09")
            self.assertIsNotNone(m["10week_sma"])
            self.assertIsNotNone(m["30week_sma"])
            self.assertIsNotNone(m["200day_sma"])
            self.assertGreater(m["complete_weeks"],75)
        self.assertFalse(x["orders_enabled"])
        self.assertEqual(x["frozen_v19_signal"],"NOT_COMPUTED_ENGINE_NOT_DEPLOYED")

    def test_4week_relative_uses_closed_weeks(self):
        x=compute_metrics(self.days,self.values)
        s=x["metrics"]["SOXX"]
        q=x["metrics"]["QQQ"]
        self.assertAlmostEqual(x["relative_strength"]["SOXX_minus_QQQ_4week_return_pp"],
          round(s["4week_close_return_pct"]-q["4week_close_return_pct"],4))

    def test_missing_day_fail_closed(self):
        broken={sym:dict(rows) for sym,rows in self.values.items()}
        broken["SOXX"].pop(self.days[-20])
        with self.assertRaisesRegex(ValueError,"MISSING_NYSE_SESSIONS"):
            compute_metrics(self.days,broken)

    def test_short_history_rejected(self):
        days=self.days[-100:]
        with self.assertRaisesRegex(ValueError,"INSUFFICIENT_250_DAILY_HISTORY"):
            compute_metrics(days,{sym:{d:self.values[sym][d] for d in days} for sym in SYMBOLS})

    def test_10week_differs_from_daily_200(self):
        x=compute_metrics(self.days,self.values)
        m=x["metrics"]["SOXX"]
        self.assertNotEqual(m["10week_sma"],m["200day_sma"])

    def test_complete_closed_last_friday(self):
        prior=self.days[:-1]
        x=compute_metrics(prior,{sym:{d:rows[d] for d in prior} for sym,rows in self.values.items()})
        self.assertEqual(x["metrics"]["SOXX"]["last_complete_week"],"2026-10-09")

class ObservedShortRiskTests(unittest.TestCase):
    def setUp(self):
        self.days = sessions(dt.date(2026, 10, 9), dt.date(2026, 10, 16))
        self.prices = {d: (100,100,99,100) for d in self.days}

    def risk(self):
        from soxs_monitor_indicators import observed_short_risk
        return observed_short_risk(self.days, self.prices)

    def test_weekend_and_close_only_miss(self):
        self.prices[self.days[1]] = (101,116,99,101)
        r = self.risk()
        self.assertAlmostEqual(r["peak_loss_ratio"], 1.16*1.00036 + .05*3/365 - 1)
        self.assertEqual(r["first_high_hit"], "2026-10-12")
        self.assertFalse(r["first_hit_at_open"])
        self.assertTrue(r["close_only_missed"])
        self.assertIsNone(r["first_close_hit"])

    def test_gap_with_later_close_confirmation(self):
        self.prices[self.days[1]] = (116,116,99,110)
        self.prices[self.days[2]] = (111,118,109,117)
        r = self.risk()
        self.assertTrue(r["first_hit_at_open"])
        self.assertEqual(r["first_close_hit"], "2026-10-13")
        self.assertFalse(r["close_only_missed"])
        self.assertAlmostEqual(r["peak_loss_ratio"],1.18*1.00036 + .05*(3+1.1)/365 - 1)

    def test_exact_threshold_and_no_hit(self):
        self.assertIsNone(self.risk()["first_hit_at_open"])
        high = (100*1.15-100*(.05*3/365))/1.00036
        self.prices[self.days[1]] = (100,high,99,100)
        self.assertEqual(self.risk()["first_high_hit"], "2026-10-12")
        self.prices[self.days[1]] = (100,high-1e-7,99,100)
        self.assertIsNone(self.risk()["first_high_hit"])

    def test_invalid_ohlc_and_gap(self):
        for row in [(0,100,0,0), (99,math.nan,99,100), (99,99,98,100)]:
            self.prices[self.days[0]] = row
            with self.assertRaisesRegex(ValueError,"INVALID_SOXS_OHLC"):
                self.risk()
        self.days.pop(2)
        with self.assertRaisesRegex(ValueError,"INCOMPLETE_SOXS_WINDOW"):
            self.risk()

    def test_inspect_preserves_metrics_and_checks_bytes(self):
        import hashlib
        import tempfile
        from pathlib import Path
        from soxs_monitor_indicators import inspect_raw
        days = sessions(START, self.days[-1])
        expected = compute_metrics(days,{s: dict.fromkeys(days,100.) for s in SYMBOLS})
        raw = "date,open,high,low,close,volume\n" + "".join(
            f"{d},100,{116 if d==days[-1] else 101},99,100,200\n" for d in days)
        blob = raw.encode()
        verified = dict(last=str(days[-1]), frozen_overlap_verified=True,
                        first_new_anchor_verified=True,status="PASS",
                        in_memory_snapshot_sha256="fixture",
                        raw_sha256=dict.fromkeys(SYMBOLS,hashlib.sha256(blob).hexdigest()))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for sym in SYMBOLS:
                (root/(sym+".csv")).write_bytes(blob)
            out = inspect_raw(root,verified)
            risk = out["metrics"]["SOXS"].pop("observed_short_risk_5d")
            self.assertTrue(risk["close_only_missed"])
            self.assertFalse(risk["orders_enabled"])
            for key, value in expected.items():
                self.assertEqual(out[key],value)
            (root/"SOXS.csv").write_bytes(blob+b"\n")
            with self.assertRaisesRegex(ValueError,"RAW_SOURCE_HASH_MISMATCH"):
                inspect_raw(root,verified)

if __name__=="__main__":
    unittest.main()
