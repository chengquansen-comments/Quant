"""EA-CREDIT-GAP 1.0. Estimate same-month rates only while they are unannounced."""
from housing1776 import pd,np,out,Path,ridge,store,day
from predict956 import nonoverlap
from fx1216 import rates
from policy1752 import evidence
keys=["axis","delay"]
def samples():
    q=pd.read_csv("r1689/panel.csv",parse_dates=["day"]).query("axis in ['HH','NFC']")
    p=pd.read_csv("r1756/prices.csv",parse_dates=["day"])
    z=p.pivot(index=["period","day"],columns="axis",values="rate").reset_index()
    x=pd.read_csv("r1764/combined.csv",parse_dates=["day"])
    z=z.merge(x[["period","day","short","long"]],on=["period","day"],validate="one_to_one")
    z[["short","long"]]=(100*z[["short","long"]]).round()
    z=z.set_index("period")
    d=pd.read_csv("r1217/map.csv",parse_dates=["effective"]).set_index("effective")
    y=pd.read_csv("r1500/policy.csv",parse_dates=["decision"])
    i=pd.read_csv("r1652/production.csv",parse_dates=["day"])
    c=pd.read_csv("r1517/calendar.csv",parse_dates=["decision"]).dropna(subset=["decision"])
    c=c.merge(pd.read_csv("r1499/information.csv")[["period","supplyB3","demandB3"]],on="period")
    p=pd.concat([pd.read_csv("r1637/earlier.csv").query("period<='2017-07'"),pd.read_csv("r1631/published.csv").query("period>'2017-07'")]).query("release=='FIN'").copy()
    p.day=pd.to_datetime(p.day)
    base=100*d.level.reindex(pd.date_range("2015-01-01",evidence()),method="ffill")
    quote=rates().index
    rows=[];info=[]
    for r in q.itertuples():
        t=pd.Period(r.period,freq="M")
        current=z.loc[str(t)];prev=z.loc[str(t-1)];last=z.loc[str(t-2)]
        assert prev.day<r.day<current.day
        a=base[str(t)];b=base[str(t-1)]
        assert len(a)==t.days_in_month and len(b)==(t-1).days_in_month
        if r.axis=="NFC":
            info.append(dict(period=r.period,previous=prev.day,quantity=r.day,pricing=current.day,
                  days=(current.day-r.day).days,quote=quote[quote.searchsorted(r.day,side="right")],
                  quote_before=quote[quote.searchsorted(r.day,side="right")]<current.day))
        if pd.isna(r.old):continue
        for delay in (0,1):
            origin=r.day+delay*day
            if origin>=current.day:continue
            loan=c[c.decision<=origin].iloc[-1]
            ip=i[i.day<=origin].iloc[-1]
            price=p[p.day<=origin].iloc[-1]
            path=y[y.decision<=origin]
            for axis in (["firm"] if r.axis=="NFC" else ["home","short","long"]):
                if not np.isfinite([prev[axis],last[axis],current[axis]]).all():continue
                row=dict(period=r.period,axis=axis,delay=delay,origin=origin,reported=r.day,mature=current.day,
                    loan_date=loan.decision,ip_date=ip.day,price_date=price.day,policy_date=path.decision.iloc[-1],
                    last_rate=prev[axis],carry=prev[axis]-last[axis],zero=0.,avg=a.mean()-b.mean(),end=a.iloc[-1]-b.iloc[-1],
                    old=r.old,news=r.current_change,margin=prev.firm-prev.home,
                    net=100*path[path.decision>origin-93*day].net.sum(),episode=path.episode.iloc[-1],
                    supply=loan.supplyB3,demand=loan.demandB3,im=ip.rate,py=price.value,truth=current[axis]-prev[axis])
                row["mix"]=.5*(row["carry"]+row["avg"])
                rows.append(row)
    out(pd.DataFrame(info),"r1777/gap.csv")
    a=pd.DataFrame(rows)
    assert all((a[k]<=a.origin).all() for k in ["loan_date","ip_date","price_date","policy_date","reported"])
    assert (a.origin<a.mature).all() and a.notna().all().all()
    out(a.groupby(keys).agg(n=("origin","size"),first=("origin","min"),last=("origin","max")).reset_index(),"r1778/coverage.csv")
    store(a,"r1779/inputs.csv.gz")
    return a
