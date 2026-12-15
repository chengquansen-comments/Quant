"""Cross-check independent and main multi-horizon release forecasts date by date."""
from update import put,read
import pandas as pd
keys=["event","asset","h","measure","period"]
def data(path):
    d=pd.read_csv(path)
    assert not d.duplicated(keys).any()
    return d.set_index(keys).sort_index()
if __name__=="__main__":
    x=data(".local/r961.csv");y=data(".local/review961.csv")
    assert x.index.equals(y.index)
    for k in ["origin","end","mature","last"]:
        assert (pd.to_datetime(x[k],utc=True,format="mixed")==pd.to_datetime(y[k],utc=True,format="mixed")).all(),k
    for k in ["n_train","separate"]:assert (x[k]==y[k]).all(),k
    errors={}
    for k in ["truth","U","hold","S","C","Sx","Cx"]:
        assert x[k].notna().all() and y[k].notna().all()
        errors[k]=float(abs(x[k]-y[k]).max())
    assert max(errors.values())<1.e-8,errors
    a=read("r961/results.json");b=read("r961/independent.json")
    for row in a["summaries"]:
        matched,=[other for other in b["summaries"] if all(row[k]==other[k] for k in keys[:-1])]
        for k in set(row)-set(keys):
            assert abs(row[k]-matched[k])<1e-8,(row,k,matched)
    for key,row in a["tests"].items():
        for k in ["p3","p6","adj3","adj6"]:
            assert row[k]==b["tests"][key][k],(key,k)
    put("r961/pairs.json",dict(n=len(x),clock_mismatches=0,maximum_differences=errors,bootstrap_checks=24,
             cases=len(a["summaries"]),unique_events=len(x.reset_index()[["event","period"]].drop_duplicates())))
