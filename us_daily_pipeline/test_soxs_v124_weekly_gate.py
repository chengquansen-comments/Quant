"""SOXS v12.4 weekly ALFRED gate negative-path tests; no external credentials."""
import unittest
from unittest.mock import patch
import soxs_v124_weekly_gate as m

class GateTests(unittest.TestCase):
    def payload(self, date='2026-10-01', value='4.20', vintage='2026-10-07'):
        return {'realtime_start':vintage,'realtime_end':vintage,
                'observations':[{'date':date,'value':value,'realtime_start':vintage,'realtime_end':vintage}]}
    def test_cutoff_exact_two_sessions(self):
        self.assertEqual(m.cutoff_and_session_age('2026-10-09'),'2026-10-07')
        self.assertEqual(m.cutoff_and_session_age('2026-09-11'),'2026-09-09')
    def test_cutoff_2026_labor_day(self):
        self.assertEqual(m.cutoff_and_session_age('2026-09-11'),'2026-09-09')
    def test_bad_signal_weekend(self):
        with self.assertRaises(ValueError):m.cutoff_and_session_age('2026-10-10')
    def test_good_vintage(self):
        x=m.parse_snapshot(self.payload(),'DGS10','2026-10-07')
        self.assertEqual(x['status'],'VINTAGE_STRUCTURAL_PASS')
    def test_wrong_vintage(self):
        with self.assertRaises(ValueError):m.parse_snapshot(self.payload(vintage='2026-10-08'),'DGS10','2026-10-07')
    def test_future_observation(self):
        with self.assertRaises(ValueError):m.parse_snapshot(self.payload(date='2026-10-09'),'DGS10','2026-10-07')
    def test_revision_interval_mismatch(self):
        p=self.payload();p['observations'][0]['realtime_start']='2026-10-08'
        with self.assertRaises(ValueError):m.parse_snapshot(p,'DGS10','2026-10-07')
    def test_missing_does_not_impute(self):
        self.assertEqual(m.parse_snapshot(self.payload(value='.'),'DGS10','2026-10-07')['status'],'NO_HISTORICAL_COVERAGE')
    def test_nonfinite(self):
        with self.assertRaises(ValueError):m.parse_snapshot(self.payload(value='NaN'),'DGS10','2026-10-07')
    def test_negative_vix(self):
        with self.assertRaises(ValueError):m.parse_snapshot(self.payload(value='-2'),'VIX','2026-10-07')
    def test_post_cutoff_observation_rejected(self):
        with self.assertRaises(ValueError):m.cutoff_and_session_age('2026-10-09','2026-10-08')
    def test_age(self):
        cutoff,age=m.cutoff_and_session_age('2026-10-09','2026-10-07')
        self.assertEqual((cutoff,age),('2026-10-07',2))

if __name__=='__main__':unittest.main()
