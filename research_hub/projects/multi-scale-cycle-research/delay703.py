"""US-DATING 1.2. Match later signals to the ORIGINAL recession horizon."""
from dating565 import span,assets,Path,pd,np,out,last,checks,read,put
def match():
    df=pd.read_csv("r567/clock.csv")
    assert len(df)==10
    z=pd.read_csv("r562/signals.csv")
    dt=pd.read_csv("r558/dates.csv")
    rows=[]
    for r in df.itertuples():
        t=pd.Period(r.inversion)
        for h in (12,24):
            end=min(t+h,last)
            past=dt[(dt["first"]<=str(t))&(dt.trough>=str(t))]
            future=dt[(dt["first"]>str(t))&(dt["first"]<=str(end))]
            case="ongoing" if len(past) else "early" if len(future) else "censored" if t+h>last else "miss"
            event=next((a for a in (past if len(past) else future).itertuples()),None)
            start=pd.Period(event.first) if event else None
            public=pd.Period(event.peak_announcement,freq="M") if event and pd.notna(event.peak_announcement) else None
            for key in ["C+","M-","sahm","restored"]:
                y=[r.restored] if key=="restored" else z[z.signal==key].known
                q=min((pd.Period(a) for a in y if pd.notna(a) and str(t)<a<=str(end)),default=None)
                status=("incomplete" if end<t+h else "absent") if q is None else (
                        "already" if case=="ongoing" else "unresolved" if case=="censored" else "false_alarm" if case=="miss"
                        else "lead" if q<start else "same" if q==start else "late")
                rows.append(dict(t=t,h=h,key=key,case=case,first=start,initial=span(start,t) if start else None,
                   available=q,wait=span(q,t) if q else None,status=status,left=span(start,q) if start and q else None,
                   announced=public,until_news=span(public,q) if public and q else None))
    a=pd.DataFrame(rows)
    assert len(a)==80 and not a.case.eq("censored").any()
    out(a,"r698/events.csv")
    result=[]
    for k,d in [("all",a),("later",a[a.t>=pd.Period("1999-09")]),("omit2020",a[a["first"]!=pd.Period("2020-03")])]:
        for (h,key),g in d.groupby(["h","key"]):
            early=g[g.case=="early"]
            keep=g[g.status=="lead"]
            announced=g[g.announced.notna()&g.available.notna()&(g.case=="early")]
            result.append(dict(group=k,h=h,key=key,n=len(g),possible=len(early),kept=len(keep),
               lead_months=early.initial.sum(),left=keep.left.sum(),median_left=keep.left.median() if len(keep) else None,
               late=early.status.isin(["same","late"]).sum(),none=early.available.isna().sum(),
               ongoing=g.case.eq("ongoing").sum(),selected_ongoing=g.status.eq("already").sum(),
               misses=g.case.eq("miss").sum(),retained_misses=g.status.eq("false_alarm").sum(),
               public_comparable=len(announced),ahead_news=(announced.until_news>0).sum(),late_but_before_news=((announced.until_news>0)&(announced.left<=0)).sum()))
    x=pd.DataFrame(result)
    assert (x.possible==x.kept+x.late+x.none).all()
    out(x[x.group=="all"],"r699/lead.csv")
    out(x,"r702/robust.csv")
    return a
def pair(a):
    r=assets()[["market","Chips","Banks","Oil","Gold"]]
    rows=[]
    for e in a.dropna(subset=["available"]).itertuples():
        t=e.t;q=e.available
        for h in [3,12]:
            if t+1<r.index.min() or q+h>r.index.max():continue
            def stats(u):
                x=r.loc[u+1:u+h]
                assert len(x)==h and x.notna().all().all()
                path=x.cumsum()
                return 100*path.iloc[-1],-100*np.expm1(-(path.cummax().clip(lower=0)-path).max())
            m,d=stats(t);v,b=stats(q)
            for k in r:
                rows.append(dict(t=t,confirmation=q,window=e.h,rule=e.key,h=h,asset=k,
                    overlapping=max(0,h-e.wait),old=m[k],new=v[k],delta=v[k]-m[k],old_dd=d[k],new_dd=b[k],dd_improvement=round(d[k]-b[k],10)))
    z=pd.DataFrame(rows)
    for j,s in [(700,z[z.asset=="market"]),(701,z[z.asset!="market"])]:
        out(s,f"r{j}/pairs.csv")
        keys=["window","rule","h","asset"]
        out(s.groupby(keys).agg(n=("t","size"),distinct=("confirmation","nunique"),overlap=("overlapping",lambda x:(x>1e-10).sum()),
             before=("old","median"),after=("new","median"),median_delta=("delta","median"),better=("delta",lambda x:(x>1e-10).sum()),
             dd_better=("dd_improvement",lambda x:(x>1e-10).sum()),dd_delta=("dd_improvement","median")).reset_index(),f"r{j}/stats.csv")
    rows=[]
    for (w,k,h),g in z[z.asset=="market"].groupby(["window","rule","h"]):
        for label,u in [("all",g),("later",g[g.t>=pd.Period("1999-09")]),("omit2020",g[g.t!=pd.Period("2019-09")])]:
            rows.append(dict(window=w,rule=k,h=h,group=label,n=len(u),avg=u.delta.mean(),median=u.delta.median(),dd=u.dd_improvement.median()))
    out(pd.DataFrame(rows),"r702/market.csv")
def snapshot():
    v=pd.read_csv("r414/quarterly.csv").iloc[-1,:10]
    assert v.vintage=="2026Q4" and v.status=="ongoing"
    m=pd.read_csv("r525/clock.csv").query("threshold==0.1")
    assert m.confirmed.tolist()==[1,0,0,0]
    debt=pd.read_csv("r654/latest.csv").query("key=='D' and regime=='new'").iloc[0,:8]
    cn=read("r549/supplement.json")
    assert not cn["xinhua"]["eligible_at_cut"]
    f=read("r411/latest.json")
    assert f["scored"] is False
    x=read("r458/preview.json")
    assert x["official_reading"]=="UNKNOWN"
    Path("r703").mkdir(exist_ok=True)
    put("r703/data.json",dict(cut="2026-12-16 Asia/Shanghai",quarter=v.to_dict(),monthly=m.to_dict("records"),
        debt_yoy_points=debt.to_dict(),policy_survey=f,cn=cn,official=x["official_reading"],orders=False))
if __name__=="__main__":
    checks()
    pair(match())
    snapshot()
