import pandas as pd
from update import put,read
def audit():
    a,b=[pd.read_csv(f".local/{t}670.csv").set_index("origin").sort_index() for t in ["r","review"]]
    assert a.index.is_unique and a.index.equals(b.index)
    timing=["last","mature","n_train"]
    assert a[timing].equals(b[timing]) and (a["last"]<a.index).all()
    columns=["y","hold","S","C","Sx","Cx","U"]
    assert a[columns].notna().all().all() and b[columns].notna().all().all()
    diffs=(a[columns]-b[columns]).abs().max()
    assert diffs.max()<1e-9
    x,y=[read(f"r670/{key}.json") for key in ["results","independent"]]
    assert len(a)==x["n"]==y["n"]
    for k in ["S","C"]:
        t,u=x["tests"][k],y["tests"][k]
        assert abs(t["skill"]-u["skill"])<1e-9 and t["p6"]==u["p6"] and t["p12"]==u["p12"]
    return dict(n=len(a),clock_mismatches=0,maximum_differences=diffs.to_dict(),bootstrap_checks=4)
if __name__=="__main__":put("r670/pairs.json",audit())
