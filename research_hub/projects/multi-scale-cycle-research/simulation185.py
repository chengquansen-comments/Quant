import numpy as np
import pandas as pd
from pathlib import Path
from evidence184 import ci
from update import put

def audit():
    a=pd.read_csv("r183/simulation.csv")
    targets=[]
    for field in ("zero","one"):
        for adj in ("m","family"):
            select=(a[field+"_mc_low"]*a[adj]<=.05)&(a[field+"_mc_high"]*a[adj]>=.05)
            for z in a[select].itertuples():
                targets.append((z.round,z.base,z.block,field,adj))
    assert targets==[(126,"S",84,"one","m")]
    z=pd.read_csv(".local/r126.csv")
    d=(.99*(z.y-z.S).pow(2)-(z.y-z.SG).pow(2)).values
    n=len(d)
    assert n==906
    k,r=divmod(n,84)
    def weights(m):
        return np.array([np.take(d,i+np.arange(m),mode="wrap").sum() for i in range(n)])
    full,tail=weights(84),weights(r)
    assert np.isclose(full.mean(),84*d.mean()) and np.isclose(tail.mean(),r*d.mean())
    hits=0
    count=4999999
    rng=np.random.default_rng(1852026)
    for start in range(0,count,4096):
        ix=rng.integers(n,size=(min(count-start,4096),k+1))
        draw=full[ix[:,:k]].sum(axis=1)+tail[ix[:,k]]
        hits+=int((draw>=2*d.sum()).sum())
    p=(hits+1)/(count+1)
    result=dict(hits=hits,draws=count,p=p,stress107=min(1.,107*p),
        simulation_only=[min(1.,107*u) for u in ci(hits,count)])
    print(result)
    Path("r185").mkdir(exist_ok=True)
    put("r185/detail.json",result)
if __name__=="__main__":
    audit()
