"""Read-only service integration with synthetic receipts. No private data or order APIs."""
import unittest
from . import z8_ms275e_native_review as native
from . import test_z8_ms275e_handoff as frozen
from .z8_ms275e_pipe import EXE

@unittest.skipUnless(EXE.is_file(),'先构建本地 SaaS 组合进程')
class NativePortfolio(unittest.TestCase):
    def setUp(self):
        self.x=frozen.FirstReview()
        self.x.setUp()

    def calc(self,prev=None):
        x=self.x
        x.row['stock'].update(credit=[],returns=[],down=[0.])
        ref=x.calc(prev)
        y=native.calculate(x.row,prev,x.hold,x.pend,x.age,80000.)
        native.compare(y,ref)
        self.assertIs(y['approval']['submission_approved'],False)
        return dict(y,strategy=native.h.ID,day=x.row['day'],inputs=x.row)

    def test_same_step_joins_two_adjacent_sessions(self):
        p=self.calc()
        self.assertTrue(p['paused'])
        self.x.day('2027-01-04')
        q=self.calc(p)
        self.assertFalse(q['paused'])
        self.assertEqual(q['frame']['prior_core'][4:],p['approval']['state']['next_v7'])
        self.assertEqual(q['frame']['pending'][4],.018)

    def test_unfilled_inventory_is_not_permission(self):
        a=self.calc()
        self.x.hold[1]=0.
        self.x.age[1]=0.
        z=self.calc()
        self.assertEqual(a['approval']['crypto_buy_class'],z['approval']['crypto_buy_class'])
        self.assertEqual(a['memory']['extra']['trend'],z['memory']['extra']['trend'])

    def test_wrong_version_stops_before_approval(self):
        p=self.calc()
        self.x.day('2027-01-04')
        with self.assertRaises(ValueError):
            native.calculate(self.x.row,dict(p,strategy='wrong'),self.x.hold,self.x.pend,self.x.age,80000.)

    def test_comparison_rejects_drift(self):
        with self.assertRaises(ValueError):
            native.compare({'target':[.1]}, {'target':[.11]})
if __name__=='__main__':unittest.main()
