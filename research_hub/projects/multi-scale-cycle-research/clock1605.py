"""BRENT-CLOCK 1.0. Daily observed prices, distinct batch-release times, and named quarter labels."""
from vintages1602 import pd,np,out,Path,sources
from windows953 import main
from reprice1293 import store
def setup():
    archives=sources()
    ts=pd.DatetimeIndex(archives)
    quotes=pd.read_csv("r1602/first.csv",parse_dates=["day","available"]).set_index("day")
    dates=pd.read_csv("r1523/timing.csv",parse_dates=["end_date","publication_date"])
    macro=pd.read_csv("r1541/targets.csv").query("h==1").pivot(index="period",columns="axis",values="value")
    f=pd.read_csv("r1576/market.csv").query("symbol=='OIL' & h>0")
    return archives,ts,quotes,dates.merge(macro.reset_index(),on="period").merge(f,on="period")
def windows():
    archives,ts,quotes,a=setup()
    dates=quotes.index
    paths=[];timing=[]
    for r in a.itertuples():
        t=r.publication_date
        ix=ts.searchsorted(t)-1
        c=ts.searchsorted(r.end_date)-1
        if min(c,ix)<0:continue
        end=ts[ix];old=ts[c]
        p=archives[end];last=p.iloc[-1];base=archives[old].iloc[-1]
        recent=p.iloc[-21:].mean()
        i=dates.searchsorted(t,side="right")
        assert dates[i]>t and quotes.available.iloc[i]>=dates[i]
        if r.h==1:
            timing.append(dict(period=r.period,deadline=r.end_date,old=old,day=t,known=end,known_day=p.index[-1],
                  same_day=t in archives,first=dates[i],first_version=quotes.available.iloc[i],next_archive=ts[ix+1],
                  age=(t-p.index[-1]).days,delay=(dates[i]-t).days,late=(quotes.available.iloc[i]-dates[i]).days,
                  available_after=(quotes.available.iloc[i]-t).days))
        q=pd.Period(r.target,freq="Q")
        qend=q.end_time.normalize()
        targets=[]
        if qend<dates[-1]:
            after=dates.searchsorted(qend,side="right")
            visible=quotes.available.iloc[after]
            x=archives[visible]
            assert visible-pd.Timedelta(days=120)<=q.start_time
            values=x[x.index.to_period("Q")==q]
            if len(values)>=55:
                for k,y in [("avg",values.mean()),("end",values.iloc[-1])]:
                    targets.append((k,r.h,y,qend,visible,len(values)))
        info=dict(period=r.period,day=t,known=end,age=(t-p.index[-1]).days,since=100*np.log(last/base),
                  assumption=100*np.log(r.value/last),HICP=r.HICP,RGDP=r.RGDP,tenor=r.h)
        for h in (5,21,63):
            v=np.diff(100*np.log(p.iloc[-h-1:].to_numpy()))
            assert len(v)==h
            info["r"+str(h)]=v.sum();info["v"+str(h)]=np.log(np.sqrt(np.mean(v*v)))
        for delay in [0,1]:
            j=i+delay
            mark=quotes.value.iloc[j]
            release=quotes.available.iloc[j]
            meta=dict(**info,delay=delay,origin=dates[j],seen=release)
            def add(k,h,y,final,mature,n,prev):
                assert mature>=release and final>dates[j]>t>end
                paths.append(dict(**meta,measure=k,h=h,end=final,mature=mature,prices=n,
                    truth=100*np.log(y/mark),segment=100*np.log(y/prev),agg=100*np.log(r.value/mark),
                    median=100*np.log(r.median/mark),old=100*np.log(base/mark),stale=100*np.log(last/mark),
                    recent=100*np.log(recent/mark),hold=0.))
            for row in targets:add(*row,mark)
            for prev,h in zip([0]+main[:-1],main):
                if h not in {1:main[:4],2:[126],3:[252]}[r.h] or j+h>=len(quotes):continue
                add("fixed",h,quotes.value.iloc[j+h],dates[j+h],quotes.available.iloc[j+h],h,quotes.value.iloc[j+prev])
    z=pd.DataFrame(paths)
    out(pd.DataFrame(timing),"r1603/clocks.csv")
    w=z[z.measure=="fixed"].sort_values("h").groupby(["period","delay"])
    assert np.allclose(w.segment.sum(),w.truth.last())
    store(z,"r1604/paths.csv.gz")
    return z
def run():
    for n in range(1603,1606):Path("r"+str(n)).mkdir(exist_ok=True)
    a=windows()
    rows=[]
    for (k,h,d),g in a.groupby(["measure","h","delay"]):
        rows.append(dict(measure=k,h=h,delay=d,n=len(g),old_flip=((g["agg"]-g.old)*g["agg"]<0).sum(),
                    public_flip=((g["agg"]-g.stale)*g["agg"]<0).sum(),positive=g["agg"].gt(0).sum(),
                    correct=(g["agg"]*g.truth>0).sum(),same_batch=(g.seen==g.mature).sum(),days=(g.mature-g.day).dt.days.median()))
    out(pd.DataFrame(rows),"r1605/flips.csv")
if __name__=="__main__":run()
