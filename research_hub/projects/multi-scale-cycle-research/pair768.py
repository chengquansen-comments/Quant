"""Strict agreement on all clocks, mature labels, bootstrap p and predicted probabilities."""
from update import read,put
import pandas as pd
x=pd.read_csv(".local/r768.csv")
y=pd.read_csv(".local/review768.csv")
r=read("r768/results.json")
s=read("r768/independent.json")
assert len(x)==len(y)==r["n"]==s["n"] and x.origin.is_unique
for k in ["origin","mature","last","n_train","target"]:
    assert (x[k].fillna("-")==y[k].fillna("-")).all(),k
d={}
for k in ["y","U","direct","S","C","Sx","Cx"]:
    assert x[k].notna().all() and y[k].notna().all()
    d[k]=float((x[k]-y[k]).abs().max())
assert max(d.values())<1e-9
for key in ["S","C"]:
    for name in ["skill","blocks","pre","post","p6","p12","adj6","adj12"]:
        assert abs(r["tests"][key][name]-s["tests"][key][name])<1e-9,(key,name)
put("r768/pairs.json",dict(n=len(x),clock_mismatches=0,maximum_differences=d,bootstrap_checks=4))
