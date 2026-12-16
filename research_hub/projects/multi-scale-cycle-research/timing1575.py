"""ECB-SPF-POLICY-FX 1.0. Forecast paths and disjoint intervals from the same public information."""
from spf1537 import pd,np,out,nonoverlap,keys,main,rates,store,ridge
from spf1540 import assess
from pathlib import Path
import hashlib
def windows():
    arrival=pd.read_csv("r1535/arrival.csv",parse_dates=["day","deadline","last","available"])
    z=pd.read_csv("r1562/views.csv").query("instrument=='MRO'")
    x=z.pivot(index="period",columns="h",values=["agg","median"])
    p=pd.read_csv("r1563/changes.csv",parse_dates=["decision"]).query("instrument=='MRO'")
    rows=[];audit=[]
    for asset,s in rates().items():
        days=s.index;values=s.to_numpy()
        def vol(i,j):return np.log(np.sqrt(np.mean(np.diff(values[i:j+1])**2)))
        a=arrival[(arrival.asset==asset)&arrival.period.isin(x.index)]
        assert len(a)==91
        for r in a.itertuples():
            t=r.day
            i=days.get_loc(r.available)
            c=days.get_loc(r.last)
            assert days[i-1]<=t<days[i]
            past=p[p.decision<=t]
            rate=past.level.iloc[-1]
            factors=dict(period=r.period,year=r.year,day=t,rate=rate,wait=r.wait)
            for h,key in [(93,"short"),(365,"long")]:
                factors[key]=past[past.decision>t-pd.Timedelta(days=h)].delta.sum()
            for k in ["agg","median"]:
                first=x.loc[r.period,(k,1)]
                factors[k+"_front"]=first-rate
                factors[k+"_slope"]=x.loc[r.period,(k,3)]-first
            for k in ["RGDP","HICP"]:
                factors["new_"+k]=getattr(r,"old_"+k)+getattr(r,"fixed_"+k)
                factors["within_"+k]=getattr(r,"within_"+k)
            for clock,j in [("fast",i),("slow",days.searchsorted(days[i]-pd.Timedelta(days=3))-1)]:
                audit.append(dict(asset=asset,clock=clock,**factors,available=days[i],control=days[j],cut=r.last,ok=j>c))
                if j<=c:continue
                extra=dict(since=values[j]-values[c])
                for h in [5,21,63]:
                    extra["r"+str(h)]=values[j]-values[j-h]
                    extra["v"+str(h)]=vol(j-h,j)
                for delay in [0,1]:
                    start=i+delay
                    for prev,h in zip([0]+main[:-1],main):
                        end=start+h
                        assert end<len(days)
                        mature=days[end]+pd.Timedelta(days=3)
                        assert mature<pd.Timestamp("2026-12-16")
                        rows.append(dict(asset=asset,clock=clock,delay=delay,**factors,**extra,h=h,
                            origin=days[start],end=days[end],mature=mature,target=values[end]-values[start],
                            segment=values[end]-values[start+prev],vol=vol(start,end) if h>1 else np.nan))
    out(pd.DataFrame(audit).query("asset=='EURUSD'"),"r1570/dates.csv")
    a=pd.DataFrame(rows)
    g=a.groupby(["period","clock","asset","delay"])
    assert np.allclose(g.segment.sum(),g.target.last())
    out(a.groupby(keys).agg(first=("origin","min"),last=("origin","max"),n=("origin","size")).reset_index(),"r1571/support.csv")
    return a
def fit(g,label):
    a=g.sort_values("origin")
    n=np.searchsorted(a.mature.values,a.origin.values,side="left")
    assert a.mature.is_monotonic_increasing and a.origin.is_unique
    ix=np.flatnonzero(n>=24)
    basic=["r21","v21","rate","short"]
    more=basic+["r5","v5","r63","v63","wait","since","long","new_RGDP","new_HICP","within_RGDP","within_HICP"]
    added=[label+"_front",label+"_slope"]
    z=a.iloc[ix][keys+["period","year","origin","end","mature","day"]].copy()
    z["last"]=a.mature.iloc[n[ix]-1].array
    z["n_train"]=n[ix];z["version"]=label
    z["side"]=np.sign(a[added[0]].to_numpy()[ix]);z["second"]=np.sign(a[added[1]].to_numpy()[ix])
    assert (z["last"]<z.origin).all()
    z["separate"]=nonoverlap(z)
    for field in ["target","vol","segment"]:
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
    for n in range(1570,1576):Path("r"+str(n)).mkdir(exist_ok=True)
    d=windows()
    a=pd.concat([v for _,g in d.groupby(keys) for label in ["agg","median"] for v in fit(g,label)],ignore_index=True)
    a["shared"]=a.groupby(["asset","clock","version","delay","measure","period"]).h.transform("size").eq(np.where(a.measure=="vol",5,6))
    cache=Path(".local/policy1572/paths.csv.gz")
    store(a,cache)
    out(pd.DataFrame([dict(n=len(a),file=cache.name,sha256=hashlib.sha256(cache.read_bytes()).hexdigest())]),"r1572/check.csv")
    primary=a[(a.clock=="slow")&(a.version=="agg")&a.delay.eq(0)]
    store(primary,"r1572/primary.csv.gz")
    rows=[]
    cols=keys+["measure","version"]
    for name,g in a.groupby(cols):
        rows.append(dict(zip(cols,name),shared=g.shared.sum(),**assess(g.sort_values("origin"))))
    v=pd.DataFrame(rows)
    out(v,"r1573/metrics.csv")
    w=v[(v.clock=="slow")&(v.version=="agg")&v.delay.eq(0)]
    out(w[["asset","measure","h","n","independent","shared","C_gain","C_shared","C_gain_abs","C_trim","S_gain"]],"r1574/periods.csv")
    scores=[]
    for (k,t,h),g in v[v.measure!="segment"].groupby(["asset","measure","h"]):
        assert len(g)==8
        z=g[(g.version=="agg")&(g.clock=="slow")&g.delay.eq(0)].iloc[0]
        ok=g.pass_screen.all()
        scores.append(dict(id=f"MRO-FX-{k}-{t}-{h}",asset=k,h=h,measure=t,n=z.n,independent=z.independent,skill=z.C_gain,
            simple=z.S_gain,shared=z.C_shared,passed=g.pass_screen.sum(),pass_screen=ok,
            outcome="BLOCKED" if not g.support.all() else "EXPLORATORY" if ok else "REJECTED"))
    s=pd.DataFrame(scores);out(s,"r1575/scores.csv")
    print(s.outcome.value_counts(),s.passed.sum())
if __name__=="__main__":run()
