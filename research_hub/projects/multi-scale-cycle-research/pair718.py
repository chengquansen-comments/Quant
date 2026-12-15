"""Strict numeric and time equality, two implementations of US-HOUSING 1.2."""
from update import read,put
import pandas as pd
x=pd.read_csv(".local/r718.csv")
y=pd.read_csv(".local/review718.csv")
r=read("r718/results.json")
s=read("r718/independent.json")
assert len(x)==len(y)==r["n"]==s["n"] and x.origin.is_unique
clocks=["origin","mature","last","n_train"]
assert x[clocks].equals(y[clocks])
d={}
for k in ["y","U","extra","S","C","Sx","Cx"]:
    assert x[k].notna().all() and y[k].notna().all()
    d[k]=float((x[k]-y[k]).abs().max())
assert max(d.values())<1e-9
for key in ["S","C"]:
    for name in ["skill","mae_gain","blocks","p4","p12","adj4","adj12"]:
        assert abs(r["tests"][key][name]-s["tests"][key][name])<1e-9,(key,name)
put("r718/pairs.json",dict(n=len(x),clock_mismatches=0,maximum_differences=d,bootstrap_checks=4))
