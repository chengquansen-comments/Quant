"""R719-721. Distinct forecast clocks, shared macro outcomes and leverage diagnostics."""
from update import read,put
from mortgage717 import loans,pd,np,out
from collections import Counter
import subprocess,json
from pathlib import Path
LOCK="a471af665932b4df66d351f850fb947e3a198c9f"
def reconcile():
    def scope(ledger):
        return [r for r in ledger if 418<=int(r["path"].split("/")[0][1:])<=718]
    rows=scope(json.loads(subprocess.check_output(["git","show",LOCK+":./ledger.json"])))
    assert rows==scope(read("ledger.json"))
    assert {int(x["path"].split("/")[0][1:]) for x in rows}==set(range(418,719))
    counts=Counter(r["stage"]+" "+r["outcome"] for r in rows)
    old=read("r582/status.json")
    tests=pd.read_csv("r580/tests.csv")
    assert len(tests)==old["raw_p"]
    total=old["compared_rows"]
    extra=[]
    for n,mult,block in [(592,72,[4,12]),(670,64,[6,12]),(718,72,[4,12])]:
        base=f"r{n}/"
        pair=read(base+"pairs.json")
        primary=read(base+"results.json")
        second=read(base+"independent.json")
        assert max(pair["maximum_differences"].values())<1e-9 and pair["clock_mismatches"]==0
        assert len(pd.read_csv(f".local/r{n}.csv"))==pair["n"]==primary["n"]==second["n"]
        total+=pair["n"]
        for k,v in primary["tests"].items():
            if n==592 and k=="U":continue
            for h in block:
                val=v["p"+str(h)]
                assert val==second["tests"][k]["p"+str(h)]
                assert abs(v["adj"+str(h)]-min(1,mult*val))<1e-10
                extra.append(dict(round=n,model=str(n),base=k,block=h,p=val,registered_size=mult,
                              registered_adj=min(1,mult*val),status=primary["status"]))
        assert sum(row["round"]==n for row in extra)==pair["bootstrap_checks"]
    tests=pd.concat([tests,pd.DataFrame(extra)],ignore_index=True)
    tests["all_actual_sensitivity"]=(len(tests)*tests.p).clip(upper=1)
    tests["conservative_union"]=tests[["all_actual_sensitivity","registered_adj"]].max(axis=1)
    out(tests,"r719/tests.csv")
    left=pd.read_csv(".local/r430.csv").query("axis=='g'")[["origin","mature","y"]]
    right=pd.read_csv(".local/r718.csv")[["origin","mature","y"]]
    shared=right.merge(left,on="mature",how="left",suffixes=("_718","_430"),validate="1:1")
    common=shared.dropna()
    assert np.array_equal(common.y_718,common.y_430)
    assert (pd.PeriodIndex(common.origin_718,freq="Q")+1==pd.PeriodIndex(common.origin_430,freq="Q")).all()
    shared["economic"]=pd.PeriodIndex(shared.mature,freq="Q")-1
    out(shared,"r719/overlap.csv")
    result=dict(through=718,source=LOCK,rounds=301,rows=len(rows),counts=dict(counts),
      compared=total,forecast_keys=total-old["recurring"],shared_future_GDP=len(common),
      economic_keys=total-old["recurring"]-len(common),event_checks=old["event_checks"],
      synthetic_checked=read("r615/pairs.json")["selected"],raw_tests=len(tests),
      carry_sensitivity=float(tests[(tests["round"]==457)&(tests.model=="g-2-S")].all_actual_sensitivity.max()))
    put("r719/status.json",result)
    print(result)
def diagnose():
    a=loans()
    a["spread"]=(a.mort-a.gs).round(9)
    a["H"]=pd.read_csv("r705/momentum.csv",index_col=0).set_axis(pd.period_range("1968-02","2026-11",freq="M")).H
    a["y"]=a.H.shift(-4)
    a["mature"]=a.index+4
    u=a.dropna()
    z=pd.read_csv("r713/predictions.csv").query("id=='delay4'").copy()
    z.index=pd.PeriodIndex(z.origin,freq="M")
    assert np.allclose(z.y,u.y.loc[z.index],rtol=0,atol=1e-9)
    fields=["mort","ff","gs","spread","H"]
    for t in z.index:
        tr=u[u.mature<t]
        assert len(tr)==z.at[t,"n_train"] and tr.mature.max()==pd.Period(z.at[t,"last"])
        for k in fields:
            lo=tr[k].min()
            hi=tr[k].max()
            z.loc[t,k]=int(u.at[t,k]>hi)-int(u.at[t,k]<lo)
            z.loc[t,k+"_z"]=(u.at[t,k]-tr[k].mean())/tr[k].std(ddof=0)
    loss=(z.y-z.C)**2
    delta=loss-(z.y-z.Cx)**2
    z["net"]=delta
    z["outside"]=z[fields].ne(0).any(axis=1).astype(int)
    out(z[["origin","mature","n_train"]+fields+[k+"_z" for k in fields]+["net","outside"]],"r720/extremes.csv")
    rows=[]
    for y in z.index.year.unique():
        mask=z.index.year==y
        rows.append(dict(year=y,n=mask.sum(),net=delta[mask].sum(),outside=z.outside[mask].sum(),
          share=delta[mask].sum()/delta.sum(),omit=delta[~mask].sum()/loss[~mask].sum()))
    out(pd.DataFrame(rows),"r720/annual.csv")
    rows=[]
    for k in fields+["outside"]:
        for sign in sorted(z[k].unique()):
            mask=z[k]==sign
            rows.append(dict(field=k,side=sign,n=mask.sum(),runs=(mask&~mask.shift(fill_value=False)).sum(),
                        years=z[mask].index.year.nunique(),better=(delta[mask]>0).sum(),
                        contribution=delta[mask].sum(),gain=delta[mask].sum()/loss[mask].sum()))
    out(pd.DataFrame(rows),"r721/support.csv")
if __name__=="__main__":
    reconcile()
    diagnose()
