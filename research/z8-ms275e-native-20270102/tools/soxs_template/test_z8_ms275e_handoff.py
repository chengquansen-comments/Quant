"""Synthetic tests. No API calls, no private data."""
import unittest
from decimal import Decimal as D
import numpy as np
from . import z8_ms275e_handoff as h
from .z8_core_order_guard import Exposure


class FirstReview(unittest.TestCase):
    def setUp(self):
        self.ds=list(h.clock.model.x.PH.F.schedule('2025-11-01','2027-01-05'))
        self.p=np.exp(np.random.default_rng(275).normal(0,.02,(len(self.ds),2)).cumsum(axis=0))
        self.hold=np.array([0,.12,.1,.11,-.005,0,0,0,0,0,0])
        self.pend=np.zeros(11)
        self.pend[4]=.018
        self.age=[0,14.,11.,13.,24.,0,0]
        self.day(h.DAY)

    def day(self,day):
        i=self.ds.index(day)
        prices=self.p[i-252:i+1]
        r,t=h.parent.signals(prices)
        signal=dict(base=[0,.15,.09,.11],demand=[0,.14,.10,.10],
            centre=1/3,vote=1/3,ok=[True]*3,prior_fast=[-1]*3,diag=[.001]*3,
            panel=np.zeros((3,14)).tolist(),eff=[[.1,.2,-.2]]*3,
            direction=[["2026-11-26" if d=="2026-11-27" else d,1/3,.35]for d in self.ds[i-63:i+1]])
        self.row=dict(day=day,prior=self.ds[i-1],semi_base=1.,prior_base=1.,semi_used=1.,brake=0.,
            selection=dict(day=day,lead=0,valid=[True,False,False,False],guard=[0]*4),
            mark_days=self.ds[i-252:i+1],sleeve_marks=prices.tolist(),votes=r[::2].tolist(),
            energy=t.tolist(),signal=signal,request=[0,.15*1.075,.09*1.075,.11*1.075,-.04,0,0],
            stock=dict(pnl=[0.]*7,high=[0.]*7,price=[0,5,7,8,9,0,0],
                       qty=[0,3,4,5,-7,0,0],transfer_limit=0.))

    def calc(self,prev=None):
        return h.allocate(self.row,prev,self.hold,self.pend,self.age,80000.)

    def test_adoption(self):
        a=self.calc()
        self.assertEqual(a,self.calc())
        self.assertEqual(a["approval"]["strategy"],h.reg.ID)
        self.assertFalse(a["approval"]["submission_approved"])
        self.assertEqual(a["approval"]["third"],[0.]*4)
        self.assertEqual(a["approval"]["reserve"],.025)
        self.assertEqual(a["initial_at_adoption"]["intention"],[0.]*7)
        self.assertEqual(a["approval"]["state"]["age_cut"],[.125,.125])
        self.assertEqual(a["frame"]["prior_core"][4],self.hold[4])
        self.assertEqual(a["frame"]["pending"][4],self.pend[4])
        self.assertEqual(a["memory"]["extra"]["used"],0.)

    def test_guard(self):
        leg=Exposure("SOXSUSDT",-1,D("-8"),D("50"),D(0),D("2050"),())
        self.assertEqual(leg.need(D("-60.214"),D(".01")),D("-2.21"))
        with self.assertRaises(ValueError):
            leg.need(D("-54"),D(".01"))

    def test_no_rights_from_inventory(self):
        a=self.calc()
        self.hold[1]=0.;self.age[1]=0.
        z=self.calc()
        self.assertEqual(a["approval"]["crypto_buy_class"],z["approval"]["crypto_buy_class"])
        self.assertEqual(a["memory"]["extra"]["trend"],z["memory"]["extra"]["trend"])

    def test_no_reset_or_foreign_state(self):
        prev=dict(self.calc(),strategy=h.ID,day=h.DAY,inputs=self.row)
        with self.assertRaises(ValueError):self.calc(prev)
        self.day("2027-01-04")
        with self.assertRaises(ValueError):self.calc()
        with self.assertRaises(ValueError):self.calc(dict(prev,strategy="unrelated"))
        nxt=self.calc(prev)
        self.assertFalse(nxt["paused"])
        self.assertEqual(nxt["frame"]["prior_core"][4:],prev["approval"]["state"]["next_v7"])
        self.assertEqual(nxt["approval"]["state"]["age_cut"][1],.25)
        self.row["signal"]["direction"][0][1]=.7
        with self.assertRaises((AssertionError,ValueError)):self.calc(prev)

    def test_no_short_history(self):
        self.row["mark_days"].pop()
        with self.assertRaises(ValueError):self.calc()

    def test_no_implicit_third(self):
        self.hold[7]=.1
        with self.assertRaises(ValueError):self.calc()
