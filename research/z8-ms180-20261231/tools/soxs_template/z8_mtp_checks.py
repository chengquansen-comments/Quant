"""Synthetic checks for causality, alignment, aggregation and selection. No account inputs."""
import unittest
import numpy as np
from collections import defaultdict
from . import z8_mtp_select as p
from .z8_mtp_model_r1 import allocation,outer,windows

class Cycle(unittest.TestCase):
    def test_vote_change(self):
        r={w:.8 for w in (42,63,84,168,210,252)}
        for k in p.keys:
            np.testing.assert_allclose(allocation(k,r,[.3,.5]),[.25,0.])
        r[63]=.2;r[84]=.2;r[210]=.2
        for k in p.keys:
            a=allocation(k,r,[.3,.5]);b=allocation(k,{n:1.-v for n,v in r.items()},[.5,.3])
            np.testing.assert_allclose(a,b[::-1])
            np.testing.assert_allclose(a,np.mean([allocation(j,r,[.3,.5])for j in p.gen.members[k]],axis=0))
            self.assertLessEqual(sum(a),.25000000001)
        np.testing.assert_allclose(allocation(p.P,r,[.3,.5]),[.15*3/8,.15*5/8])
    def test_time(self):
        for mode in (True,False):
            visited=[]
            for l,r,i,j in outer(mode):
                self.assertEqual(i-r,21);self.assertGreaterEqual(r-l,756)
                visited.extend(range(i,j))
                for a,b,c,d in windows(l,r):
                    self.assertEqual(a,l);self.assertEqual(c-b,21)
                    self.assertLessEqual(d,r);self.assertEqual(d-c,126)
            self.assertEqual(visited,list(range(777,1409)))
    def test_invisible(self):
        r=756
        def synthetic(poison):
            rng=np.random.default_rng(473)
            d={}
            for k in [p.B,*p.keys]:
                for c in p.costs:
                    for s in (p.beta[:1] if k==p.B else p.beta):
                        nav=np.r_[1,np.exp(np.cumsum(rng.normal(.003,.02,1409)))]
                        stress=rng.uniform(.2,.9,1300)
                        if poison:nav[r+1:]=np.nan;stress[r-p.cut:]=np.nan
                        d[k,c,s]=nav[:r+1].copy(),stress[:r-p.cut].copy()
            logs=defaultdict(list)
            picked,_=p.learn(d,0,r,'test',logs)
            self.assertIn(picked['platform'],p.gen.blocks)
            self.assertEqual(picked['ensemble'],p.gen.all9)
            self.assertEqual(len(logs['inner']),42)
            return picked,logs
        self.assertEqual(synthetic(True),synthetic(False))
