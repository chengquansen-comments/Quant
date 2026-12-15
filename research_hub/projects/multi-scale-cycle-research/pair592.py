from update import put,read
import pandas as pd
def audit():
    a,b=[pd.read_csv(".local/"+tag+"592.csv").set_index("origin").sort_index() for tag in ["r","review"]]
    assert a.index.is_unique and a.index.equals(b.index)
    clock=["mature","last","n_train"]
    assert a[clock].equals(b[clock]) and (a["last"]<a.index).all()
    columns=["y","side","U","S","F","B","logistic","gaussian"]
    assert a[columns].notna().all().all() and b[columns].notna().all().all()
    gap=(a[columns]-b[columns]).abs().max()
    assert gap.max()<1e-9
    x,y=[read("r592/"+n+".json") for n in ("results","independent")]
    assert x["n"]==y["n"]==len(a)
    for k in ["B","F","logistic","gaussian"]:
        t,r=x["tests"][k],y["tests"][k]
        assert abs(t["skill"]-r["skill"])<1e-9 and t["p4"]==r["p4"] and t["p12"]==r["p12"]
    return dict(n=len(a),clock_mismatches=0,maximum_differences=gap.to_dict(),bootstrap_checks=8)
if __name__=="__main__":put("r592/pairs.json",audit())
