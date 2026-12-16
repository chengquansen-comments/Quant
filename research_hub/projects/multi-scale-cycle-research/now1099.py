"""VINTAGE-PRECISION 1.0. Snapshot at New York 15 December 2026, end of day."""
from get1097 import root,sha256,pairs,file,url
from turn422 import Path,pd,np,out
ids={"CPIAUCSL":"P","CPILFESL":"K","INDPRO":"I"}
cutoff="2026-12-15"
def load():
    saved=Path("r1097/registry.csv")
    r=pd.read_csv(saved if saved.exists() else root/"inputs.csv")
    assert len(r)==12 and (r.status=="ok").all()
    data={}
    for x in r.itertuples():
        k=x.series;t=x.asof
        assert t in pairs[k] and url(k,t)==x.url and t<=cutoff
        f=file(k,t)
        assert sha256(f.read_bytes()).hexdigest()==x.sha256
        a=pd.read_csv(f,index_col=0,parse_dates=True)
        assert a.columns.tolist()==[k+"_"+t.replace("-","")]
        v=a.iloc[:,0].dropna();v.index=v.index.to_period("M")
        assert len(v)>=7 and v.index.max()<pd.Period(t[:7]) and v.index.is_unique
        data[ids[k],t]=v
    out(r,saved)
    return data
def metrics(k,v):
    u=v.index[-1]
    x=v.reindex(pd.period_range(u-6,u,freq="M"))
    assert x.notna().all()
    last=x[u]
    m=100*np.log(x)
    change=m[u]-m[u-1]
    signal=m[u]-m[u-3]
    if k=="I":target=x[u-2]
    else:
        signal-=m[u-3]-m[u-6]
        target=x[u-2]**2/x[u-5]
    return dict(end=str(u),level=last,monthly=change,three=m[u]-m[u-3],prior_three=m[u-3]-m[u-6],
                reading=signal,side=int(np.sign(signal)),threshold=target,break_log=100*np.log(target/last),break_pct=100*(target/last-1))
def run():
    a=load()
    before=pd.read_csv("r1091/origins.csv").query("period=='2026-09'").set_index("axis")
    rows=[];shift=[]
    for key,dates in pairs.items():
        k=ids[key];phase=before.at[k,"phase"];previous=None;prior_date=None
        for day in dates:
            v=a[k,day];r=metrics(k,v)
            if not previous:
                assert np.sign(before.at[k,"reading"])==r["side"]
                kind="anchor"
            elif previous["end"]==r["end"]:
                kind="revision" if not previous==r else "repeat"
                assert r["side"]==previous["side"]
            else:
                assert pd.Period(previous["end"])+1==pd.Period(r["end"])
                kind="release"
                old=metrics(k,v.iloc[:-1])
                assert abs(r["reading"]-(r["monthly"]-old["break_log"]))<1e-8
                shift.append(dict(k=k,old_date=prior_date,check=day,forecast_cut=previous["break_log"],
                  restated_cut=old["break_log"],realized=r["monthly"],revision=old["break_log"]-previous["break_log"],
                  result=r["side"],old_result=int(np.sign(r["monthly"]-previous["break_log"]))))
                if previous["side"]==r["side"]:phase=r["side"]
            rows.append(dict(k=k,day=day,kind=kind,phase=phase,**r))
            previous=r;prior_date=day
    d=pd.DataFrame(rows)
    out(d,"r1098/readings.csv")
    out(pd.DataFrame(shift),"r1098/thresholds.csv")
    out(d[d.day.eq(cutoff)],"r1099/latest.csv")
    updates=pd.read_csv("latest1097.csv")
    prior=pd.read_csv("r690/actions.csv").iloc[-1]
    latest=[]
    rate=prior.midpoint
    for e in updates[updates.axis=="M"].itertuples():
        level=(e.primary+e.secondary)/2
        latest.append(dict(day=e.day,k="M",value=level,delta=level-rate,source=e.source))
        rate=level
    c=pd.read_csv("r1004/vintages.csv").iloc[-1]
    e=updates[updates.axis=="C"].iloc[0]
    assert c.quarter=="2026Q3" and c.supply==0
    for k,v,old in [("C",e.primary,c.supply),("demand",e.secondary,c.demand)]:
        latest.append(dict(day=e.day,k=k,value=v,delta=v-old,source=e.source))
    out(pd.DataFrame(latest),"r1099/financial.csv")
    print(d[d.day==cutoff].to_string(index=False))
if __name__=="__main__":run()
