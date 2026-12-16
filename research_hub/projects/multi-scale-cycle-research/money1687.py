"""EA-MONEY-CREDIT 1.0. Separate simultaneous previous-month restatements from same-vintage changes."""
from html1682 import pd,np,Path,out,tokens
def changes(d):
    d=d.sort_values(["axis","period"]).copy()
    d["old"]=d.groupby("axis").current.shift()
    last=d.groupby("axis").period.shift()
    ok=last.notna()&(last==(pd.PeriodIndex(d.period,freq="M")-1).astype(str))
    d.loc[~ok,"old"]=np.nan
    d["restated"]=(d.prior-d.old).round(5)
    d["current_change"]=(d.current-d.prior).round(5)
    d["apparent"]=(d.current-d.old).round(5)
    d["same"]=np.sign(d.current_change)==np.sign(d.apparent)
    d["opposite"]=d.current_change*d.apparent<0
    d["only_new"]=d.current_change.ne(0)&d.apparent.eq(0)
    d["only_restatement"]=d.current_change.eq(0)&d.apparent.ne(0)
    d["revised"]=d.restated.abs()>0
    assert np.allclose((d.current_change+d.restated)[ok],d.apparent[ok])
    return d
def states(g,field):
    a=g.sort_values("period")
    phase=prior=0
    last=None;rows=[]
    for r in a.itertuples():
        q=pd.Period(r.period,freq="M")
        if last is None or q!=last+1:phase=prior=0
        valid=np.isfinite(getattr(r,field))
        sign=int(np.sign(getattr(r,field))) if valid else 0
        old=phase
        if sign and prior==sign:phase=sign
        if not valid:phase=0
        turn=phase*old<0
        rows.append(dict(period=r.period,day=r.day,axis=r.axis,method=field,sign=sign,phase=phase,
                    initialized=phase!=0,warning=phase*sign<0,turn=turn,
                    first=previous if turn else pd.NaT,low=(q-1).start_time if turn else pd.NaT))
        prior=sign;last=q;previous=r.day
    return pd.DataFrame(rows)
def match(z):
    records=[]
    for k,g in z[z.turn].groupby("axis"):
        exact=g[g.method=="current_change"].sort_values("day")
        other=g[g.method=="apparent"].sort_values("day")
        used=set()
        for lag in [0,-1,1]:
            for r in exact.itertuples():
                if r.period in used:continue
                when=str(pd.Period(r.period,freq="M")+lag)
                if ("other",when) in used:continue
                if not ((other.period==when)&(other.phase==r.phase)).any():continue
                used.update([r.period,("other",when)])
                records.append(dict(axis=k,official=r.period,apparent=when,lag=lag,phase=r.phase))
        for r in exact.itertuples():
            if r.period not in used:records.append(dict(axis=k,official=r.period,phase=r.phase))
        for r in other.itertuples():
            if ("other",r.period) not in used:records.append(dict(axis=k,apparent=r.period,phase=r.phase))
    return pd.DataFrame(records)
def leads(z):
    rows=[]
    a=z[z.method=="current_change"]
    for s,g in a[a.turn].groupby("axis"):
        for k,v in a.groupby("axis"):
            if k==s:continue
            x=v.set_index("period").sort_index()
            for r in g.itertuples():
                if r.period not in x.index:continue
                now=x.loc[r.period]
                if not now.initialized:continue
                assert now.day==r.day
                q=pd.Period(r.period,freq="M")
                for h in [1,3,6,12]:
                    dates=pd.period_range(q+1,q+h,freq="M").astype(str)
                    if not dates.isin(x.index).all():continue
                    future=x.loc[dates]
                    if not future.initialized.all():continue
                    turns=future[future.turn]
                    hit=len(turns)>0
                    event=turns.iloc[0] if hit else None
                    rows.append(dict(source=s,target=k,origin=r.day,period=r.period,h=h,through=future.day.iloc[-1],
                          same=now.turn,aligned=now.phase==r.phase,observed=hit,early=hit and r.day<event.low,
                          start=event.low if hit else pd.NaT,confirmation=event.day if hit else pd.NaT,
                          direction=event.phase if hit else np.nan))
    d=pd.DataFrame(rows)
    d["common"]=d.groupby(["origin","source","target"]).h.transform("size")==4
    return d
def summary(a):
    rows=[]
    for sample,g in [("all",a),("common",a[a.common])]:
        for (s,k,h),x in g.groupby(["source","target","h"]):
            e=x[x.early]
            rows.append(dict(sample=sample,source=s,target=k,h=h,n=len(x),simultaneous=x.same.sum(),observed=x.observed.sum(),
              early=len(e),distinct=e.confirmation.nunique(),up=e[e.direction>0].confirmation.nunique(),
              down=e[e.direction<0].confirmation.nunique()))
    return pd.DataFrame(rows)
def run():
    for n in range(1683,1688):Path("r"+str(n)).mkdir(exist_ok=True)
    d=changes(pd.read_csv("r1682/values.csv",parse_dates=["day"]))
    note=d.previous_in_note.notna()&d.old.notna()
    assert d.loc[note,"previous_in_note"].eq(d.loc[note,"old"]).all()
    out(d,"r1683/components.csv")
    x=d[d.old.notna()].groupby("axis").agg(n=("day","size"),revised=("revised","sum"),same=("same","sum"),
        opposite=("opposite","sum"),only_new=("only_new","sum"),only_restatement=("only_restatement","sum"))
    out(x.reset_index(),"r1683/changes.csv")
    z=pd.concat([states(g,k) for _,g in d[d.old.notna()].groupby("axis") for k in ["apparent","current_change"]],ignore_index=True)
    out(z,"r1684/states.csv")
    pairs=match(z)
    out(pairs,"r1685/matches.csv")
    v=leads(z)
    out(v,"r1686/pairs.csv")
    s=summary(v);out(s,"r1687/summary.csv")
    print(x.to_string())
    print(pairs.groupby("axis").agg({"official":"count","apparent":"count","lag":lambda r:r.eq(0).sum()}))
    print(s.query("sample=='common' & h==6").to_string(index=False))
if __name__=="__main__":run()
