"""CONDITIONAL-LEADS 1.0. Descriptive horizon regressions on actual archive cells."""
from oil1178 import pd,np,archives,monthly,urls,Extension,out,rates
from statistics import NormalDist
from itertools import permutations,product
from pathlib import Path
axes=list("IPMC")
terms=[1,3,6,12]
def panel():
    pages=archives()
    for n in urls():
        if "rev" not in n:pages[pd.Period(n[:7],freq="M")]=(Extension(),n,"published")
    lock=pd.read_csv("r437/months.csv",index_col="vintage").sha256
    cache={}
    for v,r in sorted(pages.items()):
        if v>pd.Period("2026-10"):continue
        x,meta=monthly(v,r,rates+["INDPRO","CPIAUCSL"])
        assert meta["sha256"]==lock.loc[str(v)]
        a=pd.DataFrame(dict(I=np.log(x.INDPRO)*100,P=np.log(x.CPIAUCSL)*100,M=x.FEDFUNDS,C=x.BAA-x.AAA,
                             slope=x.GS10-x.TB3MS))
        cache[v]=a
    def change(v,e,k,h):
        if v not in cache:return np.nan
        x=cache[v][k].reindex(pd.period_range(e-h,e,freq="M"))
        if x.isna().any():return np.nan
        return round(x.iloc[-1]-x.iloc[0],10)
    rows=[];labels=[]
    for v,a in cache.items():
        t=v+1;e=v-1
        row=dict(origin=t,version=v,last=e,history=pages[v][-1],spread=a.at[e,"C"],slope=a.at[e,"slope"])
        for k in axes:
            row[k]=change(v,e,k,3)
            row[k+"prior"]=change(v,e-3,k,3)
            for h in terms:
                due=t+h+2
                labels.append(dict(origin=t,target=k,h=h,edition=t+h+1,start=t+1,end=t+h,mature=due,
                            y=change(t+h+1,t+h,k,h) if due<=pd.Period("2026-11") else np.nan,hold=change(v,e,k,h)))
        rows.append(row)
    y=pd.DataFrame(labels)
    x=pd.DataFrame(rows)
    out(x,"r1190/inputs.csv")
    entire=x.dropna().origin
    d=y[y.origin.isin(entire)].dropna(subset=["y","hold"])
    shared=d.groupby("origin").size()
    y["shared"]=y.origin.isin(shared[shared==16].index)
    out(y,"r1191/outcomes.csv")
    out(y[y.origin.isin(entire)].dropna(subset=["y","hold"]).groupby(["target","h"]).agg(n=("y","size"),shared=("shared","sum"),
                  first=("origin","min"),end=("origin","max")).reset_index(),"r1191/coverage.csv")
    return x.merge(y,on="origin").dropna(subset=axes+[k+"prior" for k in axes]+["spread","slope","y","hold"])
def controls(j,k):
    s=[k,k+"prior"]
    others=[a for a in axes if a not in (j,k)]
    return s,s+others+[a+"prior" for a in others]+["slope","spread",j+"prior"]
def coeff(a,columns,src,h):
    y=a.y.to_numpy();x=a[columns+[src]].to_numpy()
    std=x.std(axis=0)
    z=(x-x.mean(axis=0))/std
    X=np.column_stack([np.ones(len(a)),z])
    beta=np.linalg.lstsq(X,y,rcond=None)[0]
    assert np.linalg.matrix_rank(X)==X.shape[1]
    resid=X[:,-1]-X[:,:-1]@np.linalg.lstsq(X[:,:-1],X[:,-1],rcond=None)[0]
    assert abs(resid@y/(resid@resid)-beta[-1])<1.e-8
    influence=resid*(y-X@beta)/(resid@resid)
    month=a.origin.array.asi8
    tape=np.zeros(month[-1]-month[0]+1);tape[month-month[0]]=influence
    def se(width):
        var=tape@tape
        for lag in range(1,width+1):
            var+=2*(1-lag/(width+1))*(tape[lag:]@tape[:-lag])
        return np.sqrt(max(0.,var)*len(a)/(len(a)-X.shape[1]))
    primary=se(h+3);alt=se(2*h+3)
    effect=beta[-1];cut=NormalDist().inv_cdf(1-.025/48)
    return dict(n=len(y),sd=std[-1],effect=effect,per_unit=effect/std[-1],se=primary,alternate=alt,
        lo=effect-1.959963985*primary,hi=effect+1.959963985*primary,family_lo=effect-cut*primary,
        family_hi=effect+cut*primary,wide_lo=effect-cut*alt,wide_hi=effect+cut*alt)
def run():
    d=panel();results=[];checks=[]
    for (k,h),v in d.groupby(["target","h"]):
        for j in axes:
            if j==k:continue
            meta=dict(source=j,target=k,h=h)
            for panel_name,a in [("available",v),("common",v[v.shared])]:
                for lab,cols in zip(["S","C"],controls(j,k)):
                    info=coeff(a,cols,j,h)
                    results.append(dict(**meta,b=lab,panel=panel_name,**info))
                    if panel_name=="common" and lab=="C":
                        start=a.origin.dt.year;end=a.mature.dt.year
                        cases=[("old",a.history.eq("historical")),("published",a.history.eq("published")),
                               ("clean",(start>2021)|(end<2020))]
                        cases+=[(str(t),(start>t)|(end<t)) for t in range(start.min(),end.max()+1)]
                        for group,mask in cases:
                            alt=coeff(a[mask],cols,j,h)
                            checks.append(dict(**meta,subset=group,n=alt["n"],effect=alt["per_unit"]*info["sd"],
                                         same=alt["effect"]*info["effect"]>0))
    a=pd.DataFrame(results);b=pd.DataFrame(checks)
    out(a,"r1192/coefficients.csv");out(b,"r1193/sensitivity.csv")
    print(len(a),len(b),a.groupby("panel").n.agg(["min","max"]))
if __name__=="__main__":run()
