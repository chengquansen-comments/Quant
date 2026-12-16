"""ECB-SPF-DIRECT 1.0. Deliberately distinguish named quarterly targets and fixed quote horizons."""
from market1576 import pd,np,out,Path,hashlib
from eurofx1510 import rates,nonoverlap,ridge,main,store
keys=["measure","h","clock","delay"]
def windows():
    dates=pd.read_csv("r1523/timing.csv",parse_dates=["end_date","publication_date"])
    a=pd.read_csv("r1576/market.csv").query("symbol=='USD' & h>0").merge(dates,on="period")
    s=rates().EURUSD
    values=s.to_numpy();idx=s.index
    def price(arr):return 100*np.log(np.exp(arr/100).mean())
    cap=pd.Timestamp("2026-12-16")
    rows=[]
    for r in a.itertuples():
        i=idx.searchsorted(r.publication_date,side="right")
        b=idx.searchsorted(r.end_date,side="right")-1
        q=pd.Period(r.target,freq="Q")
        qend=q.end_time.normalize()
        avg=100*np.log(r.value);med=100*np.log(r.median)
        for delay in (0,1):
            m=i+delay
            assert idx[b]<=r.end_date<r.publication_date<idx[m]<q.start_time
            for clock,j in [("fast",m),("slow",idx.searchsorted(idx[i]-pd.Timedelta(days=3))-1)]:
                assert j>b
                info=dict(period=r.period,target=r.target,tenor=r.h,deadline=r.end_date,release=r.publication_date,
                    origin=idx[m],control=idx[j],clock=clock,delay=delay,wait=r.delay,since=values[j]-values[b],
                    old=avg-values[b],agg=avg-values[m],median=med-values[m],assumption=avg-values[j],
                    recent=price(values[j-20:j+1])-values[m])
                for k in (5,21,63):
                    spread=values[j-k:j+1]
                    info["r"+str(k)]=spread[-1]-spread[0]
                    info["v"+str(k)]=np.log(np.sqrt(np.mean(np.diff(spread)**2)))
                if qend+pd.Timedelta(days=7)<cap:
                    actual=values[idx.to_period("Q")==q]
                    assert len(actual)>=55
                    for key,y in [("avg",price(actual)),("end",actual[-1])]:
                        rows.append(dict(**info,h=r.h,measure=key,end=qend,mature=qend+pd.Timedelta(days=7),truth=y-values[m]))
                for h in {1:main[:4],2:[126],3:[252]}[r.h]:
                    n=m+h
                    if n>=len(idx) or idx[n]+pd.Timedelta(days=3)>=cap:continue
                    rows.append(dict(**info,h=h,measure="fixed",end=idx[n],mature=idx[n]+pd.Timedelta(days=3),truth=values[n]-values[m]))
    return pd.DataFrame(rows)
def forecast(g):
    a=g.sort_values("origin")
    assert a.origin.is_unique and a.mature.is_monotonic_increasing
    n=np.searchsorted(a.mature.values,a.origin.values,side="left")
    ix=np.flatnonzero(n>=24)
    z=a.iloc[ix].copy()
    z["n_train"]=n[ix];z["last"]=a.mature.iloc[n[ix]-1].array
    assert (z["last"]<z.origin).all()
    y=a.truth.to_numpy()
    z["hold"]=0.
    z["U"]=[y[:n[i]].mean() for i in ix]
    s=["r21","v21"];c=s+["r5","v5","r63","v63","since","wait"]
    for k,cols in [("S",s),("C",c),("Sx",s+["assumption"]),("Cx",c+["assumption"])]:
        x=a[cols].to_numpy(dtype=float)
        assert np.isfinite(x).all()
        z[k]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix]
    return z
