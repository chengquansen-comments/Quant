"""GDP-NOW-TURN 1.0. Dated, same-target assessments only; one alert per quarterly target."""
from turn422 import pd,np,out
def gdp():
    x=pd.read_csv("r1387/gdp.csv",parse_dates=["edition"])
    a=x[x["first"]].copy().sort_values("quarter")
    a.index=pd.PeriodIndex(a.quarter,freq="Q")
    assert a.index.equals(pd.period_range("2014Q1","2026Q3",freq="Q"))
    a["speed"]=np.sign(a.annualized.diff())
    a["turn"]=(a.speed*a.speed.shift()).lt(0)
    a["low"]=a.index.start_time
    return a
def stages():
    first=gdp()
    x=pd.read_csv("r1387/nowcasts.csv",parse_dates=["day"])
    x=x[x.eligible].sort_values("day")
    rows=[];signals=[]
    for q,v in x.groupby("quarter"):
        t=pd.Period(q)
        y=first.loc[t] if t in first.index else None
        prev=first.loc[t-1]
        before=prev.speed
        assert np.isfinite(before) and before!=0
        reported=y.edition if y is not None else pd.NaT
        begin=t.start_time;end=t.end_time.normalize()
        for label in ["negative","slower","turn"]:
            truth=None if y is None else bool(y.annualized<0 if label=="negative" else y.speed<0 if label=="slower" else y["turn"])
            state=dict(quarter=q,target=label,reported=reported,begin=begin,end=end,truth=truth)
            date=None;seen={};eligible=[];active=False;flips=0;positive=0;changes=0
            for r in v.itertuples():
                assert y is None or r.day<reported
                if label!="negative" and prev.edition>r.day:continue
                speed=np.sign(r.estimate-prev.annualized) if prev.edition<=r.day else np.nan
                event=bool(r.estimate<0 if label=="negative" else speed<0 if label=="slower" else before*speed<0)
                if not eligible and event:seen["initial"]=r.day
                if eligible:changes+=int(event!=active)
                if event:
                    seen.setdefault("first",r.day)
                    if date is None:
                        date=r.day;flips+=1
                    elif active:
                        seen.setdefault("twice",r.day)
                        if (r.day-date).days>=7:seen.setdefault("week",r.day)
                    positive+=1
                else:date=None
                active=event
                eligible.append(r.day)
                signals.append(dict(quarter=q,target=label,day=r.day,estimate=r.estimate,available=prev.edition,
                              last=prev.annualized if prev.edition<=r.day else None,direction=speed,alert=event))
            assert eligible
            for method in ["initial","first","twice","week"]:
                day=seen.get(method,pd.NaT)
                rows.append(dict(**state,method=method,earliest=eligible[0],updates=len(eligible),alerts=positive,episodes=flips,
                     switches=changes,day=day,indicator=pd.notna(day),days_to_release=(reported-day).days,
                     days_to_end=(end-day).days,days_to_start=(begin-day).days,wait=(day-seen.get("first",pd.NaT)).days))
    a=pd.DataFrame(rows);x=pd.DataFrame(signals)
    out(x,"r1409/decisions.csv")
    out(a,"r1410/alerts.csv")
    return a
def run():
    x=stages()
    v=x[x.truth.notna()]
    rows=[];changes=[]
    for (k,m),d in v.groupby(["target","method"]):
        for sample,g in [("all",d),("clean",d[~d.begin.dt.year.isin([2020,2021])]),("regular",d[~d.quarter.isin(["2025Q3","2025Q4"])])]:
            for timing in ["before_release","by_end","thirty_left"]:
                flag=g.indicator if timing=="before_release" else g.days_to_end.ge(0 if timing=="by_end" else 30)
                truth=g.truth.astype(bool)
                hits=g[flag&truth]
                rows.append(dict(target=k,method=m,sample=sample,cut=timing,n=len(g),events=truth.sum(),hit=len(hits),
                   missed=(truth&~flag).sum(),false=(~truth&flag).sum(),silent=(~flag&~truth).sum(),
                   release=hits.days_to_release.median() if len(hits) else np.nan,remaining=hits.days_to_end.median() if len(hits) else np.nan,
                   before_quarter=(hits.days_to_start>0).sum(),wait=hits.wait.median() if len(hits) else np.nan))
        if m=="first":
            for f in [True,False]:
                a=d[d.truth==f]
                changes.append(dict(target=k,truth=f,n=len(a),alert=a.indicator.sum(),multiple=a.episodes.gt(1).sum(),
                    only_after=a.days_to_end.lt(0).sum(),no_warning=(~a.indicator).sum(),reversals=a.switches.sum()))
    out(pd.DataFrame(rows),"r1411/diagnostics.csv")
    out(pd.DataFrame(changes),"r1411/flips.csv")
if __name__=="__main__":run()
