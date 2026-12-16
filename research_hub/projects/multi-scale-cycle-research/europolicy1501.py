"""ECB-SURVEY-TRANSMISSION. Distinguish announced directions, survey quarters and calendar cutoffs."""
from fx1216 import rates,pd,np,out
from predict956 import nonoverlap
from turn422 import ridge
cut=pd.Timestamp("2026-09-10")
def prepare():
    x=pd.read_csv("r1489/panel.csv",parse_dates=["known","conservative"])
    x["period"]=pd.PeriodIndex(x.period,freq="Q")
    assert x.period.is_unique and (x.period==pd.period_range("2003Q2","2026Q4",freq="Q")).all()
    for axis in ["supply","demand"]:
        s=x[axis+"B3"]
        x[axis+"_last"]=x[axis+"F3"].shift()
        x[axis+"_miss"]=s-x[axis+"_last"]
        state=prior=0;signal=[];turn=[];low=[]
        for j,val in zip(x.period,s):
            new=int(np.sign(val))
            before=state
            if new and prior==new:state=new
            signal.append(state);turn.append(before*state<0)
            low.append((j-2).start_time if before*state<0 else pd.NaT)
            prior=new
        x[axis+"_phase"]=signal;x[axis+"_turn"]=turn;x[axis+"_start"]=low
    a=pd.read_csv("r1217/map.csv",parse_dates=["effective","decision"]).sort_values("effective")
    assert a.decision.is_monotonic_increasing
    p=a.groupby("decision").agg(net=("delta","sum"),rate=("level","last"),steps=("effective","size")).reset_index()
    assert (p.rate.diff()-p.net).abs().dropna().max()<1e-9 and p.decision.max()==cut
    p=p[p.net.ne(0)].copy()
    p["direction"]=np.sign(p.net);p["turn"]=p.direction.mul(p.direction.shift()).lt(0)
    p["episode"]=p.turn.cumsum()
    out(x,"r1499/information.csv")
    out(p,"r1500/policy.csv")
    return x,p
def horizons(x,p):
    rows=[];series=rates()
    for clock in ["known","conservative"]:
        stamps=x[x[clock].notna()].sort_values(clock)
        for r in stamps.itertuples():
            t=getattr(r,clock)
            if t>cut:continue
            past=p[p.decision<=t]
            later=p[p.decision>t]
            current=past.iloc[-1]
            o=dict(period=r.period,clock=clock,origin=t,latest=current.decision,side=current.direction,
                 rate=current.rate,episode=current.episode,age=np.log1p((t-current.decision).days))
            for h in [93,365]:
                o["change"+str(h)]=past.loc[past.decision>t-pd.Timedelta(days=h),"net"].sum()
            prior=series[series.index<t-pd.Timedelta(days=3)]
            o["quote"]=prior.index[-1]
            for k in ["EURUSD","EURGBP"]:
                o[k]=prior[k].iloc[-1]-prior[k].iloc[-64]
            for h in [1,3,6,12]:
                start=(t.to_period("M")+1).start_time
                end=(t.to_period("M")+h).end_time.normalize()
                complete=end<=cut
                actions=later[(later.decision>=start)&(later.decision<=end)]
                preceding=past[past.decision>t-pd.DateOffset(months=h)]
                informed=later[later.decision<start]
                rows.append(dict(**o,h=h,begin=start,mature=end,complete=complete,
                   y=actions.net.sum() if complete else np.nan,moves=len(actions) if complete else None,
                   first=actions.decision.min() if complete else pd.NaT,
                   hold=preceding.net.sum(),excluded_moves=len(informed) if start<=cut else None))
    d=pd.DataFrame(rows)
    assert (d.quote<d.origin).all() and (d.latest<=d.origin).all() and (d.origin<d.begin).all()
    out(d,"r1500/windows.csv")
    return d.merge(x,on="period",validate="many_to_one")
def sequence(x,p):
    records=[]
    for axis in ["supply","demand"]:
        for clock in ["known","conservative"]:
            v=x.copy()
            v["day"]=v[clock]
            # A missing issue between two dated releases censors the reverse sequence.
            sources=[("credit",v[v[axis+"_turn"]&v.day.notna()],p[p.turn].rename(columns={"decision":"day"}),cut),
                 ("policy",p[p.turn].rename(columns={"decision":"day"}),v[v[axis+"_turn"]&v.day.notna()],v.day.max())]
            for direction,a,b,end in sources:
                for _,r in a.iterrows():
                    t=r.day
                    if t<v.day.min() or t>cut:continue
                    side=r[axis+"_phase"] if direction=="credit" else r.direction
                    for h in [90,180,365]:
                        limit=t+pd.Timedelta(days=h)
                        context=dict(axis=axis,source=direction,clock=clock,origin=t,side=side,h=h,end=limit)
                        status="ok"
                        if limit>end:status="censored"
                        if direction=="policy":
                            prev=v[v.conservative<=t] if clock=="conservative" else v[v.day<=t]
                            if prev.empty or not prev.iloc[-1][axis+"_phase"]:status="no_phase"
                            if clock=="known" and v.loc[v.day.isna(),"period"].between(t.to_period("Q"),limit.to_period("Q")).any():status="gap"
                        candidates=b[b.day.gt(t)&b.day.le(limit)]
                        if candidates.empty or status!="ok":
                            records.append(dict(**context,status=status,hit=False,early=False));continue
                        f=candidates.iloc[0]
                        start=f.day if direction=="credit" else f[axis+"_start"]
                        records.append(dict(**context,status=status,hit=True,early=t<start,target=f.day,
                           low=start,lead=(start-t).days,target_side=f.direction if direction=="credit" else f[axis+"_phase"]))
    s=pd.DataFrame(records)
    out(s,"r1501/pairs.csv")
    z=s[s.status=="ok"].copy()
    z["unique_day"]=z.target.where(z.early)
    out(z.groupby(["source","axis","clock","h"]).agg(n=("origin","size"),hit=("hit","sum"),early=("early","sum"),
                      distinct=("unique_day","nunique")).reset_index(),"r1501/support.csv")
def run():
    a,p=prepare();horizons(a,p);sequence(a,p)
if __name__=="__main__":run()
