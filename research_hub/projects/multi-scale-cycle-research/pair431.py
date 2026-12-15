"""Independent panel reconciliation. Aggregates only."""
from update import put,read
import pandas as pd
def audit(n):
    group=["axis","h","origin"]
    a,b=[pd.read_csv(f".local/{prefix}{n}.csv").set_index(group).sort_index() for prefix in ["r","review"]]
    assert a.index.is_unique and a.index.equals(b.index)
    assert (a.mature<="2026Q3").all() and (a["last"]<a.index.get_level_values("origin")).all()
    assert a[["mature","last","n_train"]].equals(b[["mature","last","n_train"]])
    numeric=["U","S","C","Sx","Cx","y"]+(["spf","hold"] if n==430 else ["mechanical","flat"])
    assert a[numeric].notna().all().all() and b[numeric].notna().all().all()
    gaps=(a[numeric]-b[numeric]).abs().max()
    assert gaps.max()<1e-9
    main=read(f"r{n}/results.json")
    review=read(f"r{n}/independent.json")
    count=0
    for k,v in review.items():
        assert v["n"]==main[k]["n"]==len(a.loc[(k[0],int(k[-1]))])
        for name in (["S","C","Sx","Cx"] if n==430 else ["S","C","flat"]):
            r=v["tests"][name]
            t=main[k]["tests"][name]
            assert abs(r["skill"]-t["skill"])<1e-10
            for h in ["p4","p12"]:
                assert r[h]==t[h]
                count+=1
    return dict(n=len(a),clock_mismatches=0,bootstrap_checks=count,maximum_differences=gaps.to_dict())
if __name__=="__main__":
    for n in [430,431]:
        result=audit(n)
        print(result)
        put(f"r{n}/pairs.json",result)
