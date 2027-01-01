"""Property checks for cycle scores, inventory independence and membership."""
from .z8_mtz_model import *
from itertools import permutations
def run():
    rng=np.random.default_rng(207);n=0
    for width in (1,2,3,4):
        for _ in range(10):
            a=rng.normal(0,.04,(63,width)).clip(max=0.);cov=a.T@a/63.
            w=rng.uniform(.01,.5,width);ok=w>0.
            eff=rng.uniform(-1.,1.,(width,3))
            args=[w,ok,cov,eff,.3*w,.05*w,.7*w,rng.uniform(-.05,.05,width),rng.uniform(-.03,.03,width)]
            for key in rules:
                x,b,t,r=step(key,*args)
                for p in permutations(range(width)):
                    q=list(p);alt=[a0[np.ix_(q,q)]if j==2 else a0[q] for j,a0 in enumerate(args)]
                    y,bb,_,rr=step(key,*alt)
                    assert np.allclose(y,x[q],rtol=1.e-10,atol=1.e-11)and np.allclose(bb,b[q])
                    n+=1
                ext=[np.pad(a0,((0,1),(0,1)))if j==2 else np.pad(a0,((0,1),(0,0))) if j==3 else np.r_[a0,0]for j,a0 in enumerate(args)]
                ext[1]=ext[1].astype(bool)
                yy,_,_,_=step(key,*ext)
                assert yy[-1]==0 and np.allclose(yy[:-1],x)
                for size,order in [(0,0),(.25,.1),(.5,1),(1.,0.)]:
                    y,bb,_,rr=step(key,*args[:4],size*w,order*w,*args[6:])
                    assert np.array_equal(bb,b) and np.array_equal(y>0,x>0)
                z,u,v,_=step(key,w*0,*args[1:]);assert not np.any(z)and not np.any(u)and not np.any(v)
                if width==1:assert not np.any(t)
    print(n,'permutations OK')
if __name__=='__main__':run()