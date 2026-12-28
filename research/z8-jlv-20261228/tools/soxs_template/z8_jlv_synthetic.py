"""Deterministic non-market checks of the new state logic and the solver."""
from .z8_jlv_ledger import *
from .z8_jlv_coin import unified
from . import z8_jlc_checks as oldtests
from random import Random
def run():
    rng=Random(6059);panel={}
    for i in range(12000):
        q=[]
        for j in range(2):
            x=oldtests.altrow(z=rng.choice([0.,-1.,.01,2.,2.01,3.]),price=rng.choice([1.,1.03,1.05,1.1]),expand=rng.random()<.90,weak=rng.random()<.2,div=rng.random()<.4)
            x['break']=rng.random()<.25;q.append(x)
        state=rng.choice(['normal']*20+['spot_only','bear'])
        panel[oldtests.day(i)]=oldtests.packet(i,q)|dict(state=state,spot=state=='spot_only',warning=rng.random()<.08,recovered=rng.random()<.36,btc10=rng.uniform(-.35,.35))
    ref=asset7.compact(panel)
    for t,x in unified(panel,'same').items():assert x==ref[t],t
    g=np.random.default_rng(6059);step=np.array([1,1,1,1,-1,1,1])
    gates=[z('JLR96',False,False,())for z in [base7.Approval,Gate]]
    for i in range(1000):
        raw=g.random(7)*step*g.uniform(.01,1.25);pos=g.random(7)*step*.3
        old=g.random(7)*step*.25;add=g.random(7)*.7
        if i%7==0:raw[4:]=0.
        results=[]
        for gate in gates:
            gate.cache.clear() if hasattr(gate,'cache')else None
            gate.pos=pos;gate.pending=np.zeros(7);gate.carry5=old.copy();gate.owed=.12
            row=dict(prior=.10,goal=.12,reserve=.12)
            v=raw.copy()/.88
            f=gate.apply(i,raw,.88,row,v,1.)
            gate.remember(i,old*size,row,v,size)
            share=gate.limit(i,1.,pos,add,size)
            results.append(np.r_[v,gate.rec[-1],f,gate.limits[-1],share])
        np.testing.assert_array_equal(*results)
    print('state_days',len(panel),'risk_vectors',i+1)
if __name__=='__main__':run()

