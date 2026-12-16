"""ECB-BLS-FX 1.0. Official reference closes, no trading or intra-day claims."""
from fx1216 import rates,np,pd,out,main
from turn422 import ridge
from predict956 import nonoverlap
from reprice1293 import store
from effects959 import indices,variables
keys=["asset","clock","h","delay"]
def windows():
    x=rates()
    a=pd.read_csv("r1500/windows.csv",parse_dates=["origin","quote"]).query("h==1")
    f=pd.read_csv("r1499/information.csv")
    a=a.merge(f,on="period",validate="many_to_one")
    rows=[];arrivals=[]
    for k in x:
        v=x[k].to_numpy();t=x.index
        def risk(i,j):
            r=np.sqrt(np.square(np.diff(v[i:j+1])).mean())
            assert r>0
            return np.log(r)
        for e in a.itertuples():
            i=t.searchsorted(e.origin,side="right")
            c=t.get_loc(e.quote)
            assert c>=63 and t[c]<e.origin-pd.Timedelta(days=3) and t[i]>e.origin
            common=dict(asset=k,period=e.period,clock=e.clock,known=e.origin,control=t[c],rate=e.rate,prior=e.change93,
                   standards=e.supplyB3,demand=e.demandB3,prev_s=e.supply_last,prev_d=e.demand_last,
                   forecast_s=e.supplyF3,forecast_d=e.demandF3,r21=v[c]-v[c-21],r63=v[c]-v[c-63],v21=risk(c-21,c),v63=risk(c-63,c))
            arrivals.append(dict(**common,origin=t[i],reaction=v[i]-v[c]))
            for delay in [0,1]:
                start=i+delay
                for h in main:
                    j=start+h
                    if j>=len(t):continue
                    mature=t[j]+pd.Timedelta(days=3)
                    if mature>=pd.Timestamp("2026-12-16"):continue
                    rows.append(dict(**common,delay=delay,h=h,origin=t[start],end=t[j],mature=mature,
                           target=v[j]-v[start],vol=risk(start,j) if h>=5 else np.nan))
    out(pd.DataFrame(arrivals),"r1505/arrival.csv")
    d=pd.DataFrame(rows)
    triangle=d.pivot(index=["clock","period","delay","h"],columns="asset",values="target")
    assert triangle.notna().all().all() and (triangle.EURUSD-triangle.EURGBP-triangle.GBPUSD).abs().max()<1.e-8
    out(d.groupby(keys).agg(n=("period","size"),start=("origin","min"),end=("end","max")).reset_index(),"r1505/calendar.csv")
    return d
def fit(d):
    s=["prev_s","prev_d","standards","demand","r21","v21"]
    c=s+["r63","v63","rate","prior"];extra=["forecast_s","forecast_d"]
    a=d.dropna(subset=c+extra).sort_values("origin")
    assert a.mature.is_monotonic_increasing and a.origin.is_unique
    n=np.searchsorted(a.mature.values,a.origin.values,side="left")
    i=np.flatnonzero(n>=24)
    q=a.iloc[i][keys+["period","origin","end","mature","known"]+extra].copy()
    q["last"]=a.mature.iloc[n[i]-1].array;q["n_train"]=n[i]
    assert (q["last"]<q.origin).all()
    q["side"]=np.sign(q.forecast_s)
    q["separate"]=nonoverlap(q)
    for label in ["target","vol"]:
        if label=="vol" and a.h.iloc[0]<5:continue
        z=q.copy();z["measure"]=label
        y=a[label].to_numpy();z["truth"]=y[i]
        z["U"]=[y[:n[j]].mean() for j in i]
        z["hold"]=a.v21.to_numpy()[i] if label=="vol" else 0.
        for name,cols in [("S",s),("C",c),("Sx",s+extra),("Cx",c+extra)]:
            x=a[cols].to_numpy()
            z[name]=[ridge(x[:n[j]],y[:n[j]],x[j]) for j in i]
        yield z
def run():
    a=windows()
    d=pd.concat([u for _,g in a.groupby(keys) for u in fit(g)],ignore_index=True)
    store(d,"r1506/paths.csv.gz")
    rows=[];comparisons=[];dates=[];traces=[]
    primary=d[d.delay==0]
    late=d[d.delay==1]
    for (k,clock,m),g in primary.groupby(["asset","clock","measure"]):
        shared=set.intersection(*(set(g[g.h==h].period) for h in main[int(m=="vol"):]))
        for h,v in g.groupby("h"):
            delay=late[(late.asset==k)&(late.clock==clock)&(late.measure==m)&(late.h==h)]
            z=indices(v,delay)
            least=min(min(v[f].gt(0).sum(),v[f].lt(0).sum()) for f in ["forecast_s","forecast_d"])
            enough=z["outcome"]!="BLOCKED" and least>=12 and z["years"]>=10
            info=dict(asset=k,clock=clock,h=h,measure=m)
            q=v[v.period.isin(shared)]
            errors=(q[variables].sub(q.truth,axis=0)**2).mean()
            joint=dict(**info,n=len(q),independent=nonoverlap(q).sum(),S_gain=1-errors.Sx/errors.S,C_gain=1-errors.Cx/errors.C)
            dates.append(joint)
            debt=(v.origin.dt.year>2012)|(v.mature.dt.year<2010)
            loss=v[variables].sub(v.truth,axis=0).pow(2)
            delta=loss.C-loss.Cx
            best=delta.idxmax()
            traces.append(dict(**info,largest=v.at[best,"period"],effect=delta.loc[best],net=delta.sum()))
            wins=z["pass_screen"] and min(joint["S_gain"],joint["C_gain"])>0
            for b in ["S","C"]:
                z[b+"_debt"]=1-loss.loc[debt,b+"x"].sum()/loss.loc[debt,b].sum()
                wins &= z[b+"_debt"]>0
            z.update(pass_screen=enough and wins,outcome="BLOCKED" if not enough else "EXPLORATORY" if wins else "REJECTED")
            rows.append(dict(**info,least=least,**z))
    s=pd.DataFrame(rows)
    out(s,"r1507/metrics.csv");out(pd.DataFrame(dates),"r1507/shared.csv")
    for (k,h),g in primary[primary.measure.eq("target")].groupby(["asset","h"]):
        p=g[g.clock.eq("known")].merge(g[g.clock.eq("conservative")],on="period",suffixes=("_day","_quarter"),validate="one_to_one")
        comparisons.append(dict(asset=k,h=h,n=len(p),wait=(p.origin_quarter-p.origin_day).dt.days.median(),
                   before_later=(p.end_day<=p.origin_quarter).sum(),opposed=(p.truth_day*p.truth_quarter<0).sum()))
    out(pd.DataFrame(comparisons),"r1508/comparison.csv")
    out(pd.DataFrame(traces),"r1509/largest.csv")
    result=[]
    for (k,h,m),g in s.groupby(["asset","h","measure"]):
        r=g[g.clock=="known"].iloc[0];later=g[g.clock=="conservative"].iloc[0]
        ok=g.pass_screen.all()
        result.append(dict(id=f"EU-FX-{k}-{h}-{m}",asset=k,h=h,measure=m,n=r.n,independent=r.independent,skill=r.C_gain,
              simple=r.S_gain,quarter=later.C_gain,quarter_n=later.n,pass_screen=ok,
              outcome="BLOCKED" if g.outcome.eq("BLOCKED").any() else "EXPLORATORY" if ok else "REJECTED"))
    report=pd.DataFrame(result)
    out(report,"r1510/scores.csv")
    print(len(d),report.outcome.value_counts())
if __name__=="__main__":run()
