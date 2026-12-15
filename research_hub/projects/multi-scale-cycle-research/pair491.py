from update import put,read
import pandas as pd
def audit():
    a,b=[pd.read_csv(".local/"+s+"491.csv").set_index("origin").sort_index() for s in ("r","review")]
    assert a.index.is_unique and a.index.equals(b.index)
    clock=["mature","last","n_train"]
    assert a[clock].equals(b[clock]) and (a["last"]<a.index).all()
    nums=["y","U","S","C","H","J","T"]
    assert a[nums].notna().all().all() and b[nums].notna().all().all()
    gap=(a[nums]-b[nums]).abs().max()
    assert gap.max()<1e-9
    x,y=[read("r491/"+n+".json") for n in ("results","independent")]
    assert x["n"]==y["n"]==len(a)
    for k in "SCJ":
        t,r=x["tests"][k],y["tests"][k]
        assert abs(t["skill"]-r["skill"])<1e-9 and t["p6"]==r["p6"] and t["p12"]==r["p12"]
    return dict(n=len(a),clock_mismatches=0,maximum_differences=gap.to_dict(),bootstrap_checks=6)
if __name__=="__main__":put("r491/pairs.json",audit())
