"""Reconcile paired controls, forecasts, and two distinct overlap definitions."""
from update import read,put
import pandas as pd
def full(z):
    keep=[];prev=""
    for r in z.sort_values("limit").itertuples():
        if prev<=r.origin:
            keep.append(r.Index);prev=r.limit
    return keep
def run():
    a=pd.read_csv("r1085/primary.csv")
    b=pd.read_csv("r1085/independent.csv")
    x=a.merge(b,on="origin",suffixes=("","_i"),validate="one_to_one")
    assert len(x)==len(a)==len(b)==312
    for k in ["turn","known","side","target_state","age","limit","y","n","n_train"]:
        assert x[k].eq(x[k+"_i"]).all(),k
    assert x.controls.fillna("").equals(x.controls_i.fillna(""))
    assert x.loc[x.y==1,"target_date"].equals(x.loc[x.y==1,"target_date_i"])
    diff={}
    for k in ["U","S","C","Sx","Cx","base"]:
        assert x[k].isna().equals(x[k+"_i"].isna())
        diff[k]=float(abs(x[k]-x[k+"_i"]).max())
    assert max(diff.values())<1e-8
    p=read("r1085/results.json")
    i=read("r1085/independent.json")
    s=x[x.n>=3]
    z=x[x.U.notna()]
    assert len(full(s))==i["support"]["independent"]==19
    assert len(full(z))==i["probability"]["independent"]
    r={}
    for k in ["C","S"]:
        v=z.loc[full(z)]
        r[k]=float(1-((v.y-v[k+"x"])**2).sum()/((v.y-v[k])**2).sum())
        assert abs(r[k]-i["probability"]["tests"][k]["separate"])<1e-9
    put("r1085/pairs.json",dict(n=len(x),scored=len(z),matched=len(s),differences=diff,control_mismatches=0,
       nonoverlap_economic=p["support"]["disjoint"],nonoverlap_confirmation=len(full(s)),confirmation_gain=r))
    print(diff)
if __name__=="__main__":run()
