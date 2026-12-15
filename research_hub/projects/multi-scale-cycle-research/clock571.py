"""US-DATING 1.1: ex-post timing classes. No prediction of historical NBER state."""
from dating565 import data,checks,chronology,span,finance,periods,assets,Path,pd,np,out,last
def classify(t,cycles):
    on=next((r for r in cycles if r["first"]<=t<=r["trough"]),None)
    if on:return "already",on["first"]
    soon=next((r["first"] for r in cycles if t<r["first"]<=t+24),None)
    if soon:return ("near" if span(soon,t)<=12 else "far"),soon
    return ("no_target" if t+24<=last else "pending"),None
def repartition(cycles):
    a=pd.read_csv("r562/signals.csv")
    a.known=pd.PeriodIndex(a.known,freq="M")
    entries=[]
    for r in a.itertuples():
        status,event=classify(r.known,cycles)
        entries.append(dict(signal=r.signal,known=r.known,case=status,first=event,
              lead=span(event,r.known) if event else None,year2020=event==pd.Period("2020-03")))
    z=pd.DataFrame(entries)
    out(z,"r566/classes.csv")
    rows=[]
    for k,g in z.groupby("signal"):
        labels=g.case.value_counts()
        seen=g[g.case.isin(["near","far"])]
        distinct=set(seen["first"])
        rows.append(dict(key=k,n=len(g),**{name:labels.get(name,0) for name in ["already","near","far","no_target","pending"]},
              different=len(distinct),non_pandemic=len(distinct-{pd.Period("2020-03")})))
    out(pd.DataFrame(rows),"r566/counts.csv")
    return z
def unwind(x,cycles):
    slope=(data("GS10")-data("TB3MS")).shift(2).reindex(periods)
    assert slope.notna().all()
    positive=slope.ge(0)&slope.shift().ge(0)
    raw=x[x.signal=="inversion"].copy()
    rows=[];prev=None
    for t in raw.known:
        if prev and t<=prev:continue
        assert (slope.loc[t-1:t]<0).all()
        good=positive.loc[t+1:]
        end=good[good].index.min() if good.any() else None
        status,event=classify(t,cycles)
        after,future=classify(end,cycles) if end else ("pending",None)
        rows.append(dict(inversion=t,case=status,restored=end,elapsed=span(end,t) if end else None,
              restored_case=after,next_start=future,lead=span(future,end) if future else None))
        if end is None:break
        prev=end
    out(pd.DataFrame(rows),"r567/clock.csv")
def paths(x,cycles):
    r=100*assets().market
    rows=[]
    for e in x[x.signal=="inversion"].itertuples():
        t=e.known
        if t<r.index.min() or e.case in ["already","pending"]:continue
        intervals={}
        if e.case=="no_target":intervals["without_start"]=t+24
        else:
            intervals["pre_start"]=e.first-1
            c=next(a for a in cycles if a["first"]==e.first)
            if "peak_announcement" in c:
                intervals["announcement_month"]=pd.Period(c["peak_announcement"],freq="M")
        for label,end in intervals.items():
            if end>r.index.max() or end<=t:continue
            s=r.loc[t+1:end].cumsum()
            assert len(s)==span(end,t)
            dd=s.cummax().clip(lower=0)-s
            rows.append(dict(trigger=t,endpoint=label,last=end,n=len(s),log_return=s.iloc[-1],
                max_close_drawdown=100*(-np.expm1(-dd.max()/100)),trough=dd.idxmax() if dd.max()>0 else None))
    out(pd.DataFrame(rows),"r568/paths.csv")
def response():
    from rates497 import curve
    r=100*assets()[["market","Chips","Banks","Oil","Gold"]]
    a=pd.read_csv("r564/returns.csv")
    df=curve()
    rows=[];bonds=[]
    for (k,h),g in a[~a.overlaps_kept].groupby(["signal","h"]):
        y=r.rolling(h).sum()
        for t in pd.PeriodIndex(g.start,freq="M"):
            past=y.loc[:t-1].dropna()
            if len(past)<24:continue
            for name in r.columns:
                current=y.at[t+h,name]
                benchmark=past[name].mean()
                rows.append(dict(key=k,h=h,t=t,asset=name,old=len(past),realized=current,base=benchmark,delta=current-benchmark))
            if h==12 and t+12<=df.index.max():
                rx=10*df.at[t,"ACMY10"]-9*df.at[t+12,"ACMY09"]-df.at[t,"ACMY01"]
                bonds.append(dict(key=k,t=t,bond_estimate=rx,equity=y.at[t+h,"market"]))
    z=pd.DataFrame(rows)
    out(z,"r569/paired.csv")
    out(z.groupby(["key","h","asset"]).agg(n=("t","size"),positive=("delta",lambda x:(x>0).sum()),
          mean=("delta","mean"),median=("delta","median"),negative_return=("realized",lambda x:(x<0).sum())).reset_index(),"r569/results.csv")
    out(pd.DataFrame(bonds),"r570/paired.csv")
def audit():
    from md432 import archives,monthly
    from match463 import vintage
    reg=pd.read_csv("r463/index.csv").query("key=='GS10'").set_index("q")
    z=archives()
    rows=[]
    spread=data("GS10")-data("TB3MS")
    for v,page in sorted(z.items()):
        if v.month not in [2,5,8,11] or str(v.asfreq("Q")) not in reg.index:continue
        q=v.asfreq("Q")
        ten,stamp=vintage(q,"GS10")
        assert stamp["sha256"]==reg.at[str(q),"sha256"]
        archive,_=monthly(v,page)
        prior=v-1
        for t in [prior-1,prior]:
            if t not in ten.index or t not in archive.index:continue
            estimate=ten[t]-archive.at[t,"TB3MS"]
            rows.append(dict(quarter=q,observed=t,calendar=t+2,comparable=(t+2)>=q.asfreq("M"),
                missing=pd.isna(estimate),gap_bp=100*(estimate-spread[t]),
                sign_diff=bool((estimate<0)!=(spread[t]<0)) if pd.notna(estimate) else None))
    out(pd.DataFrame(rows),"r571/check.csv")
if __name__=="__main__":
    checks()
    c=chronology()
    x=repartition(c)
    unwind(x,c)
    paths(x,c)
    response()
    audit()
