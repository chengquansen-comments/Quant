"""US-SPF-TRANSFER 1.0. No macro realization fields enter the market panel."""
from turn422 import pd,np,out,Path
from long436 import assets
from expect429 import survey
from quantity743 import qend
names=["market","Chips","Banks","Oil","Gold"]
def calendar():
    f=survey()
    cols="k q sign age spf_ahead spf_lead mean_ahead flat_ahead".split()
    u=pd.read_csv("r762/windows.csv",usecols=cols)
    a=u[u.k=="g"].set_index("q").drop(columns="k")
    a.index=pd.PeriodIndex(a.index,freq="Q")
    d=a.join(f[["gknown","pknown","gnext","pnext"]])
    d["alarm"]=-d.sign*d.spf_ahead
    d["up"]=d.alarm.eq(1).astype(int)
    d["down"]=d.alarm.eq(-1).astype(int)
    d["bucket"]=np.minimum(2,((np.expm1(d.age).round()-1)//2))
    d["episode"]=(d.alarm.ne(0)&(d.alarm.ne(d.alarm.shift())|~d.index.isin(d.index+1)))
    for method in ["flat","mean"]:
        d[method+"_action"]=-d.sign*d[method+"_ahead"]
    d["event"]=[str(q+int(h)) if np.isfinite(h) else "" for q,h in zip(d.index,d.spf_lead)]
    d["first_event"]=d.alarm.ne(0)&~d.duplicated(["alarm","event"])
    r=100*assets()[names].rolling(3).sum()
    r=r[r.index.month%3==0].copy()
    r.index=r.index.asfreq("Q")
    d["trend"]=np.sign(r.market.rolling(4).sum().shift())
    return d,r
def analysis(d,r):
    pairs=[];selected=[]
    for t,v in d.iterrows():
        if not v.alarm or t+2>qend:continue
        eligible=d[(d.index+2<t)&(d.sign==v.sign)&(d.bucket==v.bucket)&(d.alarm==0)]
        control=[("phase",eligible),("trend",eligible[eligible.trend==v.trend])]
        for k in names:
            y=r.at[t+1,k]
            base=r[k].loc[:t-2].mean()
            selected.append(dict(q=t,sign=v.alarm,target=v.event,first=v.first_event,episode=v.episode,asset=k,
                         past=r.at[t-1,k],concurrent=r.at[t,k],future=y,delta=y-base,
                         year=r[k].loc[t+1:t+4].sum() if t+5<=qend else None))
            for match,w in control:
                z=r[k].reindex(w.index+1)
                assert z.notna().all() and (not len(w) or w.index.max()+2<t)
                pairs.append(dict(q=t,sign=v.alarm,episode=v.episode,asset=k,rule=match,n=len(w),
                       last=w.index.max()+2 if len(w) else None,actual=y,ref=z.mean(),diff=y-z.mean(),
                       ex=(t.year>2009 or (t+2).year<2008) and (t.year>2021 or (t+2).year<2020)))
    z=pd.DataFrame(selected)
    out(z,"r769/alarms.csv")
    rows=[]
    for tag,g in [("all",z),("event",z[z["first"]]),("episode",z[z.episode])]:
        for (sign,k),v in g.groupby(["sign","asset"]):
            rows.append(dict(which=tag,sign=sign,asset=k,n=len(v),years=v.q.dt.year.nunique(),past=v.past.mean(),
                current=v.concurrent.mean(),following=v.future.mean(),excess=v.delta.mean(),above=(v.delta>0).sum(),
                complete_year=v.year.count(),next_year=v.year.mean()))
    out(pd.DataFrame(rows),"r769/summary.csv")
    s=pd.DataFrame(pairs)
    out(s,"r770/controls.csv")
    rows=[]
    for (method,k,sign),a in s.groupby(["rule","asset","sign"]):
        g=a.dropna(subset=["diff"])
        for name,w in [("all",g),("episode",g[g.episode])]:
            z=w["diff"]
            rows.append(dict(rule=method,k=k,sign=sign,sample=name,n=len(w),better=(z>0).sum(),
                avg=z.mean(),median=z.median(),trim=z.drop(z.nlargest(2).index).mean(),
                ex_n=w.ex.sum(),ex=w.loc[w.ex,"diff"].mean(),median_controls=w.n.median()))
    out(pd.DataFrame(rows),"r770/summary.csv")
if __name__=="__main__":analysis(*calendar())
