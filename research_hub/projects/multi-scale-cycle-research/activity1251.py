"""ACTIVITY-CLOCK 1.0. Never backdate a warning to an observation month."""
from turn422 import pd,np,out
from itertools import product
def signals():
    first=pd.read_csv("r1235/levels.csv",parse_dates=["release_date"])
    early=pd.read_csv("r1232/eligible.csv",index_col="month")
    x=first.join(early[["diffusion"]],on="month")
    x.month=pd.PeriodIndex(x.month,freq="M")
    assert x.release_date.is_monotonic_increasing
    outrows=[]
    for col in ["ma3","recent_ma","chain","diffusion"]:
        for shift in [0,-.10,.10]:
            lo=(-.35 if col=="diffusion" else -.70)+shift
            hi=lo if col=="diffusion" else .20+shift
            prev=None;old=None;phase=None;rebound=False
            for row in x.itertuples():
                v=getattr(row,col)
                ok=np.isfinite(v)
                consecutive=ok and old is not None and np.isfinite(old) and prev+1==row.month
                action="none";cross=False
                if not consecutive:
                    phase=-1 if ok and v<lo else 1 if ok else None
                    rebound=False
                elif phase==1 and v<lo and old>=lo:
                    action="down";phase=-1;rebound=False
                elif phase==-1:
                    if not rebound and v>lo and old<=lo:
                        cross=True;rebound=True
                    if v>hi and old<=hi:
                        action="up";phase=1
                outrows.append(dict(model=col,shift=shift,low=lo,high=hi,period=row.month,day=row.release_date,
                     reading=v,phase=phase,linked=consecutive,signal=action,initial_recovery=cross))
                old=v;prev=row.month
    a=pd.DataFrame(outrows)
    out(a,"r1248/states.csv")
    real=a[(a.model=="ma3")&a["shift"].eq(0)]
    out(real[real.signal.ne("none")|real.initial_recovery],"r1248/alerts.csv")
    out(a[a.signal.ne("none")].groupby(["model","shift","signal"]).agg(count=("day","size"),year=("day",lambda s:s.dt.year.nunique())).reset_index(),"r1248/support.csv")
    return a
def official():
    d=pd.read_csv("r558/dates.csv").query("peak>='2001-01'")
    rows=[]
    for e in d.itertuples():
        for tag,first,ann in [("down",e.first,e.peak_announcement),("up",e.recovery,e.trough_announcement)]:
            rows.append(dict(signal=tag,first=pd.Period(first),announced=pd.Timestamp(ann)))
    return rows
def align(a):
    dates=official()
    rows=[];matches=[]
    for (model,shift),g in a.groupby(["model","shift"]):
        q=g[g.signal!="none"]
        links={}
        for item in dates:
            ref=item["first"];action=item["signal"]
            gap=q.day.dt.to_period("M").array.asi8-ref.ordinal
            subset=q[q.signal.eq(action)&(abs(gap)<=12)]
            selected=subset.day.min()
            matches.append(dict(model=model,shift=shift,**item,chosen=selected,alerts=len(subset),
                    lead=ref.ordinal-selected.to_period("M").ordinal if pd.notna(selected) else None,
                    comparable=(g[g.reading.notna()].day.min().to_period("M")<=ref-12)))
            for e in subset.itertuples():
                lag=e.day.to_period("M").ordinal-ref.ordinal
                status="before" if lag<0 else "same" if lag==0 else "after_onset" if e.day<item["announced"] else "after_official"
                links[e.day]=dict(reference=ref,lag=lag,selected=e.day==selected,status=status,
                    official=item["announced"],days_before_official=(item["announced"]-e.day).days)
        for e in q.itertuples():
            status="pending" if e.day.to_period("M")+12>pd.Period("2026-11") else "outside"
            info=links.get(e.day,dict(status=status,selected=False))
            rows.append(dict(model=model,shift=shift,signal=e.signal,day=e.day,period=e.period,**info))
    out(pd.DataFrame(rows),"r1249/alerts.csv")
    out(pd.DataFrame(matches),"r1249/cycles.csv")
def compare(a):
    z=a[a["shift"]==0]
    base=z[z.model=="ma3"].set_index("day")
    checks=[]
    for name in ["chain","recent_ma","diffusion"]:
        v=z[z.model==name].set_index("day")
        ok=base.linked&v.linked
        for signal in ["up","down"]:
            r=base.signal.eq(signal)&ok
            b=v.signal.eq(signal)&ok
            checks.append(dict(model=name,side=signal,comparable=ok.sum(),original=r.sum(),alternative=b.sum(),common=sum(r&b),
                              first_only=sum(r&~b),alternative_only=sum(~r&b)))
    out(pd.DataFrame(checks),"r1250/clock.csv")
    i=pd.read_csv("r1073/states.csv",parse_dates=["day"]).query("axis=='I' and credit==2")
    records=[]
    for r in official():
        phase=-1 if r["signal"]=="down" else 1
        ref=r["first"]
        where=abs(i.day.dt.to_period("M").array.asi8-ref.ordinal)<=12
        watches=i[where&(i.prior==-phase)&(i.sign==phase)&~i.turn]
        confirms=i[where&i.turn&(i.phase==phase)]
        match=base[(abs(base.index.to_period("M").asi8-ref.ordinal)<=12)&base.signal.eq(r["signal"])]
        records.append(dict(**r,industrial_watch=watches.day.min(),industrial_turn=confirms.day.min(),
                 industrial_alerts=len(watches),activity=match.index.min(),activity_alerts=len(match)))
    out(pd.DataFrame(records),"r1251/paired.csv")
if __name__=="__main__":
    f=signals();align(f);compare(f)