def compare(z):
    z=z.reset_index(drop=True)
    y=z.origin.dt.year;e=z.end.dt.year
    sep=nonoverlap(z)
    least=min(z["agg"].gt(0).sum(),z["agg"].lt(0).sum())
    support=len(z)>=60 and y.nunique()>=10 and sep.sum()>=20 and least>=12
    i,j=np.where(z.end.values[:,None]<z.origin.values[None,:])
    bars=[]
    for k,refs in [("agg",["hold","median","recent","U","S","C"]),("Sx",["S","hold","recent"]),("Cx",["C","hold","recent"])]:
        for ref in refs:
            entry=dict(model=k,ref=ref,n=len(z),least=least,independent=sep.sum(),years=y.nunique(),support=support)
            ok=True
            for p,name in [(2,"mse"),(1,"mae")]:
                loss=(z[ref]-z.truth).abs()**p
                delta=loss-(z[k]-z.truth).abs()**p
                v=delta.to_numpy()
                best=np.argmax(v[i]+v[j])
                def skill(mask):return delta[mask].sum()/loss[mask].sum()
                effects=dict(full=skill(y.notna()),trim=skill(~np.isin(np.arange(len(z)),[i[best],j[best]])),
                   sep=skill(sep),year=min(skill((y>t)|(e<t)) for t in range(y.min(),e.max()+1)),
                   shock=skill(((e<2008)|(y>2009))&((e<2020)|(y>2021))&((e<2022)|(y>2023))))
                ok &= (p==1 or effects["full"]>=.01) and min(effects.values())>0
                entry.update({name+"_"+w:a for w,a in effects.items()})
            bars.append(dict(**entry,passed=bool(ok and support)))
    return bars
def run():
    for n in range(1577,1582):Path("r"+str(n)).mkdir(exist_ok=True)
    a=windows()
    mainview=a.query("clock=='fast' & delay==0")
    out(mainview[mainview.measure=="avg"][["period","target","h","release","origin","deadline","end","old","agg","truth"]],"r1577/quarter.csv")
    def ratesummary(z):
        return dict(n=len(z),flips=(z.old*z["agg"]<0).sum(),agree_old=(z.old*z.truth>0).sum(),
                    agree_new=(z["agg"]*z.truth>0).sum(),up=z["agg"].gt(0).sum(),down=z["agg"].lt(0).sum(),
                    median_days=(z.end-z.origin).dt.days.median())
    out(pd.DataFrame([dict(measure=k,h=h,**ratesummary(z)) for (k,h),z in mainview.groupby(["measure","h"])]),"r1578/timing.csv")
    g=pd.concat([forecast(z) for _,z in a.groupby(keys)],ignore_index=True)
    store(g,"r1579/paths.csv.gz")
    table=pd.DataFrame([dict(zip(keys,k),**r) for k,z in g.groupby(keys) for r in compare(z)])
    out(table,"r1580/diagnostics.csv")
    scores=[];summary=[]
    for (t,h),v in g.query("clock=='fast' & delay==0").groupby(["measure","h"]):
        loss=v[["hold","agg","median","recent","S","Sx","C","Cx"]].sub(v.truth,axis=0).abs()
        err=(loss**2).mean()
        summary.append(dict(measure=t,h=h,**ratesummary(v),independent=nonoverlap(v).sum(),direct=1-err["agg"]/err.hold,
            direct_mae=1-loss["agg"].mean()/loss.hold.mean(),vs_recent=1-err["agg"]/err.recent,
            vs_median=1-err["agg"]/err["median"],simple=1-err.Sx/err.S,complex=1-err.Cx/err.C,vs_flat=1-err.Cx/err.hold))
    s=pd.DataFrame(summary)
    out(s,"r1581/comparison.csv")
    for h,z in table[table.measure!="fixed"].groupby("h"):
        assert len(z)==96
        base=s[(s.h==h)&(s.measure=="avg")].iloc[0]
        for key,mask,col in [("direct",z.model=="agg","direct"),("increment",z.model!="agg","complex")]:
            test=z[mask]
            passed=test.passed.all()
            scores.append(dict(id=f"EURUSD-{key}-{h}",asset="EURUSD",h=h,model=key,n=base.n,independent=base.independent,
                 skill=base[col],pass_screen=passed,outcome="BLOCKED" if not test.support.all() else "EXPLORATORY" if passed else "REJECTED"))
    out(pd.DataFrame(scores),"r1580/scores.csv")
    print(pd.DataFrame(scores).outcome.value_counts())
if __name__=="__main__":run()
