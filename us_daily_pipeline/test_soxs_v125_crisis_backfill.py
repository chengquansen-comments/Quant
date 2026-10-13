"""Fail-closed no-network unit tests for SOXS v12.5 crisis ALFRED backfill."""
import unittest
import soxs_v125_crisis_backfill as m


def payload(vintage="2026-10-07", items=None):
    items = items if items is not None else [("2026-09-30", "30"), ("2026-08-31", "26")]
    return {"realtime_start":vintage,"realtime_end":vintage,
            "observations":[{"date":d,"value":v,
                "realtime_start":vintage,"realtime_end":vintage} for d,v in items]}


class CrisisBackfillTests(unittest.TestCase):
    def test_frozen_six_crises(self):
        self.assertEqual(set(m.CRISES),{2018,2020,2022,2024,2025,2026})
        self.assertEqual(m.CRISES[2020],("2020-02-19","2020-03-12"))
    def test_frozen_sha_nonempty(self):
        self.assertEqual(len(m.FROZEN_CRISIS_SHA256),64)
    def test_crisis_window_selection_is_complete_sessions(self):
        for year in m.CRISES:
            selection=m.signal_selection(year)
            self.assertEqual(len(set(d for d,_ in selection)),len(selection))
            self.assertEqual([d for d,_ in selection],sorted(d for d,_ in selection))
            for d,phase in selection:
                self.assertIn(m.date(d),m.nyse_sessions(m.date(d),m.date(d)))
                self.assertIn(phase,("PRE","EARLY","TAIL"))
    def test_six_prior_weeks(self):
        for year in m.CRISES:
            self.assertEqual(sum(p=="PRE" for _,p in m.signal_selection(year)),6)
    def test_no_post_crisis_tail(self):
        for year in m.CRISES:
            self.assertLessEqual(max(d for d,_ in m.signal_selection(year)),
                                 m.CRISES[year][1])
    def test_vintage_two_complete_sessions(self):
        self.assertEqual(m.vintage_cutoff("2026-10-09"),"2026-10-07")
    def test_weekend_signal_rejected(self):
        with self.assertRaises(ValueError):m.vintage_cutoff("2026-10-10")
    def test_month_end_exact(self):
        self.assertEqual(m.month_end_session("2026-10-09"),"2026-09-30")
        self.assertEqual(m.month_end_session("2026-10-09",2),"2026-08-31")
    def test_month_end_valid(self):
        x=m.monthly_point(payload(),"2026-09-30","2026-10-07","VIX")
        self.assertEqual(x["value"],30.)
    def test_missing_exact_month_end_rejected(self):
        x=m.monthly_point(payload(items=[("2026-09-29","30")]),"2026-09-30","2026-10-07","VIX")
        self.assertEqual(x["status"],"MONTH_END_OBSERVATION_MISSING")
    def test_value_missing_is_not_backfilled(self):
        x=m.monthly_point(payload(items=[("2026-09-30",".")]),"2026-09-30","2026-10-07","VIX")
        self.assertEqual(x["status"],"MONTH_END_VALUE_NOT_AVAILABLE")
    def test_signal_month_end_after_vintage_blocked(self):
        x=m.monthly_point(payload(vintage="2026-09-29"),"2026-09-30","2026-09-29","VIX")
        self.assertEqual(x["status"],"MONTH_END_AFTER_ASOF_CUTOFF")
    def test_wrong_realtime_snapshot_rejected(self):
        with self.assertRaises(ValueError):m.monthly_point(payload(vintage="2026-10-08"),"2026-09-30","2026-10-07","VIX")
    def test_revision_after_vintage_rejected(self):
        p=payload();p["observations"][0]["realtime_start"]="2026-10-08"
        with self.assertRaises(ValueError):m.monthly_point(p,"2026-09-30","2026-10-07","VIX")
    def test_negative_or_nan_vix_rejected(self):
        for invalid in ("-2","NaN"):
            with self.subTest(value=invalid),self.assertRaises(ValueError):
                m.monthly_point(payload(items=[("2026-09-30",invalid)]),
                                "2026-09-30","2026-10-07","VIX")
    def test_all_five_frozen_rules_no_search(self):
        f={
            "VIX":{"prior_month":{"status":"MONTH_END_ASOF_VALID","value":31}},
            "DGS10":{"prior_month":{"status":"MONTH_END_ASOF_VALID","value":3.0},
                     "two_months_prior":{"status":"MONTH_END_ASOF_VALID","value":3.5}},
            "HY_OAS":{"prior_month":{"status":"MONTH_END_ASOF_VALID","value":5.1},
                      "two_months_prior":{"status":"MONTH_END_ASOF_VALID","value":4.4}},
        }
        self.assertEqual(m.derive_rules(f),{x:True for x in m.RULES})
    def test_unknown_is_not_false(self):
        self.assertIsNone(m.derive_rules({})["YIELD_FALL30"])
        self.assertIsNone(m.derive_rules({})["HY_WIDEN60"])
    def test_no_credit_proxy(self):
        f={"VIX":{"prior_month":{"status":"MONTH_END_ASOF_VALID","value":35}}}
        self.assertIsNone(m.derive_rules(f)["VIX25_HYWIDEN"])
        self.assertTrue(m.derive_rules(f)["VIX_HIGH30"])


if __name__=="__main__": unittest.main()
