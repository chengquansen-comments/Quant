"""ACTIVITY-MARKET 1.0. Real-time releases vs earlier reports and dated market windows."""
from jobs1037 import pd,np,markets,main,out
from fx1216 import rates
from books1034 import read,root
from pathlib import Path
def sources():
    yield from markets()
    fx=rates()
    for k in ["EURUSD","GBPUSD"]:yield k,fx[k]
def events():
    a=pd.read_csv("r1232/eligible.csv",parse_dates=["release_date"]).sort_values("month")
    a.month=pd.PeriodIndex(a.month,freq="M")
    a["earlier"]=a["index"].shift()
    a["older"]=a.ma3.shift()
    a["previous_release"]=a.release_date.shift()
    a["consecutive"]=a.month.shift()+1==a.month
    a["v1"]=a["index"]-a.earlier
    a["v2"]=a.index_prior-a.earlier
    a["within"]=a["index"]-a.index_prior
    assert abs(a.v1-a.v2-a.within).dropna().max()<1e-9
    a["side"]=np.sign(a.v1.round(9))
    a["prior_level"]=np.sign(a.earlier)
    a=a.rename(columns={"release_date":"day","month":"period"})
    jobs=pd.read_csv("r1035/revisions.csv",index_col="period")
    q=read("ipt_first_second_third.xlsx","DATA",skiprows=4)
    q.index=pd.PeriodIndex(q.Date.str.replace(":","-"),freq="M")
    jobs.index=pd.PeriodIndex(jobs.index,freq="M")
    a["jobs_release"]=a.period.map(jobs["first"].where(jobs.valid))
    a["output_release"]=100*np.log1p(a.period.map(q.First)/100)/12
    align=pd.read_csv("r1234/arrivals.csv").set_index("month")
    assert align.jobs.min()>0 and align.industrial.min()>0 and len(align)==len(a)
    a["valid_input"]=a.consecutive&a.jobs_release.notna()&a.output_release.notna()
    d=a[["period","day","previous_release","index","earlier","older","v1","v2","within","side","prior_level","jobs_release",
         "output_release","valid_input"]]
    out(d,"r1243/events.csv")
    return d[d.valid_input]
def run():
    a=events()
    rows=[];fail=[]
    for asset,v in sources():
        dates=v.index;p=v.to_numpy();diff=np.diff(p)
        def rms(i,j):return np.sqrt((diff[i:j]**2).mean())
        for r in a.itertuples():
            i=dates.searchsorted(r.day,side="right")
            before=dates.searchsorted(r.day,side="left")-1
            if i>=len(p):continue
            for regime,lag in [("slow",93),("fast",1)]:
                t=dates.searchsorted(r.day-pd.Timedelta(days=lag),side="right")-1
                assert 63<=t<=before<i and dates[before]<r.day<dates[i]
                meta=dict(asset=asset,period=r.period,regime=regime,day=r.day,earlier=r.earlier,older=r.older,
                        v1=r.v1,v2=r.v2,side=r.side,job=r.jobs_release,ip=r.output_release,control=dates[t],
                        r21=p[t]-p[t-21],v21=rms(t-21,t),r63=p[t]-p[t-63],v63=rms(t-63,t),response=p[i]-p[before])
                for mode,start in [("base",i),("delay",i+1)]:
                    for h in main:
                        stop=start+h
                        if stop>=len(p):continue
                        due=dates[stop]+pd.Timedelta(days=94)
                        if due>=pd.Timestamp("2026-12-16"):continue
                        rows.append(dict(**meta,mode=mode,h=h,origin=dates[start],end=dates[stop],mature=due,
                            y=p[stop]-p[start],rms=rms(start,stop)))
    x=pd.DataFrame(rows)
    assert x.notna().all().all() and (x.v21>0).all() and (x.v63>0).all()
    out(x,".local/chi1243.csv")
    out(x.groupby(["asset","mode","regime","h"]).agg(n=("y","size"),zero=("rms",lambda w:(w==0).sum()),
         first=("day","min"),last=("day","max")).reset_index(),"r1243/markets.csv")
    print(len(a),len(x),x[(x.h>=5)&x.rms.eq(0)].groupby(["asset","h"]).size())
if __name__=="__main__":run()
