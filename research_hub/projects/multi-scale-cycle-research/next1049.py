"""PAYROLL-POLICY 1.0. A release can precede a first move, or a later reversal."""
from long978 import pd,np,out,Path,sha256,json
terms=[30,90,180,365]
def prepare():
    dates=pd.read_csv("r1036/events.csv",parse_dates=["day"]).query("ok")
    e=dates[dates.day.between("1995-02-04","2026-09-16")].copy()
    acts=pd.read_csv("r690/actions.csv",parse_dates=["date"]).set_index("date")
    pre=pd.read_csv("r976/clock.csv",parse_dates=["date"]).query("event=='FOMC'").set_index("date")
    assert len(acts)==92 and acts.index.is_unique and not acts.delta.eq(0).any()
    rates={}
    for tag in ["DGS2","DGS10"]:
        path=Path(".local/"+tag+"186.csv")
        assert sha256(path.read_bytes()).hexdigest()==json.loads(Path("r498/inputs.json").read_text())[path.name]
        rates[tag]=pd.read_csv(path,index_col=0,parse_dates=True).iloc[:,0].dropna()
    rows=[];checks=[];states=[]
    limit=pd.Timestamp("2026-09-16")
    for r in e.itertuples():
        t=r.day
        old=acts.loc[:t]
        d=int(old.dir.iloc[-1])
        days=(t-old.index[-1]).days
        obj=dict(period=r.period,origin=t,v1=r.v1,v2=r.v2,side=r.side,prior=r.last,center=r.center,
                 policy=pre.loc[:t].v1.iloc[-1],level=old.midpoint.iloc[-1],direction=d,age=np.log1p(days))
        for h in [93,365]:obj["cum"+str(h)]=100*old[old.index>t-pd.Timedelta(days=h)].delta.sum()
        for regime,lag in [("slow",93),("fast",1)]:
            features=dict(**obj,regime=regime)
            for k,x in rates.items():
                q=x.loc[:t-pd.Timedelta(days=lag)]
                assert len(q)>63 and q.index[-1]<t
                features[k]=q.iloc[-1]
                features[k+"change"]=q.iloc[-1]-q.iloc[-64]
                features[k+"asof"]=q.index[-1]
            states.append(features)
        for mode,delay in [("base",0),("week",7)]:
            start=t+pd.Timedelta(days=delay)
            for h in terms:
                stop=start+pd.Timedelta(days=h)
                if stop>limit:continue
                g=acts[(acts.index>start)&(acts.index<=stop)]
                first=g.index.min() if len(g) else pd.NaT
                direct=int(g.dir.iloc[0]) if len(g) else 0
                switched=g[g.switch]
                reversal=switched.index.min() if len(switched) else pd.NaT
                action=100*g.delta.sum()
                before=acts.loc[:start].midpoint.iloc[-1]
                last=acts.loc[:stop].midpoint.iloc[-1]
                assert abs(action-100*(last-before))<1e-8
                rows.append(dict(period=r.period,origin=t,start=start,end=stop,mature=stop+pd.Timedelta(days=3),mode=mode,h=h,
                   move=action,first=first,direct=direct,reverse=reversal,turned=len(switched)>0,first_reverse=bool(g.switch.iloc[0]) if len(g) else False,
                   n=len(g),scheduled=len(g[g.unscheduled==0]),special=len(g[g.unscheduled==1]),opposite=bool(direct*action<0)))
    v=pd.DataFrame(rows);x=pd.DataFrame(states)
    assert x.notna().all().all()
    out(x,"r1048/known.csv");out(v,"r1048/labels.csv")
    for (mode,h),w in v.groupby(["mode","h"]):
        check=dict(mode=mode,h=h,n=len(w),none=w.direct.eq(0).sum(),up=w.direct.gt(0).sum(),down=w.direct.lt(0).sum(),
               unique_up=w[w.direct==1]["first"].nunique(),unique_down=w[w.direct==-1]["first"].nunique(),
               next_reverse=w.first_reverse.sum(),reverse_count=w.turned.sum(),unique_reverse=w.reverse.nunique(),
               with_special=(w.special>0).sum(),opposite=w.opposite.sum(),roundtrip=((w.n>0)&(w.move==0)).sum())
        checks.append(check)
    out(pd.DataFrame(checks),"r1049/support.csv")
    out(v[v.turned].groupby(["mode","h","reverse"]).agg(n=("origin","size"),oldest=("origin","min"),last=("origin","max"),
                                        immediate=("first_reverse","sum")).reset_index(),"r1049/repetition.csv")
    print(len(x),len(v))
if __name__=="__main__":prepare()
