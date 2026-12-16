"""BRENT-POST 1.0. Information fixed by end of ALFRED vintage day in New York."""
from vintages1602 import pd,np,out,Path,sources,hashlib
from lead1357 import macro
from windows953 import data,assets,xc,main,cut
from reprice1293 import store
day=pd.Timedelta(days=1)
cache=Path(".local/brent1625")
coins=[1,7,30,90,180,365]
def inputs():
    prices=sources()
    z=[];previous=None
    for v,x in prices.items():
        if previous is not None:
            end=previous.index[-1]
            known=x.loc[:end].iloc[-1]
            assert end<x.index[-1]<=v
            z.append(dict(vintage=v,end=x.index[-1],old=end,days=(x.index[-1]-end).days,
                          impulse=100*np.log(x.iloc[-1]/known),revision=100*np.log(known/previous.iloc[-1])))
        previous=x
    d=pd.DataFrame(z)
    a=pd.read_csv("r1611/states.csv",parse_dates=["day"]).pivot(index="day",columns="span",values="phase")
    d=d.join(a.rename(columns={4:"oil4",13:"oil13"}),on="vintage")
    b=pd.read_csv("r1334/inputs.csv",parse_dates=["version"])
    d=pd.merge_asof(d,b[["version","credit","credit13"]],left_on="vintage",right_on="version")
    ok=d.version.notna()&d.oil4.ne(0)&d.oil13.ne(0)
    for k,v in macro().groupby("axis"):
        if k=="C":continue
        s=pd.merge_asof(d[["vintage"]],v,left_on="vintage",right_on="day")
        d[k]=s.phase;d[k+"_release"]=s.day
        ok &= s.valid&s.initialized&(d.vintage<=v.day.max())
    d["usable"]=ok
    d["release"]=(d.vintage+day).dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    out(d,"r1623/inputs.csv")
    return d[ok]
def clock(log):
    cal=xc.get_calendar("XNYS",start="2016-09-01",end="2028-06-01").schedule
    early=pd.DatetimeIndex(cal.loc[log["SPY"].index].close)
    names="SPY SOXX SOXX_SPY TLT HYG GLD UUP DBC".split()
    for k in names:yield k,log[k],early,main
    for k in ["BTCUSDT","ETHUSDT","ETH_BTC"]:
        idx=log[k].index.tz_localize("UTC")+day-pd.Timedelta(milliseconds=1)
        yield k,log[k],idx,coins
    basket,_=assets()
    for k in ["ALT","BTC_ALT"]:yield k,basket[k],basket[k].index.tz_localize("UTC")+pd.Timedelta(hours=20),coins
def build():
    d=inputs()
    log=data()
    panels=list(clock(log))
    db=log["DBC"].to_numpy()*100
    ny=panels[0][2]
    rows=[];status=[];calendar=[]
    for k,s,ts,hs in panels:
        assert len(ts)==len(s) and ts.is_monotonic_increasing
        basket=k in ["ALT","BTC_ALT"]
        seam=s.index.searchsorted(pd.Timestamp("2025-09-04"))
        values=s.to_numpy()*100
        n=len(ts)
        misses=np.r_[0,np.cumsum(~np.isfinite(values))]
        def clean(i,j):return 0<=i<=j<n and misses[i]==misses[j+1] and not (basket and i<seam<=j)
        def vol(i,j):return np.log(np.sqrt(np.mean(np.diff(values[i:j+1])**2)))
        part=d.copy()
        part["ix"]=ts.searchsorted(d.release,side="right")
        part=part[(part.ix>0)&(part.ix<n)].drop_duplicates("ix",keep="last")
        for r in part.itertuples():
            i=r.ix
            assert ts[i-1]<=r.release<ts[i]
            calendar.append(dict(asset=k,day=r.vintage,release=r.release,first=ts[i],delay=ts[i+1] if i+1<n else pd.NaT))
            for age in (0,3):
                asof=r.release-age*day
                j=ts.searchsorted(asof,side="left")-1
                m=ny.searchsorted(asof,side="left")-1
                prior=clean(j-63,j) and m>=21 and np.isfinite(db[m-21:m+1]).all()
                if prior:
                    info=dict(release=r.release,day=r.vintage,control=ts[j],dbc_time=ny[m],
                        dbc5=db[m]-db[m-5],dbc21=db[m]-db[m-21],credit=r.credit,credit13=r.credit13,
                        oil4=r.oil4,oil13=r.oil13,I=r.I,P=r.P,M=r.M,impulse=r.impulse)
                    for length in (5,21,63):
                        info["r"+str(length)]=values[j]-values[j-length]
                        info["v"+str(length)]=vol(j-length,j)
                for delay in (0,1):
                    q=i+delay
                    regime=("two" if q<seam else "three") if basket else "all"
                    for h in hs:
                        end=q+h
                        key=dict(asset=k,regime=regime,h=h,delay=delay,age=age)
                        if not prior:why="history"
                        elif end>=n or ts[end]+day*3>=cut:why="end"
                        elif basket and j<seam<=end:why="basket"
                        elif not clean(q,end):why="gap"
                        else:
                            why="ok"
                            rows.append(dict(**key,**info,origin=ts[q],end=ts[end],mature=ts[end]+day*3,
                                change=values[end]-values[q],risk=vol(q,end) if h>=5 else np.nan))
                        status.append(dict(**key,reason=why))
    c=pd.DataFrame(calendar)
    store(c,"r1624/clocks.csv.gz")
    out(pd.DataFrame(status).groupby(["asset","regime","h","delay","age","reason"]).size().reset_index(name="n"),"r1624/support.csv")
    v=pd.DataFrame(rows)
    assert (v.release<v.origin).all() and (v.dbc_time<v.release).all() and (v.control<v.release).all()
    assert np.isfinite(v[v.h>=5].risk).all()
    store(v,cache/"labels.csv.gz")
    result=v[(v.age==0)&(v.delay==0)].groupby(["asset","regime","h"]).agg(n=("origin","size"),first=("origin","min"),last=("origin","max"),
        rise=("impulse",lambda s:s.gt(0).sum()),fall=("impulse",lambda s:s.lt(0).sum()),
        runs=("impulse",lambda s:np.sign(s).diff().ne(0).sum())).reset_index()
    out(result,"r1625/support.csv")
    print(len(v),len(c),len(result))
if __name__=="__main__":
    for n in range(1623,1626):Path("r"+str(n)).mkdir(exist_ok=True)
    build()
