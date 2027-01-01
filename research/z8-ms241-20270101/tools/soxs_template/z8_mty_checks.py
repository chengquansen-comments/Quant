"""Closed-input tests of the cash constraint, permutation and zero eligibility."""
from .z8_mty_model import *
from itertools import permutations
def run():
    g=np.random.default_rng(203);n=0
    for width in [1,2,3,4]:
        for _ in range(10):
            data=np.maximum(g.normal(0.,.05,(63,width+1)),-.2)
            sigma,rho,trend,beta=features(data)
            w=g.uniform(.05,.35,width);pos=g.uniform(.01,.27,width);earn=g.uniform(-.01,.07,width)
            sold=g.uniform(0.,.04,width);pend=g.uniform(0.,.03,width);old=g.uniform(-.02,.02,width)
            ok=np.ones(width,bool)
            for key in rules:
                def prepare(w,ok,s,r,p,h,pl,o,f,v,act):return step(key,w,ok,s,r,p,h,pl,o,f,v,act.astype(float)*.14)[0]
                x=prepare(w,ok,sigma,rho,trend,pos,earn,pend,sold,old,ok)
                for seq in permutations(range(width)):
                    ids=list(seq);i=np.ix_(ids,ids)
                    y=prepare(w[ids],ok[ids],sigma[i],rho[i],trend[ids],pos[ids],earn[ids],pend[ids],sold[ids],old[ids],ok[ids])
                    np.testing.assert_allclose(x[ids],y,atol=1.e-11,rtol=1.e-10)
                    n+=1
                z=prepare(np.r_[w,0.],np.r_[ok,False],np.pad(sigma,((0,1),(0,1))),np.pad(rho,((0,1),(0,1))),np.r_[trend,1.],np.r_[pos,1.],np.r_[earn,1.],np.r_[pend,1.],np.r_[sold,1.],np.r_[old,1.],np.r_[ok,False])
                np.testing.assert_array_equal(z[:-1],x)
                assert z[-1]==0.
                empty=prepare(w*0.,ok,sigma,rho,trend,pos,earn,pend,sold,old,ok)
                assert sum(empty)==0.
                y=prepare(w,ok,sigma,rho,trend,pos,earn,pend,sold*0.,old,ok)
                if key in ('204F','205N'):assert max(y-w)<=1.e-11
                for h0,pend0 in [(w,w),(w*0.,w*0.),(w*.5,w*.5),(w*.1,w)]:
                    z=prepare(w,ok,sigma,rho,trend,h0,earn,pend0,sold,old,ok)
                    assert np.array_equal(z>0.,w>0.) and np.all(w-z<=np.maximum(0.,w-h0-pend0)+1.e-12)
                if width==1:assert np.array_equal(w,x)
                assert abs(sum(x)-sum(w))<1.e-12 and x@sigma@x<=w@sigma@w+1.e-10
    print(n,'permutations OK')
if __name__=='__main__':run()