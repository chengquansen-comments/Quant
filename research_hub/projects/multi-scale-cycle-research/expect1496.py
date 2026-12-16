"""ECB-BLS-NEXT 1.0. Direct expectations and conditional regression forecasts on release quarters."""
from eur1490 import pd,np,out,catalog
from turn422 import ridge
def panel():
    a=pd.read_csv("r1489/panel.csv",parse_dates=["known"])
    a.index=pd.PeriodIndex(a.period,freq="Q")
    assert a.index.equals(pd.period_range("2003Q2","2026Q4",freq="Q"))
    r=pd.read_csv("r1487/values.csv").pivot(index="period",columns="field",values="quoted")
    r.index=pd.PeriodIndex(r.index,freq="Q")
    _,current=catalog()
    rows=[]
    for k,other in [("supply","demand"),("demand","supply")]:
        actual=a[k+"B3"];outlook=a[k+"F3"];oth=a[other+"B3"]
        d=pd.DataFrame(dict(hold=actual,forecast=outlook,y=actual.shift(-1),announced=a.known,next_day=a.known.shift(-1),
               prior=actual.shift(),last_forecast=outlook.shift(),other=oth,other_prior=oth.shift(),
               median=actual.rolling(4).median(),portal_forecast=current[k+"F3"].reindex(a.index),
               portal_actual=current[k+"B3"].reindex(a.index).shift(-1),
               quoted_actual=r[k+"B3"].shift(-2),quoted_forecast=r[k+"F3"].shift(-1)),index=a.index)
        d["axis"]=k;d["origin"]=d.index;d["mature"]=d.index+1
        d["known_date"]=d.announced.notna()&d.next_day.notna()
        d["status"]=np.select([d.y.isna(),d.mature>pd.Period("2026Q3")],["no_outcome","known_not_closed"],default="closed")
        rows.append(d.reset_index(drop=True))
    z=pd.concat(rows,ignore_index=True)
    out(z,"r1491/targets.csv")
    return z
def simple(z):
    rows=[];comparison=[]
    for k,g in z.groupby("axis"):
        for name,q in [("main",g[g.status=="closed"]),("dated",g[g.known_date]),("all_known",g.dropna(subset=["y"]))]:
            for f in ["forecast","hold","zero","median"]:
                x=q.dropna(subset=["median"]) if f=="median" else q
                p=np.zeros(len(x)) if f=="zero" else x[f].to_numpy()
                err=p-x.y.to_numpy()
                turn=x.hold*x.y<0;call=x.hold*p<0
                rows.append(dict(axis=k,sample=name,model=f,n=len(x),mae=abs(err).mean(),rmse=np.sqrt((err**2).mean()),
                    bias=err.mean(),same=int((np.sign(p)==np.sign(x.y.to_numpy())).sum()),
                    turns=turn.sum(),called=call.sum(),hits=(turn&call).sum(),false=(call&~turn).sum(),
                    zero=(x.y==0).sum(),predicted_zero=(p==0).sum()))
            for kind in ["portal","quoted"]:
                a=q.dropna(subset=[kind+"_forecast",kind+"_actual"])
                old=a.forecast-a.y;diff=a[kind+"_forecast"]-a[kind+"_actual"]
                comparison.append(dict(axis=k,sample=name,version=kind,n=len(a),
                    original_mae=old.abs().mean(),other_mae=diff.abs().mean(),
                    directional_rewrite=((np.sign(a.forecast)==np.sign(a.y))!=(np.sign(a[kind+"_forecast"])==np.sign(a[kind+"_actual"]))).sum(),
                    same_as_rounded=((np.sign(a.forecast)==np.sign(a.y))!=(np.sign(a[kind+"_forecast"].round())==np.sign(a[kind+"_actual"].round()))).sum()))
    out(pd.DataFrame(rows),"r1492/direct.csv")
    out(pd.DataFrame(comparison),"r1496/revisions.csv")
def predict(x):
    s=["hold","prior"];c=s+["other","other_prior","last_forecast"]
    d=x.dropna(subset=c+["forecast","y","median"]).sort_values("origin")
    n=np.searchsorted(d.mature.array.asi8,d.origin.array.asi8,side="left")
    ix=np.flatnonzero(n>=24)
    z=d.iloc[ix][["axis","origin","mature","known_date","y","hold","median","forecast","announced","next_day"]].copy()
    z["n_train"]=n[ix];z["last"]=d.mature.iloc[n[ix]-1].array
    assert (z["last"]<z.origin).all()
    y=d.y.to_numpy(float);err=y-d.forecast.to_numpy()
    z["U"]=[y[:n[i]].mean() for i in ix];z["zero"]=0.
    z["adjusted"]=z.forecast+[err[:n[i]].mean() for i in ix]
    for k,cols in [("S",s),("C",c),("Sx",s+["forecast"]),("Cx",c+["forecast"])]:
        a=d[cols].to_numpy(float)
        z[k]=[ridge(a[:n[i]],y[:n[i]],a[i]) for i in ix]
    return z
def evaluate(z):
    years=z.origin.dt.year;end=z.mature.dt.year
    independent=z.iloc[::2]
    least=min(int((z[field]*k>0).sum()) for field in ["y","forecast"] for k in [-1,1])
    support=len(z)>=60 and years.nunique()>=10 and least>=12 and len(independent)>=20
    baselines=["zero","hold","U","median","forecast","adjusted"]
    record=dict(n=len(z),quarters=z.origin.nunique(),years=years.nunique(),independent=len(independent),least=least,dated=z.known_date.sum())
    ok=True
    for p in [2,1]:
        err=z[baselines+["S","C","Sx","Cx"]].sub(z.y,axis=0).abs().pow(p)
        avg=err.mean()
        suffix="" if p==2 else "_abs"
        record.update({k+suffix:v for k,v in avg.items()})
        for b in ["S","C"]:
            gain=err[b]-err[b+"x"]
            def relative(mask):
                den=err.loc[mask,b].sum()
                return gain[mask].sum()/den if den else np.nan
            stats=dict(gain=relative(years.notna()),trim=relative(~gain.index.isin(gain.nlargest(2).index)),dated=relative(z.known_date),
                 crisis=relative((years>2009)|(end<2008)),clean=relative((years>2021)|(end<2020)),
                 omit=min(relative((years>yr)|(end<yr)) for yr in range(years.min(),end.max()+1)))
            ok &= (p==1 or stats["gain"]>=.01) and all(t>0 for t in stats.values()) and avg[b+"x"]<avg[baselines].min()
            record.update({b+"_"+k+suffix:u for k,u in stats.items()})
    return dict(**record,support=support,pass_screen=bool(support and ok),outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED")
def run():
    v=panel();simple(v)
    paths=[];rows=[];scores=[]
    for k,g in v[v.status=="closed"].groupby("axis"):
        x=predict(g);paths.append(x)
        r=evaluate(x)
        rows.append(dict(axis=k,**r))
        scores.append(dict(id="EU-LOAN-"+k,asset=k,n=r["n"],skill=r["C_gain"],simple=r["S_gain"],pass_screen=r["pass_screen"],outcome=r["outcome"]))
    out(pd.concat(paths,ignore_index=True),"r1493/paths.csv")
    out(pd.DataFrame(rows),"r1494/metrics.csv")
    out(pd.DataFrame(scores),"r1495/scores.csv")
    print(scores)
if __name__=="__main__":run()
