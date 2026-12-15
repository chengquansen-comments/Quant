"""CN-PRICE-RELEASE 1.1. Compare independent clocks, prediction fields and statistics."""
from update import read,put
import pandas as pd
a=pd.read_csv(".local/r803.csv")
b=pd.read_csv(".local/review803.csv")
x=read("r803/results.json")
y=read("r803/independent.json")
assert len(a)==len(b)==x["n"]==y["n"] and x["status"]==y["status"]=="BLOCKED"
for k in ["month","origin","last","mature","n_train"]:
    assert (a[k]==b[k]).all(),k
delta={}
for k in ["y","hold","U","S","C","Sx","Cx"]:
    assert a[k].notna().all() and b[k].notna().all()
    delta[k]=float(abs(a[k]-b[k]).max())
assert max(delta.values())<1e-9
for j in ["S","C"]:
    for k in ["skill","mae_gain","drop","block","year","p3","p6","adj3","adj6"]:
        assert abs(x["tests"][j][k]-y["tests"][j][k])<1e-9,(j,k)
put("r803/pairs.json",dict(n=len(a),clock_mismatches=0,maximum_differences=delta,bootstrap_checks=4))
