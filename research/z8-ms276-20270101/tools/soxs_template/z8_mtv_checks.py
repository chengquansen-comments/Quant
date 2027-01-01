"""Permutation, availability, carry, profit sign and hard eligibility tests."""
import numpy as np
from itertools import permutations
from .z8_mtv_model import step,rules
def run():
    assert __debug__
    g=np.random.default_rng(194);tested=0
    for width in (1,2,3,4,0):
        for trial in range(14):
            z=g.uniform(-1,1,(width,14))
            ok=g.random(width)>.25;w=g.uniform(.1,.5,width)*ok
            h=g.random(width);pl=g.normal(.01,.01,width);old=g.random(width)>.25;prev=g.uniform(-.2,.2,width)
            for code in rules:
                def act(held,profit):return step(code,z,w,ok,held,profit,old,prev)[0]
                x=act(h,pl)
                assert np.array_equal(w>0,x>0)and np.all(x<=w*1.25+1.e-10)
                for pos in [np.zeros_like(h),h*.001,h]:
                    q=act(pos,-abs(pl))
                    assert np.array_equal(q>0,x>0)
                    if code in ('195F','195WF','196A','197S'):assert np.all(q<=w+1.e-10)
                for ix in permutations(range(width)):
                    ids=list(ix)
                    y=step(code,z[ids],w[ids],ok[ids],h[ids],pl[ids],old[ids],prev[ids])[0]
                    np.testing.assert_allclose(x[ids],y,rtol=1.e-12,atol=1.e-12);tested+=1
                y=step(code,np.vstack((z,np.zeros((1,14)))),np.r_[w,0.],np.r_[ok,False],np.r_[h,0.],np.r_[pl,0.],np.r_[old,False],np.r_[prev,0.])[0]
                np.testing.assert_allclose(x,y[:-1],rtol=1.e-12,atol=1.e-12)
    print(tested,'permutation cases OK')
if __name__=='__main__':run()