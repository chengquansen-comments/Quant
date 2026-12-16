"""EA-PIPELINE 1.0. Forecast only a flash number that has not been made public yet."""
from production1787 import pd,np,out,Path,consumer,day
from news1667 import releases,store
from predict956 import nonoverlap
from eurofx1510 import rates,ridge
keys=["h","delay","energy"]
def assemble():
    i,p,m,c,_,end=releases(corrected=True,save=False)
    credit=c.dropna(subset=["day"])
    pp=pd.read_csv("r1785/ppi.csv",parse_dates=["day"])
    q=pd.read_csv("r1696/long.csv",parse_dates=["day"]).pivot(index="day",columns="axis",values="current")
    a=consumer()
    final=a[a.release=="FIN"].set_index("period")
    flash=a[a.release=="FLS"].set_index("period")
    oil=pd.read_csv("r1611/states.csv",parse_dates=["day","start","end"]).query("span==4").copy()
    fx=rates().EURUSD
    oil["eur"]=oil.signal.to_numpy()-fx.asof(pd.DatetimeIndex(oil.end)).to_numpy()+fx.asof(pd.DatetimeIndex(oil.start)).to_numpy()
    exceptions=["2026-01","2026-02"]
    rows=[]
    for r in pp.itertuples():
        t=r.day
        if t<pd.Timestamp("2007-07-01") or t>end or pd.Timestamp("2014-01-01")<=t<=pd.Timestamp("2014-04-30"):continue
        public=a[a.day<=t].iloc[-1]
        for delay in [0,1]:
            u=t-delay*day
            l=a[a.day<=u].iloc[-1]
            if l.period in exceptions and l.release=="FLS":continue
            b=pd.Period(l.period,freq="M")
            price0=final.loc[str(b-3)]
            assert price0.day<=u and l.day<=u
            g=i[i.day<=u].iloc[-1];money=q[q.index<=u].iloc[-1]
            decision=m[m.index<=u];bank=credit[credit.day<=u].iloc[-1]
            info=dict(origin=t,delay=delay,reference=l.period,known=l.day,level=l.value,main=public.value,lag=(t-l.day).days,
                pending=int(l.release=="FLS"),trend=round(l.value-price0.value,5),previous=r.previous,news=r.rate,
                iq=g.value,im=g.rate,M1=money.M1,M3=money.M3,policy=decision.rate.iloc[-1],
                net=decision.net[decision.index>u-93*day].sum(),supply=bank.bank,demand=bank.demand)
            if t>=pd.Timestamp("2012-07-01"):
                x=oil[oil.day<u].iloc[-1];y=oil[oil.day<u-pd.DateOffset(years=1)].iloc[-1]
                info.update(tenor=x.eur-y.eur,oil_date=x.day,old_date=y.day)
            for h in [0,1,3,6,12]:
                target=t.to_period("M")+h
                if str(target) not in flash.index or str(target) in exceptions:continue
                dest=flash.loc[str(target)]
                assert dest.day>t and (h==0 or target.start_time>t)
                lag=24 if h==12 else 12
                if str(b-lag) not in final.index:continue
                base_date=max(final.loc[str(b-lag),"day"],final.loc[str(target-lag),"day"])
                assert base_date<=u
                inverse=round(final.loc[str(b-lag),"value"]-final.loc[str(target-lag),"value"],5)
                rows.append(dict(info,h=h,month=str(target),year=target.year,mature=dest.day,actual=dest.value,
                      truth=dest.value-l.value,base_date=base_date,comparison_lag=lag,distance=target.ordinal-b.ordinal,inverse=inverse))
    d=pd.DataFrame(rows)
    out(d.groupby(["h","delay"]).agg(n=("month","size"),first=("origin","min"),last=("origin","max"),known_flash=("pending","sum"),
                 age=("lag","median")).reset_index(),"r1788/origins.csv")
    store(d,"r1789/labels.csv.gz")
    return d
