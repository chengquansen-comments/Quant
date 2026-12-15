"""US-RETAIL-FUEL 1.1 paired computation."""
from update import put,read
import pandas as pd
x=pd.read_csv(".local/r837.csv")
y=pd.read_csv(".local/review837.csv")
r=read("r837/results.json");s=read("r837/independent.json")
assert len(x)==len(y)==r["n"]==s["n"]
for k in ["origin","mature","last","n_train"]:assert (x[k]==y[k]).all(),k
d={}
for k in ["y","gas","U","hold","zero","S","C","Sx","Cx","solo"]:
    assert x[k].notna().all() and y[k].notna().all()
    d[k]=float(abs(x[k]-y[k]).max())
assert max(d.values())<1e-9
assert set(r["tests"])==set(s["tests"]) and len(r["tests"])==15
for j,t in r["tests"].items():
    for k in ["skill","mae_gain","wins","drop","blocks","year","ex","later","p6","p12","adj6","adj12"]:
        assert abs(t[k]-s["tests"][j][k])<1.e-9,(j,k,t[k],s["tests"][j][k])
put("r837/pairs.json",dict(n=len(x),clock_mismatches=0,maximum_differences=d,bootstrap_checks=30))
