"""Tests use synthetic inputs only. Never call account APIs."""
import unittest
from unittest.mock import patch
from . import z8_ms109b_official as reg,z8_ms109b_review as rev
class TestDesignation(unittest.TestCase):
    def test_read_only_and_frozen(self):
        record=reg.identity()
        self.assertFalse(record['orders_enabled'])
        self.assertFalse(record['auto_promote'])
        self.assertTrue(record['read_only'])
        self.assertFalse(record['validation']['qualified'])
        self.assertEqual(14,record['validation']['paths'])
        self.assertEqual(.975,record['parameters']['spec']['ceiling'])
        self.assertEqual('both',record['parameters']['spec']['tier'])
        self.assertTrue(all(x>1 for x in record['validation']['normal_stress'].values()))
    def fixture(self):
        prev=dict(next_v7=[-.15,0.,0.],age_cut=[0.,0.],deferred=0.,recovering=False)
        f=dict(day='2026-12-29',pre_age_core=[0.,.2,.1,.1,-.2,.1,0.],third=[0.]*4,
               third_limit=.1,reserve=.1,prior_core=[0.,.2,.1,.1,-.15,0.,0.],
               held=[0.,.2,.12,.1,-.15,0.,0.]+[0.]*4,pending=[0.]*11,
               inventory_age=[0.,4,2,3,10,0,0],boost=[1.,1.],brake=0.)
        return f,prev
    def test_no_inflated_targets(self):
        f,p=self.fixture()
        x=rev.close(f,p,75000.)
        self.assertFalse(x['submission_approved'])
        self.assertEqual(x['state']['next_v7'],[-.2,.1,0.])
        self.assertLess(x['core'][4],0)
        self.assertTrue(all(abs(u)<=abs(v)+1.e-9 for u,v in zip(x['core'],f['pre_age_core'])))
        self.assertEqual(x,rev.close(f,p,75000.))
    def test_reject_bad_obligations(self):
        f,p=self.fixture()
        for changes in [dict(reserve=.03),dict(pending=[0.]*10+[1.]),dict(boost=[1.17,1.]),
                        dict(prior_core=[0.]*7),dict(brake=-1.),dict(third=[.02,.02,0.,0.])]:
            with self.assertRaises(ValueError):rev.close(f|changes,p,75000.)
    def test_risk_clips_only_additions(self):
        f,p=self.fixture()
        r=rev.close(f|dict(pre_age_core=[.5,1.,1.,1.,-.75,.75,.3]),p,75000.)
        self.assertLessEqual(r['pressure_after'],.97500001)
        self.assertGreater(sum(r['rejection']),0.)
    def test_missing_journal(self):
        with patch.object(rev,'journal',return_value=([],'dummy',reg.FIRST)),patch.object(rev,'precheck',return_value={'outputs':{'main':{'day':reg.FIRST}}}),patch.object(rev.clock,'latest',return_value=reg.FIRST):
            self.assertFalse(rev.status()['complete'])
            with self.assertRaises(ValueError):rev.status(strict=True)
    def test_wrong_identity(self):
        with patch.object(rev,'require_clock'):
            with self.assertRaises(ValueError):
                rev.derive(dict(registration='wrong'),None,reg.FIRST,0)
if __name__=='__main__':unittest.main()