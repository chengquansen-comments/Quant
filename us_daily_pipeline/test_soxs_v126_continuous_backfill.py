"""SOXS v12.6 contiguous calendar and crisis-label tests. No credentials/network."""
import datetime as dt
import unittest
from unittest.mock import patch
import soxs_v126_continuous_backfill as m


class ContinuousTests(unittest.TestCase):
    def test_full_year(self):
        xs=m.continuous_weekly(2021)
        self.assertEqual(len(xs),52)
        self.assertEqual(xs,sorted(set(xs)))
    def test_first_partial_year(self):
        xs=m.continuous_weekly(2016)
        self.assertEqual(xs[0],"2016-02-19")
        self.assertTrue(xs[-1].startswith("2016-12"))
    def test_last_partial_year(self):
        xs=m.continuous_weekly(2026)
        self.assertEqual(xs[-1],"2026-07-02")
        self.assertNotIn("2026-07-07",xs)
    def test_no_year_boundary_duplicate_week(self):
        self.assertNotIn("2018-12-31",m.continuous_weekly(2018))
        self.assertIn("2019-01-04",m.continuous_weekly(2019))
        self.assertIn("2020-12-31",m.continuous_weekly(2020))
        self.assertNotIn("2021-01-01",m.continuous_weekly(2021))
    def test_invalid_year(self):
        with self.assertRaises(ValueError):m.continuous_weekly(2015)
        with self.assertRaises(ValueError):m.continuous_weekly(2027)
    def test_prior_window_is_not_crisis(self):
        label,y=m.phase_at("2020-02-07")
        self.assertEqual((label,y),("PRE_CRISIS_20_NYSE_SESSIONS",2020))
    def test_crisis_signal_late_not_leading(self):
        self.assertEqual(m.phase_at("2020-03-06")[0],"IN_FROZEN_CRISIS")
    def test_control(self):
        self.assertEqual(m.phase_at("2021-06-04")[0],"NONCRISIS_CONTROL")
    def test_all_crises_present(self):
        allsignals={s for year in range(2016,2027) for s in m.continuous_weekly(year)}
        for year,(start,finish) in m.m.CRISES.items():
            self.assertTrue(any(m.phase_at(s)==("IN_FROZEN_CRISIS",year) for s in allsignals))
    def test_weekly_unique_complete(self):
        weeks=[s for year in range(2016,2027) for s in m.continuous_weekly(year)]
        self.assertEqual(len(weeks),len(set(weeks)))
        self.assertEqual(weeks,sorted(weeks))
        for s in weeks:
            self.assertIn(m.m.date(s),m.m.nyse_sessions(m.m.date(s),m.m.date(s)))
    def test_credit_restricted_is_unknown_not_zero(self):
        stub={"signal_date":"2020-02-07","phase":"DUMMY","factors":{
            "VIX":{"prior_month":{"status":"MONTH_END_ASOF_VALID","value":35}},
            "DGS2":{},"DGS10":{}},"rules":{},
            "core3_spot":True,"P0_spot":False}
        with patch.object(m.m,"audit_one",return_value=stub),patch.object(m.m,"SERIES",dict(m.m.SERIES)):
            x=m.audit_one("2020-02-07","dummy",0.5)
        self.assertEqual(x["factors"]["HY_OAS"]["status"],"NOT_QUERIED_RESTRICTED_HISTORICAL_CREDIT")
        self.assertIsNone(x["rules"]["HY_HIGH5"])
        self.assertIsNone(x["rules"]["HY_WIDEN60"])
        self.assertIsNone(x["rules"]["VIX25_HYWIDEN"])
    def test_rules_frozen(self):
        self.assertEqual(m.RULES,("VIX_HIGH30","YIELD_FALL30","HY_HIGH5","HY_WIDEN60","VIX25_HYWIDEN"))


if __name__=="__main__":unittest.main()
