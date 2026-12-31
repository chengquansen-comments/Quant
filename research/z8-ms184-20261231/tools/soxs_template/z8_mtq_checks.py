"""Pure permission tests. The official inventory never enters these inputs."""
import unittest
import numpy as np
from .z8_mtq_model import Budget,RuleQ,full
class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.zero=np.zeros(7)
        self.port=np.array([0.,.45,.20,.15,-.15,.15,0.])
    def offer(self,mode,old,dest=0.,pending=None):
        reserve=max(old,dest)
        self.engine=Budget(lambda m,b:.60*sum(abs(m))+.55*b)
        return self.engine.offer(RuleQ(mode,.25),self.port,self.zero,self.zero,self.zero if pending is None else pending,self.zero[4:],reserve,old,dest,reserve,np.array([.25,0.]))
    def test_charged(self):
        q,a=self.offer('exit',.0001)
        self.assertGreater(q[0],.24);self.assertLess(q[0],.25)
        self.assertAlmostEqual(a[2],.000055)
        self.assertEqual(self.offer('exit',.05,.05)[0][0],0.)
    def test_overlap(self):
        for mode in ['exit','reduce','pool','direct','simple']:
            _,a=self.offer(mode,.001,pending=2*abs(self.port))
            self.assertGreater(a[3],.65)
            self.assertFalse(self.engine.admit(abs(self.port),.001))
        self.offer('legacy',.001)
        self.assertFalse(self.engine.admit(abs(self.port),.001))
        self.offer('exit',.001)
        self.assertTrue(self.engine.admit(abs(self.port),.001))
    def test_smooth(self):
        q=[self.offer('exit',w)[0][0]for w in (.00001,.001,.01,.05,.25)]
        self.assertTrue(np.all(np.diff(q)<=0))
    def test_universe(self):
        for p in (.15,.55,.87):
            r=np.array([p,.5,.56]);weights=np.array([.1,.4])
            cfg=RuleQ('pool',.25)
            np.testing.assert_allclose(full(cfg,r,weights),full(cfg,1.-r,weights[::-1])[::-1])
