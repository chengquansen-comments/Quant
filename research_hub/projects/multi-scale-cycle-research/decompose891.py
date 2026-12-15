"""FOUNDRY-MACRO 1.1. Separate carry and news strictly before each IP first print."""
from screen import series,pd,np
from turn422 import out,rolling,metrics,corr
def day(d,tz):return pd.Timestamp(d).tz_localize(tz).tz_convert("UTC")
def records():
    f=pd.read_csv("r884/lead.csv").query("ahead").copy()
    sales=pd.read_csv("r883/revenue.csv",index_col="origin")
    raw=series("HH2027__IPG3344S")
    raw["economic"]=raw.dt.dt.to_period("M")
    raw["version"]=pd.to_datetime(raw.vintage_start)
    raw["safe"]=(raw.version+pd.Timedelta(days=2)).dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    assert raw.groupby(["economic","version"]).value.nunique().max()==1
    g=raw.sort_values("version").drop_duplicates(["economic","version"])
    rows=[]
    for v in f.itertuples():
        e=pd.Period(v.month)
        t=day(v.available,"Asia/Taipei")
        actual=day(v.first,"America/New_York")
        assert t<actual
        old=g[(g.safe<t)&(g.economic>=e-13)].drop_duplicates("economic",keep="last").set_index("economic")
        new=g[(g.version<=pd.Timestamp(v.first))&(g.economic>=e-13)].drop_duplicates("economic",keep="last").set_index("economic")
        current=dict(month=e,origin=t,first=actual,mature=day(pd.Timestamp(v.first)+pd.Timedelta(days=2),"America/New_York"),
              gap=v.days,dual=v.dual,signal=v.revenue,low=sales.at[v.t,"lower"],high=sales.at[v.t,"upper"],status="unavailable")
        if not set(pd.period_range(e-13,e-1,freq="M")).issubset(old.index):
            rows.append(current);continue
        assert old.index.max()<e and old.safe.max()<t and new.index.max()==e
        def change(a,i,j):return 100*np.log(a.at[e-i,"value"]/a.at[e-j,"value"])
        previous=change(old,1,13)
        leave=change(old,12,13)
        known=change(old,1,12)
        revision=change(new,1,12)-known
        news=change(new,0,1)
        yoy=change(new,0,12)
        impulse=yoy-previous
        assert abs(known+revision+news-yoy)<1e-9 and abs(impulse-(news-leave+revision))<1e-9
        assert abs(yoy-v.sector)<1.e-7
        current.update(status="ok",latest=old.safe.max(),carry=known,prior=previous,exit=leave,revision=revision,new=1.*news,
           actual=yoy,residual=yoy-known,shift=impulse,lag=change(old,1,2),recent=change(old,1,4)/3,
           sine=np.sin(e.month*np.pi/6),cosine=np.cos(e.month*np.pi/6))
        rows.append(current)
    z=pd.DataFrame(rows)
    out(z,"r888/terms.csv")
    return z[z.status=="ok"]
def properties(d):
    rows=[]
    for k in ["carry","actual","new","residual","revision","shift"]:
        g=d[["signal",k]].dropna()
        v=d[["signal",k,"prior","lag","recent"]].dropna()
        rows.append(dict(k=k,n=len(g),rank=corr(g,0),conditional=corr(v,1),same=(g.signal*g[k]>0).sum()))
    out(pd.DataFrame(rows),"r888/links.csv")
    parts=[]
    for sample,a in [("all",d),("dual",d[d.dual]),("short",d[d.gap<=3]),("long",d[d.gap>3]),
                       ("normal",d[~d.month.dt.year.isin([2020,2021])])]:
        parts.append(dict(group=sample,n=len(a),raw=corr(a[["signal","actual"]],0),
                      current=corr(a[["signal","new"]],0),known=corr(a[["signal","carry"]],0),
                      residual=corr(a[["signal","residual"]],0),
                      lower=corr(a[["low","residual"]],0),upper=corr(a[["high","residual"]],0)))
    out(pd.DataFrame(parts),"r891/bounds.csv")
    rows=[]
    for sign in [-1,1]:
        w=d[d.lag*sign>0]
        v=d[d.prior*sign>0]
        full=d["shift"]
        u=d[full*sign>0]
        rows.append(dict(sign=sign,month_base=len(w),month_turn=(w.new*sign<0).sum(),year_base=len(v),year_turn=(v.actual*sign<0).sum(),
             direction=len(u),new_opposite=(u.new*sign<0).sum(),
             revision_flips=((u.new-u.exit)*sign<0).sum(),exit_flips=((u.new+u.revision)*sign<0).sum()))
    out(pd.DataFrame(rows),"r889/turns.csv")
def evaluate(d):
    rows=[];forecasts=[]
    for k in ["new","residual"]:
        a=d.set_index("origin").assign(y=d[k].to_numpy())
        z=rolling(a,["lag","prior"],["lag","prior","recent","sine","cosine"],["signal"],36,False)
        assert (z["last"]<z.origin).all()
        z["flat"]=0.
        z["unchanged"]=a.exit.loc[z.origin].values
        z["mean3"]=a.recent.loc[z.origin].values
        z["series"]=k
        if k=="new":
            # Only when predicting the remainder do these correspond to a full-year forecast.
            z["unchanged"]=np.nan
        for p in [1,2]:
            g=metrics(z,p)
            r=dict(target=k,loss=p,n=len(z),status="BLOCKED",**g)
            for b in ["flat","unchanged","mean3"]:r[b]=abs(z.y-z[b]).pow(p).mean()
            rows.append(r)
        forecasts.append(z)
    out(pd.DataFrame(rows),"r890/diagnostic.csv")
    out(pd.concat(forecasts,ignore_index=True),"r890/predictions.csv")
if __name__=="__main__":
    d=records()
    properties(d)
    evaluate(d)
