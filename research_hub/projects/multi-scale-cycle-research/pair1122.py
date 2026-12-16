"""Reconcile seven conditional volatility cases with independent event paths."""
import pandas as pd
from update import read,put
def run():
    a=pd.read_csv("r1122/primary.csv")
    b=pd.read_csv("r1122/independent.csv")
    dates=["origin","end","last","mature"]
    for k in dates:
        for x in [a,b]:x[k]=pd.to_datetime(x[k],utc=True,format="mixed")
    d=a.merge(b,on=["event","asset","minutes","mode","origin"],suffixes=("","_i"),validate="one_to_one")
    assert len(a)==len(b)==len(d)
    assert all((d[k]==d[k+"_i"]).all() for k in dates[1:]+["n_train"])
    diff={k:float(abs(d[k]-d[k+"_i"]).max()) for k in ["truth","hold","U","S","C","Sx","Cx"]}
    def index(z):return {tuple(t[k] for k in ["event","asset","minutes","model","control","L"]):t["p"] for t in z["tests"]}
    p=index(read("r1122/results.json"));q=index(read("r1122/independent.json"))
    print(len(d),diff,len(p),len(q))
    assert len(p)==len(q)==84 and p==q
    assert max(diff.values())<1e-7
    put("r1122/pairs.json",dict(n=len(d),dates=d.origin.dt.date.nunique(),bootstrap_checks=len(q),clock_mismatches=0,maximum_differences=diff))
if __name__=="__main__":run()
