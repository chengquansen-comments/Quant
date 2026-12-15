"""Reconcile all widths, clock fields and point predictions against the independent engine."""
from update import read,put
import pandas as pd
def reconcile():
    a,b=[pd.read_csv(f".local/{tag}451.csv").set_index(["axis","origin"]).sort_index() for tag in ["r","review"]]
    assert a.index.equals(b.index) and a.index.is_unique
    clock=["last","n_train","mature"]
    assert a[clock].equals(b[clock]) and (a.mature<="2026Q3").all()
    cols=["y","U","S","C","Sx","Cx","W","A"]
    assert a[cols].notna().all().all() and b[cols].notna().all().all()
    gaps=(a[cols]-b[cols]).abs().max()
    assert gaps.max()<1e-9
    primary,review=[read("r451/"+name+".json") for name in ["results","independent"]]
    for key in ["g","p"]:
        assert primary[key]["n"]==review[key]["n"]==len(a.loc[key])
        for base in ["S","C"]:
            left,right=[v[key]["tests"][base] for v in [primary,review]]
            for col in ["p4","p12"]:assert left[col]==right[col]
            assert abs(left["skill"]-right["skill"])<1e-10
    return dict(n=len(a),clock_mismatches=0,bootstrap_checks=8,maximum_differences=gaps.to_dict())
if __name__=="__main__":put("r451/pairs.json",reconcile())
