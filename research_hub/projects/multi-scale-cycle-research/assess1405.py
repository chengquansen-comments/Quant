"""GDP-NOW-ASSETS 1.0. Fixed horizons and calendar contrasts. Exclude one entire target quarter at a time."""
from assets1399 import pd,np,out,trading,calendar,coins
from predict956 import nonoverlap
keys=["asset","measure","h","clock","delay","sample"]
def measure(g,primary):
    v=g.sort_values("origin")
    x=v.origin.dt.year;y=v.mature.dt.year
    plus=(v.change>0).sum();minus=(v.change<0).sum()
    info=dict(n=len(v),independent=v.separate.sum(),years=x.nunique(),quarters=v.quarter.nunique(),positive=plus,negative=minus,
          first=v.day.min(),last=v.day.max())
    support=len(v)>=156 and v.separate.sum()>=20 and x.nunique()>=6 and min(plus,minus)>=25 and v.quarter.nunique()>=20
    err=v[["S","C","Sx","Cx","U","hold"]].sub(v.y,axis=0)
    mae=err.abs().mean();loss=err**2;m=loss.mean()
    info.update(m.to_dict())
    good=True
    if primary:
        i,j=np.where(v.end.to_numpy(dtype="datetime64[ns]")[:,None]<=v.origin.to_numpy(dtype="datetime64[ns]")[None,:])
    for b in ["S","C"]:
        z=b+"x"
        delta=(loss[b]-loss[z]).to_numpy()
        def gain(mask):
            den=loss.loc[mask,b].sum()
            return delta[mask].sum()/den if den else np.nan
        effect=1-m[z]/m[b]
        info[b+"_gain"]=effect
        info[b+"_mae"]=1-mae[z]/mae[b]
        if not primary:
            good &= effect>0
            continue
        top=np.argmax(delta[i]+delta[j])
        keep=~np.isin(np.arange(len(v)),[i[top],j[top]])
        part=loss[[b,z]].groupby(v.quarter).sum()
        without=loss[[b,z]].sum()-part
        scores=1-without[z]/without[b]
        diag=dict(trim=gain(keep),separate=gain(v.separate),clean=gain((y<2020)|(x>2021)),
            recent=gain(x>=2022),omit=min(gain((x>t)|(y<t)) for t in range(x.min(),y.max()+1)),quarter=scores.min())
        good &= effect>=.01 and min(diag.values())>0 and m[z]<min(m.U,m.hold) and mae[z]<min(mae.U,mae.hold,mae[b])
        info.update({b+"_"+k:a for k,a in diag.items()})
        info[b+"_worst_omission"]=scores.idxmin()
    return dict(**info,support=support,good=good,pass_screen=good and (support if primary else True))
def common(v):
    rows=[]
    for (k,clock,delay,metric),g in v.groupby(["asset","clock","delay","measure"]):
        hs=calendar if k in coins else trading
        days=set.intersection(*(set(g[g.h==h].day) for h in hs[int(metric=="vol"):]))
        for h,q in g[g.day.isin(days)].groupby("h"):
            assert len(q)==len(days) and q.day.is_unique
            m=q[["S","Sx","C","Cx","U","hold"]].sub(q.y,axis=0).pow(2).mean()
            rows.append(dict(asset=k,clock=clock,delay=delay,measure=metric,h=h,n=len(q),independent=nonoverlap(q).sum(),
                     S_gain=1-m.Sx/m.S,C_gain=1-m.Cx/m.C,**m.to_dict()))
    return rows
def overlap():
    d=pd.read_csv("r1399/clocks.csv")
    r=pd.read_csv("r1398/releases.csv")
    z=d[d.retained&d.status.eq("ok")].merge(r,on="day")
    relations=[];extra=[]
    for k,g in z.groupby("asset"):
        for name,f in [("all",g),("same",g[g.same]),("isolated",g[g.isolated])]:
            corr=f[["change","reaction"]].rank().corr().iloc[0,1]
            relations.append(dict(asset=k,subset=name,n=len(f),correlation=corr))
    paths=pd.read_csv(".local/gdpAssets/paths.csv.gz")
    for k,g in paths.query("clock=='fast' & delay==0").groupby("asset"):
        # Count by end-of-local-date availability, separately from the asset forecast.
        days=pd.DatetimeIndex(pd.to_datetime(r.day)+pd.Timedelta(days=1)).tz_localize("America/New_York").tz_convert("UTC")
        for h,f in g.groupby("h"):
            o=pd.to_datetime(f.origin,format="mixed",utc=True);t=pd.to_datetime(f.end,format="mixed",utc=True)
            count=days.searchsorted(t,side="right")-days.searchsorted(o,side="right")
            extra.append(dict(asset=k,h=h,n=len(f),updated=(count>0).sum(),median=np.median(count),maximum=count.max()))
    out(pd.DataFrame(relations),"r1404/reaction.csv")
    out(pd.DataFrame(extra),"r1403/overlap.csv")
def run():
    rows=[];both=[]
    for field in ["target","vol"]:
        for variant in ["all","clean","pair","isolated"]:
            v=pd.read_csv(f".local/gdpAssets/{field}-{variant}.csv.gz")
            for key in ["origin","end","mature","last"]:v[key]=pd.to_datetime(v[key],utc=True,format="mixed")
            assert (v["last"]<v.origin).all()
            if variant=="all":both+=common(v)
            for name,g in v.groupby(keys):
                rows.append(dict(zip(keys,name),**measure(g,variant=="all")))
    d=pd.DataFrame(rows);c=pd.DataFrame(both)
    out(d,"r1402/metrics.csv")
    out(c,"r1403/shared.csv")
    overlap()
    report=[]
    for (k,t,h),g in d.groupby(keys[:3]):
        v=g[g["sample"]=="all"]
        a=v[(v.clock=="slow")&(v.delay==0)].iloc[0]
        fast=v[(v.clock=="fast")&(v.delay==0)].iloc[0]
        z=c[(c.asset==k)&(c.measure==t)&(c.h==h)]
        assert len(g)==10 and len(v)==len(z)==4
        eligible=v.support.all()
        ok=eligible and g.pass_screen.all() and (z[["S_gain","C_gain"]]>0).all().all()
        report.append(dict(id=f"GDP-NOW-{k}-{t}-{h}",asset=k,h=h,measure=t,n=a.n,independent=a.independent,quarters=a.quarters,
           skill=a.C_gain,simple=a.S_gain,fast=fast.C_gain,original=v.pass_screen.sum(),sensitivity=g[g["sample"]!="all"].good.sum(),
           worst_common=z.C_gain.min(),pass_screen=ok,outcome="BLOCKED" if not eligible else "EXPLORATORY" if ok else "REJECTED"))
    s=pd.DataFrame(report)
    assert len(s)==121
    out(s,"r1405/scores.csv")
    print(s.outcome.value_counts(),d[d["sample"]=="all"].pass_screen.sum())
if __name__=="__main__":run()
