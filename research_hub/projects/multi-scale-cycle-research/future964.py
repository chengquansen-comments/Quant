"""POST-RELEASE-MACRO 1.0. Generated on month-end information only."""
from month437 import archives,urls,Extension,monthly,pd,np,out
from fx727 import frame
from turn422 import Path
axes=["ip","infl","m","c"]
terms=[1,3,6,12]
last=pd.Period("2026-11")
def reports():
    a=pd.read_csv("r949/events.csv",parse_dates=["first","ready"]).query("chosen")
    a["origin"]=a.ready.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.to_period("M")
    a=a.sort_values(["event","origin","ready","period"])
    a["keep"]=~a.duplicated(["event","origin"],keep="last")&a.origin.le(last)
    a["input_version"]=a.origin-1
    a["input_observation"]=a.origin-2
    out(a,"r962/clock.csv")
    return a[a.keep]
def macro_files():
    pages=archives()
    for n in urls():
        if "rev" not in n:pages[pd.Period(n[:7],freq="M")]=(Extension(),n,"published")
    cache={}
    tickets=pd.read_csv("r437/months.csv").set_index("vintage").sha256
    for v,row in sorted(pages.items()):
        if v<pd.Period("2016-09") or v>=last:continue
        a,receipt=monthly(v,row,["INDPRO","CPIAUCSL","FEDFUNDS","BAA","AAA"])
        assert receipt["sha256"]==tickets[str(v)]
        cache[v]=a
    return cache
def move(cache,v,end,h,k):
    if v not in cache:return np.nan
    x=cache[v].reindex(pd.period_range(end-h,end,freq="M"))
    if k=="c":s=x.BAA-x.AAA
    else:s=x[{"ip":"INDPRO","infl":"CPIAUCSL","m":"FEDFUNDS"}[k]]
    if not s.notna().all():return np.nan
    assert s.index.max()<v
    if k in ["c","m"]:return round(s.iloc[-1]-s.iloc[0],9)
    return 100*np.log(s.iloc[-1]/s.iloc[0])
def panel():
    catalog=reports()
    cache=macro_files()
    benchmark=frame(".local/fx722.csv")
    x=benchmark[axes+["slope","spread"]].join(benchmark[axes].shift(3).add_suffix("_prior"))
    rows=[]
    for t in pd.period_range(catalog.origin.min(),last,freq="M"):
        for k in axes:
            for h in terms:
                valid=t+h+2<=last
                label=move(cache,t+h+1,t+h,h,k) if valid else np.nan
                rows.append(dict(t=t,k=k,h=h,label_edition=t+h+1,mature=t+h+2,
                          start=t+1,end=t+h,y=label,hold=move(cache,t-1,t-2,h,k),
                          ok=valid and np.isfinite(label),late=not valid))
    d=pd.DataFrame(rows)
    out(d[d.k.isin(axes[:2])],"r963/targets.csv")
    out(d[d.k.isin(axes[2:])],"r964/targets.csv")
    previous=pd.read_csv(".local/lead594.csv")
    checks=[]
    for k,suffix in zip(axes,["I","P","M","C"]):
        published=d[(d.k==k)&(d.h==3)&d.ok].set_index("t")
        target=previous[previous.id.str.endswith("_to_"+suffix)].copy()
        target.origin=pd.PeriodIndex(target.origin,freq="M")
        target=target.drop_duplicates("origin").set_index("origin")
        overlap=target.index.intersection(published.index)
        assert len(overlap)>60
        gap=abs(target.loc[overlap,"y"]-published.loc[overlap,"y"])
        assert gap.max()<1e-8,(k,gap.max())
        checks.append(dict(k=k,shared=len(overlap),difference=gap.max()))
    out(pd.DataFrame(checks),"r964/checks.csv")
    z=catalog[["event","period","origin","v1","v2","side"]].join(x,on="origin")
    f=z.merge(d,left_on="origin",right_on="t",how="left")
    out(f,".local/macro964.csv")
    out(f.groupby(["event","h","k"]).agg(rows=("origin","size"),preliminary=("y","count"),hold=("hold","count"),immature=("late","sum")).reset_index(),"r962/observations.csv")
if __name__=="__main__":panel()
