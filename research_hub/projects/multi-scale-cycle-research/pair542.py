from update import put,read
import pandas as pd
def audit():
    a,b=[pd.read_csv(f".local/{tag}542.csv").set_index(["task","asset","start"]).sort_index() for tag in ["r","review"]]
    assert a.index.is_unique and a.index.equals(b.index)
    clock=["end","last","n_train","post"]
    assert a[clock].equals(b[clock]) and (a["last"]<a.index.get_level_values("start")).all()
    columns=["y","U","S","C","Sx","Cx"]
    assert a[columns].notna().all().all() and b[columns].notna().all().all()
    gap=(a[columns]-b[columns]).abs().max()
    assert gap.max()<1e-9
    x,y=[read("r542/"+n+".json") for n in ["results","independent"]]
    for key,v in x.items():
        assert v["n"]==y[key]["n"] and v["migration_n"]==y[key]["migration_n"]
        for k in ["S","C"]:
            r,t=v["tests"][k],y[key]["tests"][k]
            assert abs(r["skill"]-t["skill"])<1e-10 and r["p4"]==t["p4"] and r["p13"]==t["p13"]
    return dict(n=len(a),clock_mismatches=0,maximum_differences=gap.to_dict(),bootstrap_checks=20)
if __name__=="__main__":put("r542/pairs.json",audit())
