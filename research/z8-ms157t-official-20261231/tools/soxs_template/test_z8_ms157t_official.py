"""Local read-only checks. Synthetic portfolio only."""
import unittest
from unittest.mock import patch
from . import z8_ms157t_official as reg, z8_ms157t_review as book

class Review(unittest.TestCase):
    def test_identity(self):
        r=reg.identity()
        self.assertEqual(r['strategy'],'Z8.MS157T@0.1.0')
        self.assertEqual(r['parameters']['scale'],1.075)
        self.assertEqual(r['validation']['counts']['未通过'],6)
        self.assertTrue(r['read_only'])
        self.assertFalse(r['orders_enabled'] or r['auto_promote'] or r['validation']['passed'])
        self.assertFalse(r['scope']['default_review'])

    def test_gear(self):
        self.assertEqual([reg.gear(q,p)for p,q in zip([1.,1.4,1.4,.5],[1.4,1.4,.5,1.4])],[1.2,1.4,.5,1.2])
        for x in [None,1.2,True]:
            with self.assertRaises(ValueError):reg.gear(1.4,x)

    def fixture(self):
        p=dict(next_v7=[-.15,0.,0.],age_cut=[0.,0.],deferred=0.,recovering=False,
               semi_base=1.,intention=[0.,.2,0.,0.,-.15,0.,0.])
        f=dict(day='2026-12-30',pre_age_core=[0.,.2,.1,.1,-.2,.1,0.],third=[0.]*4,
               third_limit=.75,reserve=.1,prior_core=[0.,.2,.1,.1,-.15,0.,0.],
               held=[0.,.2,.12,.1,-.15,0.,0.]+[0.]*4,pending=[0.]*11,
               inventory_age=[0.,4,2,3,10,0,0],boost=[1.,1.],brake=0.,
               semi_base=1.4,semi_used=1.2,scale=1.075)
        return f,p

    def test_independent_rights(self):
        f,p=self.fixture()
        for stock,order in [(.12,0.),(0.,0.),(.02,.05),(0.,.08)]:
            f['held'][2]=stock
            f['inventory_age'][2]=2 if stock else 0
            f['pending'][2]=order
            v=book.close(f,p,75000.)
            self.assertFalse(v['submission_approved'])
            self.assertEqual(v['crypto_buy_class'][2],'first')
            self.assertEqual(v['state']['intention'],f['pre_age_core'])
            self.assertEqual(v['state']['semi_base'],1.4)
            self.assertLessEqual(v['ceiling'],.975)
            self.assertTrue(all(abs(x)<=abs(y)+1.e-10 for x,y in zip(v['core'],f['pre_age_core'])))

    def test_no_substitution(self):
        f,p=self.fixture()
        for update in [dict(scale=1.06854),dict(semi_used=1.4),dict(prior_core=[0.]*7),
                       dict(pending=[0.]*10+[1.]),dict(third=[.05,.05,0.,0.])]:
            with self.assertRaises(ValueError):book.close(f|update,p,75000.)
        with patch.object(book,'journal',return_value=([],'')),patch.object(book,'precheck',return_value={'outputs':{'main':{'day':'2026-12-30'}}}):
            with self.assertRaises(ValueError):book.status(True)

    def test_new_risk(self):
        f,p=self.fixture()
        v=book.close(f|dict(pre_age_core=[.5,1.,1.,1.,-.75,.75,.3]),p,75000.)
        self.assertLessEqual(v['pressure_after'],v['ceiling']+1.e-8)
        self.assertGreater(sum(v['rejection']),0.)
        x=book.close(f|dict(pre_age_core=[0.]*7),p,75000.)
        self.assertAlmostEqual(x['ceiling'],.95)
        self.assertEqual(x['state']['intention'],[0.]*7)
