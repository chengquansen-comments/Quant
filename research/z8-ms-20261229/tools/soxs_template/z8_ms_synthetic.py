"""Deterministic equivalence outside the observed paths, not a sample of financial returns."""
import numpy as np
from . import z8_mh_rules as mother,z8_ms_kernel as lean

def samples(rng,n):
    ds=list(range(250))
    def event(p):return bool(rng.random()<p)
    m={};btc={};f=[{}for _ in range(n)]
    for i in ds:
        mode=['defend','trend','bear'][(i//17)%3]
        bull=mode=='trend' or (mode=='defend'and i//17%2==1)
        locked=mode=='bear'and event(.1)
        m[i]=dict(mode=mode,bull=bull,blocked=locked,probe=mode=='bear'and not locked and event(.3),
            bounce=mode=='bear'and not locked and event(.5),reserve=mode=='bear'and not locked and event(.2))
        btc[i]=dict(alarm=(event(.04),event(.04)),warn=event(.1),pressure=rng.uniform(-1,4))
        for rows in f:
            if event(.03):continue
            rel=rng.random()
            rows[i]=dict(ready=event(.96),price=rng.uniform(.8,1.3),vol=rng.uniform(.01,.08),sigma=rng.uniform(-2,4),
                alarm=(event(.03),event(.03)),below=event(.5),recovered=event(.8),above=event(.7),
                breakout=event(.2),divergence=event(.25),weak=event(.1),broken=event(.1),inside=event(.6),direction=int(rng.integers(-1,2)),
                absolute=(event(.4),event(.7)),rel=rel,strength=2*rel-1,edge=rng.normal(),rank10=rng.choice([.88,.91,.95]),
                gear=rng.integers(2,7)*.125,up10=rng.random())
    return ds,m,btc,f,list(range(0,5*n,5))
def run():
    rng=np.random.default_rng(12030);count=0
    for n in (1,2,3,4,6):
        for _ in range(8):
            args=samples(rng,n)
            for tilt in (False,True):
                a=dict(mother.decision(*args,pooling=.5,n=10 if tilt else 0))
                b=dict(lean.decisions(*args,tilt=tilt))
                np.testing.assert_array_equal(np.array(list(a.values())),np.array(list(b.values())))
                count+=len(a)
    for _ in range(12):
        nav=np.exp(np.cumsum(rng.normal(0.,.03,size=750)))
        u=np.maximum(np.diff(np.log(nav)),0.)**2
        phase=np.zeros(len(nav))
        for i in range(252,len(nav)):
            ratio=(u[i-10:i].mean()/max(1.e-14,u[i-252:i].mean()))**.5
            phase[i]=max(0.,1-1/max(1.,ratio))
        np.testing.assert_array_equal(lean.brake(nav),phase*mother.fading(nav,'turn'))
    print('member sessions',count,'V7 dates',12*750)
if __name__=='__main__':run()
