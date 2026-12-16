"""ECB-BLS-DATE-CHECK 1.0. Keep older evidence immutable and compare overlapping forecasts on identical dates."""
from eurofx1510 import pd,np,out,rates,main,fit,store,nonoverlap
from europolicy1504 import forecast
from europolicy1501 import cut
def calendar():
    reports=pd.read_csv("r1499/information.csv",parse_dates=["known","conservative","listed"])
    release=pd.read_csv("r1516/notices.csv",parse_dates=["day"])
    seen=release[release.state.eq("ok")]
    assert release.period.is_unique and len(release)==20
    x=reports.merge(seen[["period","day","url"]],on="period",how="left",validate="one_to_one")
    assert x.loc[x.day.notna(),"known"].isna().all()
    x["decision"]=x.known.fillna(x.day)
    x["added"]=x.known.isna()&x.day.notna()
    x["delta"]=(x.decision-x.listed).dt.days
    x["wait"]=(x.conservative-x.decision).dt.days
    assert x.wait.dropna().ge(0).all()
    out(x[["period","economic","listed","known","day","decision","added","delta","wait","url"]],"r1517/calendar.csv")
    return x
def make(c):
    p=pd.read_csv("r1500/policy.csv",parse_dates=["decision"])
    price=rates()
    fx=[];pol=[]
    for row in c[c.decision.notna()&c.decision.le(cut)].itertuples():
        t=row.decision
        past=p[p.decision<=t];current=past.iloc[-1]
        days=price.index
        before=days.searchsorted(t-pd.Timedelta(days=3),side="left")-1
        i=days.searchsorted(t,side="right")
        prior=past[past.decision>t-pd.Timedelta(days=93)].net.sum()
        state=dict(period=row.period,clock="known",known=t,additional=row.added,rate=current.rate)
        for h in [1,3,6,12]:
            start=(t.to_period("M")+1).start_time;end=(t.to_period("M")+h).end_time.normalize()
            if end>cut:continue
            moves=p[(p.decision>=start)&(p.decision<=end)]
            pol.append(dict(**state,origin=t,h=h,mature=end,begin=start,y=moves.net.sum(),moves=len(moves),first=moves.decision.min(),
                  hold=past[past.decision>t-pd.DateOffset(months=h)].net.sum(),change93=prior,
                  change365=past[past.decision>t-pd.Timedelta(days=365)].net.sum(),episode=current.episode,side=current.direction,
                  age=np.log1p((t-current.decision).days),EURUSD=price.EURUSD.iloc[before]-price.EURUSD.iloc[before-63],
                  EURGBP=price.EURGBP.iloc[before]-price.EURGBP.iloc[before-63]))
        for k in price:
            v=price[k].to_numpy()
            def risk(i,j):return np.log(np.sqrt(np.mean(np.diff(v[i:j+1])**2)))
            for h in main:
                end=i+h
                if end>=len(v):continue
                mature=days[end]+pd.Timedelta(days=3)
                if mature>=pd.Timestamp("2026-12-16"):continue
                fx.append(dict(**state,asset=k,delay=0,prior=prior,prev_s=row.supply_last,prev_d=row.demand_last,standards=row.supplyB3,demand=row.demandB3,
                    forecast_s=row.supplyF3,forecast_d=row.demandF3,r21=v[before]-v[before-21],r63=v[before]-v[before-63],
                    v21=risk(before-21,before),v63=risk(before-63,before),h=h,origin=days[i],end=days[end],mature=mature,
                    target=v[end]-v[i],vol=risk(i,end) if h>=5 else np.nan))
    policy=pd.DataFrame(pol).merge(c[["period","supplyB3","demandB3","supplyF3","demandF3","supply_last","demand_last"]],on="period",validate="many_to_one")
    market=pd.DataFrame(fx)
    return pd.concat([forecast(g) for _,g in policy.groupby("h")],ignore_index=True),pd.concat([v for _,g in market.groupby(["asset","h"]) for v in fit(g)],ignore_index=True)
def summarize(g):
    err=g[["S","Sx","C","Cx","U","hold"]].sub(g.truth,axis=0)
    m=err.pow(2).mean()
    gain=m.C-m.Cx
    return dict(n=len(g),intervals=g.separate.sum(),S_gain=1-m.Sx/m.S if m.S>0 else None,
        C_gain=1-m.Cx/m.C if m.C>0 else None,contribution=gain*len(g),**m.to_dict())
def run():
    c=calendar()
    p,z=make(c)
    out(p,"r1518/policy.csv");store(z,"r1519/market.csv.gz")
    old=pd.read_csv("r1502/paths.csv").query("clock=='known'").rename(columns={"y":"truth"})
    p=p.rename(columns={"y":"truth"})
    a=pd.read_csv("r1506/paths.csv.gz").query("clock=='known' & delay==0")
    rows=[];checks=[]
    for panel,v,q,cols in [("policy",p,old,["h"]),("fx",z,a,["asset","h","measure"])]:
        by=cols+["period"]
        matched=v.merge(q,on=by,suffixes=("_new","_old"),validate="one_to_one")
        assert len(matched)==len(q)
        for key in ["origin","mature"]:
            assert matched[key+"_new"].eq(pd.to_datetime(matched[key+"_old"])).all()
        assert np.allclose(matched.truth_new,matched.truth_old,atol=1e-8,rtol=0)
        for label,g in v.groupby(cols):
            days=q[q.h.eq(g.h.iloc[0])]
            if panel=="fx":days=days[days.asset.eq(g.asset.iloc[0])&days.measure.eq(g.measure.iloc[0])]
            info=dict(panel=panel,**dict(zip(cols,label if isinstance(label,tuple) else (label,))))
            for case,part in [("all",g),("added",g[~g.period.isin(days.period)]),("common",g[g.period.isin(days.period)]),("prior",days)]:
                if len(part):
                    part=part.copy()
                    if panel=="policy":part["end"]=pd.to_datetime(part.mature)+pd.Timedelta(days=1)
                    else:part["end"]=pd.to_datetime(part.end)
                    part["origin"]=pd.to_datetime(part.origin)
                    part["separate"]=nonoverlap(part)
                    rows.append(dict(**info,subset=case,**summarize(part)))
        checks.append(dict(panel=panel,old=len(q),updated=len(v),matched=len(matched),maxdiff=(matched.truth_new-matched.truth_old).abs().max()))
    out(pd.DataFrame(checks),"r1519/paired.csv")
    out(pd.DataFrame(rows),"r1520/attribution.csv")
    print(checks)
if __name__=="__main__":run()
