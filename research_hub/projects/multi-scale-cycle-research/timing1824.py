"""Revision decomposition and public chronology. No observation crosses a gap."""
from reconcile1824 import pd,np,out
def originals():
    a=pd.read_csv("r1821/panel.csv",parse_dates=["day"])
    x=a[a.eligible].copy()
    x.index=pd.PeriodIndex(x.period,freq="M")
    return x
def parts(x):
    t=pd.read_csv("r1819/lags.csv.gz")
    s=t[t.axis.isin(["work","production","orders","demand"])&t.lag.eq(1)]
    b=s[~s.duplicated(["period","axis"],keep=False)].pivot(index="period",columns="axis",values="value")
    b.index=pd.PeriodIndex(b.index,freq="M")
    y=x.shift(1).where(pd.Series(x.index-1,index=x.index).eq(pd.Series(x.index,index=x.index).shift(1)),axis=0)
    common=x.parts&y.parts.eq(True)
    q=pd.DataFrame(dict(period=x.period,day=x.day,first=x.total,then_prior=x.v1,previous=y.total,dual=x.dual&y.dual.eq(True)))
    q["revision"]=q.then_prior-q.previous
    q["flip"]=np.sign(q.then_prior)*np.sign(q.previous)<0
    q["public_flip"]=np.sign(q.then_prior.round(2))*np.sign(q.previous.round(2))<0
    for k in b:q[k]=(b[k]-y[k]).where(common)
    q["parts_gap"]=q.revision-q[list(b)].sum(axis=1,min_count=4)
    q["parts_match"]=q.parts_gap.abs().le(.01000001)
    q=q[q.previous.notna()].copy()
    out(q,"r1822/changes.csv")
    groups=[]
    for label,g in [("all",q),("dual",q[q.dual]),("early",q[~q.dual])]+list(q.groupby(q.index.year//5*5)):
        groups.append(dict(group=label,n=len(g),flips=g.flip.sum(),public_flips=g.public_flip.sum(),
                      positive=(g["first"]>0).sum(),revision_mean=g.revision.mean(),revision_abs=g.revision.abs().mean(),
                      comparable=g.parts_match.sum(),**{k:g.loc[g.parts_match,k].abs().mean() for k in b}))
    out(pd.DataFrame(groups),"r1822/summary.csv")
    w=pd.DataFrame(dict(period=x.period,day=x.day,dual=x.dual&y.dual.eq(True),change=x.ma3-y.ma3,
        incoming=(x.v0-x.v3)/3,revision=(x.v1+x.v2+x.v3)/3-y.ma3,rounding=x.ma3-(x.v0+x.v1+x.v2)/3)).dropna()
    assert (w.change-w.incoming-w.revision-w.rounding).abs().max()<1e-9 and w.index.equals(q.index)
    w["opposite"]=w.change*w.incoming<0
    w["larger"]=w.revision.abs()>w.incoming.abs()
    w["clear_opposite"]=w.opposite&w.change.abs().gt(.01)&w.incoming.abs().gt(.005)
    out(w,"r1823/ma3.csv")
    print(w.groupby("dual")[["opposite","clear_opposite","larger"]].sum())
    print(w[["change","incoming","revision","rounding"]].abs().mean())
def timing(x):
    y=pd.read_csv("r1073/states.csv",parse_dates=["day","finish"])
    c=pd.read_csv("r1355/states.csv",parse_dates=["day","end"])
    a=pd.concat([y[y.credit.eq(2)&y.valid],c[c.span.eq(13)&c.valid].rename(columns={"end":"finish"})],ignore_index=True)
    rows=[]
    for key,g in a.groupby("axis"):
        g=g.sort_values("day")
        for p,r in x.iterrows():
            t=r.day
            if not (g.day.min()<=t<=g.day.max()):continue
            prev=g[g.day<t];later=g[g.day>t];same=g[g.day.eq(t)]
            unit=g[g.finish.dt.to_period("M")==p] if key in ("I","P") else g.iloc[:0]
            assert len(unit)<=1
            if prev.empty or later.empty:continue
            last=prev.iloc[-1];nxt=later.iloc[0]
            rows.append(dict(axis=key,period=str(p),day=t,full_month=str(t.to_period("M")+1),
                prior=last.day,prior_age=(t-last.day).days,same_day=len(same),next_day=nxt.day,
                wait=(nxt.day-t).days,next_end=nxt.finish,next_already_ended=nxt.finish<t,
                same_period=unit.day.min(),days_after=(t-unit.day.min()).days,dual=r.dual))
    s=pd.DataFrame(rows)
    out(s,"r1824/clocks.csv")
    print(s.groupby("axis").agg(n=("day","size"),last=("prior_age","median"),same=("same_day","sum"),
        next_days=("wait","median"),finished=("next_already_ended","sum"),matched=("days_after","count"),days=("days_after","median")))
    print(s.groupby("axis").days_after.agg([lambda g:(g>0).sum(),lambda g:(g==0).sum(),lambda g:(g<0).sum()]))
if __name__=="__main__":
    x=originals()
    parts(x);timing(x)
