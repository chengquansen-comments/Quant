from update import put,read
import pandas as pd
def audit():
    a,b=[pd.read_csv(f).set_index("origin").sort_index() for f in ["r482/predictions.csv",".local/review484.csv"]]
    assert a.index.equals(b.index) and a.index.is_unique
    assert a[["n","last"]].equals(b[["n","last"]]) and (a["last"]<a.index).all()
    check=["y","S","F","U","intercept","scale"]
    assert a[check].notna().all().all() and b[check].notna().all().all()
    gaps=(a[check]-b[check]).abs().max()
    assert gaps.max()<1e-9
    x,y=[read("r484/"+n+".json") for n in ["results","independent"]]
    for method in ["intercept","scale"]:
        assert x[method]["n"]==y[method]["n"]==len(a)
        for ref in ["S","F"]:
            t,u=x[method]["tests"][ref],y[method]["tests"][ref]
            assert abs(t["skill"]-u["skill"])<1e-9 and t["p4"]==u["p4"] and t["p12"]==u["p12"]
    return dict(n=len(a),clock_mismatches=0,bootstrap_checks=8,maximum_differences=gaps.to_dict())
if __name__=="__main__":put("r484/pairs.json",audit())
