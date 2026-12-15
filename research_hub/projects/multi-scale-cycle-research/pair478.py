"""Compare US-CURVE-DIRECT independently rebuilt rows."""
from update import put,read
import pandas as pd
def audit():
    a,b=[pd.read_csv(f".local/{tag}478.csv").set_index("origin").sort_index() for tag in ["r","review"]]
    assert a.index.is_unique and a.index.equals(b.index)
    cols=["mature","last","n_train"]
    assert a[cols].equals(b[cols]) and (a["last"]<a.index).all()
    nums=["y","U","S","C","Sx","Cx","W","Z"]
    assert a[nums].notna().all().all() and b[nums].notna().all().all()
    gap=(a[nums]-b[nums]).abs().max()
    assert gap.max()<1e-9
    x,y=[read("r478/"+n+".json") for n in ("results","independent")]
    assert x["n"]==y["n"]==len(a)
    for k in ["S","C","W","Z"]:
        m=x["tests"][k];v=y["tests"][k]
        assert abs(m["skill"]-v["skill"])<1e-10 and m["p12"]==v["p12"] and m["p24"]==v["p24"]
    return dict(n=len(a),clock_mismatches=0,maximum_differences=gap.to_dict(),bootstrap_checks=8)
if __name__=="__main__":put("r478/pairs.json",audit())
