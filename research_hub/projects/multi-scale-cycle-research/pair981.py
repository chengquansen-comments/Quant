"""Reconcile independent daily reconstruction with primary paths."""
import pandas as pd
from update import read,put
def run():
    k=["asset","regime","period"]
    x=pd.read_csv(".local/validation981.csv")
    y=pd.read_csv("r981/independent.csv").rename(columns={"mode":"regime"})
    z=x.merge(y,on=k,suffixes=("","_2"),validate="one_to_one")
    assert len(x)==len(y)==len(z)==792
    def time(s):return pd.to_datetime(s,utc=True,format="mixed")
    assert all((time(z[name])==time(z[name+"_2"])).all() for name in ["origin","end","mature","last"])
    assert all((z[name]==z[name+"_2"]).all() for name in ["n_train","separate"])
    diff={name:float(abs(z[name]-z[name+"_2"]).max()) for name in ["truth","U","hold","S","C","Sx","Cx"]}
    assert max(diff.values())<1e-8
    def index(a):
        return {tuple(t[j] for j in ["asset","regime","model","control","L"]):(t["p"],t["adjusted"]) for t in a["tests"]}
    a=index(read("r981/results.json"));b=index(read("r981/independent.json"))
    assert len(a)==len(b)==48 and a==b
    put("r981/pairs.json",dict(n=len(x),distinct_meetings=z.period.nunique(),clock_mismatches=0,
         maximum_differences=diff,bootstrap_checks=len(a)))
    print(diff)
if __name__=="__main__":run()
