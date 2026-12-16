"""HICP-BASE-NEWS 1.0. Carry the actual latest annual headline and isolate price base effects."""
from matrix1671 import features,pd,np,Path,ridge,out
from hicp1630 import json,root,read,hashlib
def monthly():
    rows=[]
    for new,k in [(False,"prc_hicp_fp.json"),(True,"prc_hicp_fpd.json")]:
        path=root/k
        assert hashlib.sha256(path.read_bytes()).hexdigest()==read("r1630/sources.json")[k]["sha256"]
        a=json.loads(path.read_bytes())
        cats={key:g["category"]["index"] for key,g in a["dimension"].items()}
        assert cats[a["id"][2]]["TOTAL" if new else "CP00"]==0
        start=np.ravel_multi_index((0,cats["unit"]["RCH_M"],0,cats["release"]["FIN"],0,0),a["size"])
        for t,n in cats["time"].items():
            if (t>="2026-01")!=new or str(n+start) not in a["value"]:continue
            rows.append(dict(period=t,rate=a["value"][str(n+start)],source=k))
    u=pd.read_csv("r1637/earlier.csv")
    v=pd.read_csv("r1631/published.csv")
    all_data=pd.concat([u[u.period<="2017-07"],v[v.period>"2017-07"]]).sort_values("day")
    all_data.day=pd.to_datetime(all_data.day)
    fin=all_data[all_data.release=="FIN"].set_index("period")
    w=pd.DataFrame(rows).join(fin[["day","value"]],on="period")
    assert w.period.tolist()==pd.period_range("2016-01","2026-10",freq="M").astype(str).tolist()
    assert w.day.is_monotonic_increasing
    out(w,"r1717/monthly.csv")
    return all_data,fin,w.set_index(pd.PeriodIndex(w.period,freq="M"))
def prices():
    a,fin,d=monthly()
    bad=set(pd.read_csv("r1631/published.csv").query("different or notice").period)
    source=pd.read_csv("r1672/forecasts.csv.gz",parse_dates=["origin","start","mature"]).query("target=='P' & h==1 & delay==0")
    rows=[]
    for r in source.itertuples():
        latest=a[a.day<=r.origin].iloc[-1]
        base=fin[fin.day<=r.origin].iloc[-1]
        t=r.start.to_period("M");s=pd.Period(latest.period,freq="M")
        actual=fin.loc[str(t)]
        assert r.mature==actual.day and abs(r.truth-actual.value+base.value)<1.e-8 and s<t
        obj=dict(source=r.source,origin=r.origin,target=str(t),mature=r.mature,anchor=latest.period,known=latest.day,
                 pending=latest.release=="FLS",last_full=base.name,annual=latest.value,full=base.value,
                 months=t.ordinal-s.ordinal,until_start=(r.start-r.origin).days,until_full=(r.mature-r.origin).days,
                 latest=latest.value-base.value,available=False)
        window=pd.period_range(s+1,t,freq="M")
        first=window[0]-36
        if first>=d.index.min():
            old=d.loc[window-12]
            other=[d.loc[window-n] for n in (12,24,36)]
            cap=max(u.day.max() for u in other)
            assert cap<=r.origin and d.loc[window].day.min()>r.origin
            log=lambda g:np.log1p(g.rate.to_numpy()/100).sum()
            exit_rate=log(old)
            estimate=np.mean([log(u) for u in other])
            def forecast(entry):
                return 100*((1+latest.value/100)*np.exp(entry-exit_rate)-1)-base.value
            actual_in=log(d.loc[window])
            touched={str(t) for t in list(window)+list(window-12)+list(window-24)+list(window-36)}|{latest.period,base.name}
            obj.update(available=True,feature_cap=cap,outgoing=100*exit_rate,seasonal_growth=100*estimate,
                  base_effect=100*(estimate-exit_rate),seasonal=forecast(estimate),uniform=forecast(len(window)*np.log1p(.02)/12),
                  realized_in=100*actual_in,residual=r.truth-forecast(actual_in),conflict=bool(touched&bad),
                  break2026=any(t>="2026-01" for t in touched))
        rows.append(obj)
    z=pd.DataFrame(rows)
    out(z.iloc[:,:14],"r1716/anchors.csv")
    z=z.merge(source.drop(columns=["target","latest"]),on=["origin","source","mature"],validate="one_to_one")
    out(z,"r1718/accounting.csv")
    return z
def stats(x):
    rows=[]
    for sample,g in [("history",x),("base",x[x.available]),("clean",x[x.available&~x.conflict.eq(True)&~x.break2026.eq(True)])]:
        for src,v in g.groupby("source"):
            cols=["zero","mean","carry","S","Sx","C","Cx","latest"]
            if sample!="history":cols+=["seasonal","uniform"]
            loss=v[cols].sub(v.truth,axis=0).abs()
            for k in cols:
                rows.append(dict(sample=sample,source=src,model=k,n=len(v),targets=v.mature.nunique(),pending=v.pending.sum(),
                       mse=(loss[k]**2).mean(),mae=loss[k].mean(),equal=(loss[k]**2).groupby(v.mature).mean().mean()))
    out(pd.DataFrame(rows),"r1719/loss.csv")
def ablate(z):
    a=pd.read_csv("r1672/labels.csv.gz",parse_dates=["origin","mature"]).query("target=='P' & h==1 & delay==0")
    results=[]
    for k,g in a.groupby("source"):
        g=g.sort_values("origin");n=np.searchsorted(g.mature.values,g.origin.values,side="left")
        ix=np.flatnonzero(n>=24)
        v=g.iloc[ix][["origin","source","provisional"]].copy()
        y=g.truth.to_numpy()
        for b,fields in [("S",features["P"]+features[k]),("C",sum(features.values(),[]))]:
            for extra in ["","x"]:
                for omit in ["","_blind"]:
                    cols=[f for f in fields if not omit or f not in ["pending","provisional"]]+(["news"] if extra else [])
                    matrix=g[cols].to_numpy(float)
                    v[b+extra+omit]=[ridge(matrix[:n[i]],y[:n[i]],matrix[i]) for i in ix]
        results.append(v)
    u=z.merge(pd.concat(results),on=["origin","source"],validate="one_to_one",suffixes=("","_replay"))
    for k in ["S","C","Sx","Cx","latest"]:
        col=k+"_replay" if k!="latest" else "provisional"
        assert np.allclose(u[k],u[col],atol=1.e-8,rtol=0)
    assert len(u)==len(z)
    out(u[["source","origin","S_blind","Sx_blind","C_blind","Cx_blind","provisional"]],"r1720/blind.csv")
    print(u.groupby("source").agg({"pending":["size","sum"],"available":"sum","residual":lambda r:r.abs().median()}))
if __name__=="__main__":
    for n in range(1716,1721):Path("r"+str(n)).mkdir(exist_ok=True)
    z=prices()
    stats(z);ablate(z)
