"""Resolve MC floor without changing any forecasts or screens. Original checks retained."""
from update import read,put
import pandas as pd
import numpy as np
def exact_blocks(d,L):
    n=len(d);size=(n+L-1)//L
    rng=np.random.default_rng(20261214)
    rows=(np.arange(n)[:,None]+np.arange(L))%n
    complete=d[rows].sum(axis=1)
    tail=d[rows[:,:n-(size-1)*L]].sum(axis=1)
    boundary=2*d.sum()
    total=0;l=0
    for stop in [19999,1999999]:
        while l<stop:
            batch=min(stop-l,16384)
            idx=rng.integers(0,n,size=(batch,size))
            value=complete[idx[:,:-1]].sum(axis=1)+tail[idx[:,-1]]
            uncertain=np.flatnonzero(np.isclose(value,boundary,atol=1.e-10,rtol=1.e-11))
            over=value>=boundary
            if len(uncertain):
                origin=(idx[uncertain,:,None]+np.arange(L))%n
                over[uncertain]=d[origin.reshape(len(uncertain),-1)[:,:n]].mean(axis=1)>=2*d.mean()
            total+=int(over.sum());l+=batch
        yield (total+1)/(stop+1)
def run():
    original=read("r961/results.json")
    z=pd.read_csv(".local/r961.csv")
    items=[]
    for k,t in original["tests"].items():
        asset,candidate,benchmark=k.split("-")
        f=z[z.asset==asset]
        d=(f.truth-f[benchmark])**2-(f.truth-f[candidate])**2
        for h in [3,6]:
            old,p=exact_blocks(d.to_numpy(),h)
            assert old==t["p"+str(h)]
            band=1.96*np.sqrt(p*(1-p)/1999999)
            items.append(dict(key=k,h=h,original=old,p=p,mc_low=max(0.,p-band),mc_high=min(1.,p+band),
                     adjusted=min(1.,p*47520)))
    put("r961/resolution.json",dict(draws=1999999,original_floor=.00005,adjusted_floor=47520/2000000,
                           checks=len(items),tests=items))
    print("checks",len(items),"lowest",min(a["p"] for a in items),"min adjusted",min(a["adjusted"] for a in items))
if __name__=="__main__":run()
