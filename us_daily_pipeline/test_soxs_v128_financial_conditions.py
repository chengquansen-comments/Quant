"""Test v12.8 exact 4-week historic-vintage finance-condition gate (offline)."""
import unittest
import soxs_v128_financial_conditions as f

class FinancialGateTests(unittest.TestCase):
    def p(self,vintage="2026-10-07",rows=None):
        if rows is None:rows=[("2026-10-02","0.15"),("2026-09-04","-0.10")]
        return {"realtime_start":vintage,"realtime_end":vintage,
          "observations":[{"date":d,"value":v,
             "realtime_start":vintage,"realtime_end":vintage} for d,v in rows]}
    def test_three_series_frozen(self):
        self.assertEqual(f.SERIES,("NFCI","ANFCI","NFCICREDIT"))
    def test_four_thresholds_frozen(self):
        self.assertEqual(f.THRESHOLDS,
            {"NFCI_4W_TIGHTEN":.15,"ANFCI_4W_TIGHTEN":.20,
             "CREDIT_4W_TIGHTEN":.15,"CREDIT_EARLY_SEMI_DIVERGENCE":.10})
    def test_one_completed_trading_week(self):
        self.assertEqual(f.select_signals(2026)[-1],"2026-07-02")
    def test_full_vintage(self):
        x=f.snapshot_delta(self.p(),"2026-10-07")
        self.assertEqual(x["status"],"EXACT_DATE_VINTAGE_PASS")
        self.assertAlmostEqual(x["delta4"],.25)
    def test_wrong_top_level_vintage(self):
        with self.assertRaises(ValueError):
            f.snapshot_delta(self.p(vintage="2026-10-08"),"2026-10-07")
    def test_future_observation_rejected(self):
        with self.assertRaises(ValueError):
            f.snapshot_delta(self.p(rows=[("2026-10-09","1.0")]),"2026-10-07")
    def test_revision_after_asof_rejected(self):
        x=self.p()
        x["observations"][0]["realtime_start"]="2026-10-08"
        with self.assertRaises(ValueError):
            f.snapshot_delta(x,"2026-10-07")
    def test_revision_expired_asof_rejected(self):
        x=self.p()
        x["observations"][0]["realtime_end"]="2026-10-06"
        with self.assertRaises(ValueError):
            f.snapshot_delta(x,"2026-10-07")
    def test_four_week_exact_observation_no_proxy(self):
        x=f.snapshot_delta(self.p(rows=[("2026-10-02","1"),("2026-09-05","0")]),"2026-10-07")
        self.assertEqual(x["status"],"MISSING_EXACT_4W_HISTORY")
    def test_staleness_rejects(self):
        x=f.snapshot_delta(self.p(rows=[("2026-09-04","0"),("2026-08-07","-1")]),"2026-10-07")
        self.assertEqual(x["status"],"STALE_INDEX")
    def test_missing_not_zero(self):
        x=f.snapshot_delta(self.p(rows=[("2026-10-02","."),("2026-09-04",".")]),"2026-10-07")
        self.assertEqual(x["status"],"NO_VINTAGE_VALUES")
    def test_inf_rejected(self):
        with self.assertRaises(ValueError):
            f.snapshot_delta(self.p(rows=[("2026-10-02","Infinity")]),"2026-10-07")
    def test_nan_rejected(self):
        with self.assertRaises(ValueError):
            f.snapshot_delta(self.p(rows=[("2026-10-02","NaN")]),"2026-10-07")
    def test_bad_too_large(self):
        with self.assertRaises(ValueError):
            f.snapshot_delta(self.p(rows=[("2026-10-02","101")]),"2026-10-07")
    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            f.snapshot_delta(self.p(rows=[("2026-10-02","0"),("2026-10-02","1")]),"2026-10-07")
    def test_no_future_signal_return(self):
        self.assertNotIn("2026-07-07",f.select_signals(2026))
    def test_pre_frozen_signal_year(self):
        with self.assertRaises(ValueError): f.select_signals(2015)

if __name__=="__main__":unittest.main()