def fit(g):
    a=g.sort_values("origin")
    assert a.mature.is_monotonic_increasing
    n=np.searchsorted(a.mature.values,a.origin.values,side="left")
    ix=np.flatnonzero(n>=24)
    v=a.iloc[ix].copy()
    v["n_train"]=n[ix];v["last"]=a.mature.iloc[n[ix]-1].array
    assert (v["last"]<v.origin).all()
    y=a.truth.to_numpy()
    v["U"]=[y[:n[i]].mean() for i in ix]
    s=["last_rate","carry","avg","end","old"]
    c=s+["margin","net","supply","demand","py","im"]
    for k,cols in [("S",s),("C",c),("Sx",s+["news"]),("Cx",c+["news"])]:
        x=a[cols].to_numpy(float)
        v[k]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix]
    return v
def score(g):
    v=g.reset_index(drop=True)
    sep=nonoverlap(v.assign(end=v.mature+day))
    least=min(v.news.gt(0).sum(),v.news.lt(0).sum())
    y=v.mature.dt.year
    ok=len(v)>=80 and y.nunique()>=8 and sep.sum()>=40 and least>=12
    info=dict(n=len(v),independent=sep.sum(),years=y.nunique(),least=least,support=ok)
    i,j=np.where(v.mature.values[:,None]<v.origin.values[None,:])
    for p,label in [(1,"mae"),(2,"mse")]:
        loss=v[["zero","carry","U","avg","end","mix","S","C","Sx","Cx"]].sub(v.truth,axis=0).abs()**p
        mean=loss.mean()
        info.update({label+"_"+k:a for k,a in mean.items()})
        for k in ("S","C"):
            diff=(loss[k]-loss[k+"x"]).to_numpy()
            peak=np.argmax(diff[i]+diff[j])
            def gain(mask):return diff[mask].sum()/loss.loc[mask,k].sum()
            estimates=dict(full=gain(y.notna()),sep=gain(sep),trim=gain(~np.isin(np.arange(len(v)),[i[peak],j[peak]])),
                     yr=min(gain(y!=i) for i in y.unique()),phase=min(gain(v.episode!=e) for e in v.episode.unique()),
                     covid=gain(~y.between(2020,2021)),energy=gain(~y.between(2022,2023)))
            info.update({label+"_"+k+"_"+name:a for name,a in estimates.items()})
            ok &= mean[k+"x"]<mean.iloc[:6].min() and (p==1 or estimates["full"]>=.01) and min(estimates.values())>0
    return dict(**info,pass_screen=bool(ok))
def run():
    for n in range(1777,1784):Path("r"+str(n)).mkdir(exist_ok=True)
    a=samples()
    z=pd.concat([fit(g) for _,g in a.groupby(keys)],ignore_index=True)
    store(z,"r1780/forecasts.csv.gz")
    d=pd.DataFrame([dict(zip(keys,k),**score(g)) for k,g in z.groupby(keys)])
    d["best"]=1-d.mse_Cx/d[["mse_zero","mse_U","mse_avg","mse_end","mse_mix","mse_carry"]].min(axis=1)
    out(d,"r1781/metrics.csv")
    z["residual"]=z.truth-z.avg
    z["squared"]=(z.truth-z.avg)**2
    z["gain"]=z.truth**2-z.squared
    out(z.groupby(keys+["episode"]).agg(n=("origin","size"),sum_gain=("gain","sum"),avg=("residual","mean"),mse=("squared","mean")).reset_index(),"r1782/phases.csv")
    items=[]
    for k,g in d.groupby("axis"):
        v=g[g.delay==0].iloc[0]
        items.append(dict(id=f"MIR-GAP-{k}",asset=k,n=v.n,independent=v.independent,skill=v.mse_C_full,
            simple=v.mse_S_full,best=v.best,pass_screen=g.pass_screen.all(),outcome="BLOCKED" if not g.support.all() else "EXPLORATORY" if g.pass_screen.all() else "REJECTED"))
    out(pd.DataFrame(items),"r1783/scores.csv")
    print(d[["axis","delay","n","least","mse_C_full","mse_S_full","mae_C_full","best","mse_zero","mse_avg","mse_mix","mse_Cx"]].round(4).to_string(index=False))
if __name__=="__main__":run()