def predict(g,energy):
    a=g.sort_values("origin")
    if energy:a=a.dropna(subset=["tenor"])
    assert a.mature.is_monotonic_increasing and a.origin.is_unique
    n=np.searchsorted(a.mature.values,a.origin.values,side="left")
    ix=np.flatnonzero(n>=36)
    z=a.iloc[ix].copy()
    z["energy"]=energy;z["n_train"]=n[ix];z["last"]=a.mature.iloc[n[ix]-1].array
    assert (z["last"]<z.origin).all()
    s=["level","trend","pending","distance","previous"]+(["tenor"] if energy else [])
    c=s+["iq","im","M1","M3","policy","net","supply","demand"]
    y=a.truth.to_numpy()
    z["zero"]=0.;z["U"]=[y[:n[i]].mean() for i in ix]
    for k,cols in [("S",s),("C",c),("Sx",s+["news"]),("Cx",c+["news"])]:
        x=a[cols].to_numpy(float)
        assert np.isfinite(x).all()
        z[k]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix]
    for k in ["truth","U","zero","inverse","S","C","Sx","Cx"]:z[k]+=z.level-z.main
    assert np.allclose(z.truth,z.actual-z.main)
    return z
def assess(g):
    a=g.reset_index(drop=True)
    sep=nonoverlap(a.assign(end=a.mature+day))
    n=min(a.news.gt(0).sum(),a.news.lt(0).sum());year=a.year
    ok=len(a)>=80 and year.nunique()>=8 and sep.sum()>=20 and n>=15
    info=dict(n=len(a),least=n,independent=sep.sum(),support=ok)
    i,j=np.where(a.mature.values[:,None]<a.origin.values[None,:])
    for power,label in [(1,"mae"),(2,"mse")]:
        loss=a[["zero","U","inverse","S","Sx","C","Cx"]].sub(a.truth,axis=0).abs()**power
        avg=loss.mean()
        info.update({label+"_"+k:v for k,v in avg.items()})
        for k in ["S","C"]:
            v=(loss[k]-loss[k+"x"]).to_numpy()
            pick=np.argmax(v[i]+v[j])
            def gain(mask):return v[mask].sum()/loss.loc[mask,k].sum()
            stats=dict(full=gain(year.notna()),sep=gain(sep),trim=gain(~np.isin(np.arange(len(a)),[i[pick],j[pick]])),
              delete=min(gain(year!=t) for t in year.unique()),covid=gain(~year.between(2020,2021)),energy=gain(~year.between(2022,2023)))
            ok &= min(stats.values())>0 and (power==1 or stats["full"]>=.01) and avg[k+"x"]<avg.iloc[:3].min()
            info.update({label+"_"+k+"_"+name:a for name,a in stats.items()})
    return dict(**info,pass_screen=bool(ok))
def run():
    for n in range(1788,1794):Path("r"+str(n)).mkdir(exist_ok=True)
    a=assemble()
    x=pd.concat([predict(g,e) for _,g in a.groupby(["h","delay"]) for e in (0,1)],ignore_index=True)
    store(x,"r1790/forecasts.csv.gz")
    v=pd.DataFrame([dict(zip(keys,k),**assess(g)) for k,g in x.groupby(keys)])
    out(v,"r1791/metrics.csv")
    common=x.groupby(["h","origin"]).energy.transform("size").eq(4)
    u=pd.DataFrame([dict(zip(keys,k),**assess(g)) for k,g in x[common].groupby(keys)])
    out(u,"r1792/common.csv")
    items=[]
    for h,g in v.groupby("h"):
        r=g.query("delay==0 & energy==0").iloc[0]
        assert len(g)==4
        items.append(dict(id="EA-PPI-HICP-"+str(h),asset="HICP",h=h,n=r.n,independent=r.independent,skill=r.mse_C_full,simple=r.mse_S_full,
                          pass_screen=h!=12 and g.pass_screen.all(),outcome="BLOCKED" if h==12 or not g.support.all() else "EXPLORATORY" if g.pass_screen.all() else "REJECTED"))
    out(pd.DataFrame(items),"r1793/scores.csv")
    print(v.query("delay==0")[["h","energy","n","independent","mse_C_full","mse_S_full","mae_C_full","mse_Cx","mse_zero","pass_screen"]].round(4).to_string(index=False))
if __name__=="__main__":run()
