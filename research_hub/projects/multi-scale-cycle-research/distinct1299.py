"""DISTINCT-LEADS 1.0. Direct targets with a fixed information set, including revisions."""
from project1193 import pd,np,out,Path,axes,terms,controls,coeff,NormalDist,monthly,Extension,rates,archives,urls
edges=dict(zip(terms,[0]+terms[:-1]))
def panel():
    src=archives()
    for n in urls():
        if "rev" not in n:src[pd.Period(n[:7],freq="M")]=(Extension(),n,"published")
    digests=pd.read_csv("r437/months.csv",index_col="vintage").sha256
    cache={}
    for v,r in sorted(src.items()):
        if v>pd.Period("2026-10"):continue
        a,m=monthly(v,r,rates+["INDPRO","CPIAUCSL"])
        assert digests.loc[str(v)]==m["sha256"]
        x=pd.DataFrame(dict(I=100*np.log(a.INDPRO),P=100*np.log(a.CPIAUCSL),M=a.FEDFUNDS,C=a.BAA-a.AAA))
        cache[v]=x.to_dict()
    def diff(v,k,e,h):
        if v not in cache:return np.nan
        b=cache[v][k]
        seq=[b.get(e-i,np.nan) for i in range(h+1)]
        return round(seq[0]-seq[-1],10) if np.isfinite(seq).all() else np.nan
    y=pd.read_csv("r1191/outcomes.csv")
    y.origin=pd.PeriodIndex(y.origin,freq="M")
    labels=y.set_index(["origin","target","h"]).y
    rows=[]
    for r in y.itertuples():
        t=r.origin;j=r.target;h=r.h;l=edges[h];n=h-l
        hold=diff(t-1,j,t-2,n)
        move=diff(t+h+1,j,t+h,n)
        total=diff(t+h+1,j,t+h,h)
        long=diff(t+13,j,t+h,n)
        assert np.isclose(r.y,total,equal_nan=True)
        early=labels[t,j,l] if l else 0.
        base=diff(t+h+1,j,t+l,l) if l else 0.
        naive=total-early
        residual=naive-move
        if np.isfinite(residual):
            assert abs(residual-(base-early))<3.e-9
        if h==1:assert np.isclose(r.hold,hold,equal_nan=True) and np.isclose(move,total,equal_nan=True)
        rows.append(dict(origin=t,target=j,h=h,length=n,start=t+l+1,end=t+h,shared=r.shared,hold=hold,
                 fast=move,late=long,cumulative=total,subtracted=naive,error=residual,disagree=move*naive<0,
                 changed=long-move,fast_due=t+h+2,late_due=t+14))
    z=pd.DataFrame(rows)
    out(z,"r1298/panel.csv")
    v=z.dropna(subset=["error"])
    out(v.groupby(["target","h"]).agg(n=("error","size"),sign_changes=("disagree","sum"),
      median=("error",lambda a:a.abs().median()),maximum=("error",lambda a:a.abs().max()),
      revised=("changed","count"),median_late=("changed",lambda a:a.abs().median())).reset_index(),"r1298/revisions.csv")
def joined():
    x=pd.read_csv("r1190/inputs.csv")
    y=pd.read_csv("r1298/panel.csv")
    d=x.merge(y,on="origin",validate="one_to_many").dropna(subset=axes+[k+"prior" for k in axes]+["spread","slope","hold"])
    for k in ["origin","start","end","fast_due","late_due"]:d[k]=pd.PeriodIndex(d[k],freq="M")
    return d
def explain():
    d=joined()
    shared=d[d.shared].copy()
    assert len(shared)==4800 and shared[["fast","late"]].notna().all().all()
    results=[]
    cut=NormalDist().inv_cdf(1-.025/96)
    for (k,h),v in shared.groupby(["target","h"]):
        for timing in ["fast","late"]:
            a=v.assign(y=v[timing],mature=v[timing+"_due"])
            for j in axes:
                if j==k:continue
                for b,cols in zip(["S","C"],controls(j,k)):
                    q=coeff(a,cols,j,h)
                    result={key:q[key] for key in ["sd","effect","per_unit","se","alternate","n"]}
                    result["per_month"]=q["effect"]/(h-edges[h])
                    low=q["effect"]-cut*max(q["se"],q["alternate"]);high=2*q["effect"]-low
                    result.update(lower=low,upper=high,excludes=low*high>0)
                    for case,mask in [("published",a.history.eq("published")),("clean",(a.origin.dt.year>2021)|(a.mature.dt.year<2020))]:
                        result[case]=coeff(a[mask],cols,j,h)["per_unit"]*q["sd"]
                    results.append(dict(source=j,target=k,h=h,b=b,timing=timing,**result))
    r=pd.DataFrame(results)
    baseline=pd.read_csv("r1192/coefficients.csv").query("panel=='common' & h==12")
    cols=["source","target","b"]
    check=r.query("timing=='late'").groupby(cols).effect.sum().rename("summed").reset_index().merge(baseline[cols+["effect"]],on=cols)
    check["error"]=check.summed-check.effect
    assert len(check)==24 and check.error.abs().max()<1e-8
    out(check,"r1299/sum.csv")
    out(r,"r1299/coefficients.csv")
    print(r.query("b=='C' & excludes")[["source","target","h","timing","effect","lower","upper"]].round(4))
if __name__=="__main__":
    panel();explain()
