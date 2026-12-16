"""ECB-SPF-FIXINGS 1.0. Never count exchange-rate moves during survey collection as forecast returns."""
from eurofx1510 import pd,np,out,rates,main,nonoverlap,store,ridge
keys=["asset","h","clock","delay"]
def inputs():
    d=pd.read_csv("r1523/timing.csv",parse_dates=["start_date","end_date","publication_date"])
    a=pd.read_csv("r1524/revisions.csv").query("tenor==1")
    saved=a.pivot(index=["period","year"],columns="axis",values=["old","fixed","within"])
    saved.columns=[k+"_"+n for k,n in saved.columns]
    z=d.rename(columns={"delay":"wait"}).merge(saved.reset_index(),on="period",validate="one_to_one")
    z["distance"]=8-pd.PeriodIndex(z.period,freq="Q").quarter
    return z
def windows():
    x=inputs()
    p=pd.read_csv("r1500/policy.csv",parse_dates=["decision"])
    fx=rates()
    arrivals=[];rows=[]
    for symbol,v in fx.items():
        days=v.index;levels=v.to_numpy()
        def vol(i,j):
            value=np.sqrt(np.mean(np.diff(levels[i:j+1])**2))
            assert value>0
            return np.log(value)
        for r in x.itertuples():
            t=r.publication_date
            i=days.searchsorted(t,side="right")
            c=days.searchsorted(r.end_date,side="right")-1
            b=days.searchsorted(t,side="left")-1
            assert 0<c<b<i<len(days) and days[b]<t<days[i]
            meta=dict(asset=symbol,period=r.period,year=r.year,day=t,deadline=r.end_date,last=days[c],before=days[b],available=days[i],
                    wait=r.wait,waiting_move=levels[b]-levels[c],arrival=levels[i]-levels[b],distance=r.distance)
            for code in ["RGDP","HICP"]:
                for field in ["old","fixed","within"]:meta[field+"_"+code]=getattr(r,field+"_"+code)
            past=p[p.decision<=t]
            if not len(past) or t>p.decision.max():
                arrivals.append(dict(**meta,status="no_policy"));continue
            arrivals.append(dict(**meta,status="ok"))
            for clock,j in [("fast",i),("slow",days.searchsorted(days[i]-pd.Timedelta(days=3),side="left")-1)]:
                if j<=c:continue
                info=dict(**meta,clock=clock,control=days[j],since=levels[j]-levels[c],rate=past.rate.iloc[-1],
                           change93=past[past.decision>t-pd.Timedelta(days=93)].net.sum())
                for h in [5,21,63]:
                    info["r"+str(h)]=levels[j]-levels[j-h]
                    info["v"+str(h)]=vol(j-h,j)
                for delay in [0,1]:
                    start=i+delay
                    for h in main:
                        end=start+h
                        if end>=len(days):continue
                        mature=days[end]+pd.Timedelta(days=3)
                        if mature>=pd.Timestamp("2026-12-16"):continue
                        rows.append(dict(**info,delay=delay,h=h,origin=days[start],end=days[end],mature=mature,
                            target=levels[end]-levels[start],vol=vol(start,end) if h>=5 else np.nan))
    a=pd.DataFrame(arrivals);d=pd.DataFrame(rows)
    out(a,"r1535/arrival.csv")
    out(d.groupby(keys).agg(n=("day","size"),first=("origin","min"),last=("origin","max")).reset_index(),"r1536/support.csv")
    v=d.pivot(index=["clock","delay","h","period"],columns="asset",values="target")
    assert v.notna().all().all() and (v.EURUSD-v.EURGBP-v.GBPUSD).abs().max()<1e-8
    return d
def fit(g,label):
    a=g.sort_values("origin")
    n=np.searchsorted(a.mature.values,a.origin.values,side="left")
    assert a.mature.is_monotonic_increasing and a.origin.is_unique
    ix=np.flatnonzero(n>=24)
    basic=["r21","v21","old_RGDP","old_HICP","distance"]
    more=basic+["r5","v5","r63","v63","wait","since","rate","change93"]
    added=[label+"_RGDP",label+"_HICP"]
    z=a.iloc[ix][keys+["period","year","origin","end","mature","day"]].copy()
    z["last"]=a.mature.iloc[n[ix]-1].array
    z["n_train"]=n[ix];z["version"]=label
    z["side"]=np.sign(a[added[0]].to_numpy()[ix]);z["second"]=np.sign(a[added[1]].to_numpy()[ix])
    assert (z["last"]<z.origin).all()
    z["separate"]=nonoverlap(z)
    for field in ["target","vol"]:
        if field=="vol" and a.h.iloc[0]==1:continue
        v=z.copy()
        y=a[field].to_numpy()
        v["truth"]=y[ix];v["measure"]=field
        v["U"]=[y[:n[i]].mean() for i in ix]
        v["hold"]=a.v21.to_numpy()[ix] if field=="vol" else 0.
        for k,cols in [("S",basic),("C",more),("Sx",basic+added),("Cx",more+added)]:
            x=a[cols].to_numpy(float)
            assert np.isfinite(x).all()
            v[k]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix]
        yield v
def run():
    x=windows()
    p=pd.concat([f for _,g in x.groupby(keys) for label in ["fixed","within"] for f in fit(g,label)],ignore_index=True)
    store(p,"r1537/paths.csv.gz")
    print(len(p))
if __name__=="__main__":run()
