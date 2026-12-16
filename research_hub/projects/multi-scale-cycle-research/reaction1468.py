"""POLICY-SPLIT-ASSETS 1.0. Actual post-verification clocks, bundle and zero exclusions."""
from assets1399 import pd,np,out,markets,store,trading,calendar,coins,universe
from curve1455 import root,schedule
from long978 import prices
legacy=["Market","Banks_rel","Chips_rel","DGS2","DGS10"]
cut=pd.Timestamp("2026-12-15",tz="UTC")
def longwindows(days):
    rows=[];notes=[]
    for x,times,bond in prices():
        ready=times.normalize()+pd.Timedelta(days=94)
        for name in (legacy[-2:] if bond else legacy[:3]):
            levels=x[name].to_numpy()
            d=np.diff(levels)
            def rms(i,j):return float(np.sqrt(np.mean(d[i:j]**2)))
            for stamp in days:
                available=(stamp+pd.Timedelta(days=1)).tz_localize("America/New_York").tz_convert("UTC")
                i=times.searchsorted(available,side="right")
                if i>=len(times):
                    notes.append(dict(asset=name,day=stamp,status="no_source"));continue
                assert 0<i and times[i-1]<=available<times[i]
                for clock,c in [("fast",i),("slow",ready.searchsorted(times[i],side="left")-1)]:
                    if clock=="slow":assert ready[c]<times[i]
                    assert c>=63 and times[c]<=times[i]
                    info=dict(asset=name,day=stamp,visible=times[i],control=times[c],clock=clock)
                    for n in [5,21,63]:
                        v=rms(c-n,c)
                        info[f"r{n}"]=levels[c]-levels[c-n]
                        info[f"v{n}"]=v if n==5 and bond else np.log(v) if v>0 else np.nan
                    zero=not all(np.isfinite(info["v"+str(n)]) for n in [5,21,63])
                    for delay in [0,1]:
                        start=i+delay
                        for h in trading:
                            end=start+h
                            detail=dict(asset=name,day=stamp,clock=clock,delay=delay,h=h)
                            if end>=len(times) or ready[end]>=cut:
                                notes.append(dict(**detail,status="immature_or_end"));continue
                            v=rms(start,end)
                            why="zero_control" if zero else "zero_vol" if v==0 and h>=5 else "ok"
                            notes.append(dict(**detail,status=why))
                            rows.append(dict(**info,delay=delay,h=h,origin=times[start],end=times[end],mature=ready[end],status=why,
                                  target=levels[end]-levels[start],vol=np.log(v) if v>0 and h>=5 else np.nan))
    m=pd.DataFrame(notes)
    out(m.groupby(["asset","status","h"],dropna=False).size().rename("n").reset_index(),"r1466/coverage.csv")
    out(m[m.status.str.startswith("zero")],"r1466/zeros.csv")
    return pd.DataFrame(rows)
def run():
    days=pd.DatetimeIndex(schedule().after)
    a=longwindows(days)
    markets(days,"r1467/clocks.csv","r1467/coverage.csv",root/"short.csv.gz")
    x=pd.read_csv(root/"short.csv.gz",parse_dates=["day"])
    cols=["asset","day","clock","delay","h","visible","origin","end","mature","control","target","vol","r5","r21","r63","v5","v21","v63"]
    d=pd.concat([x[cols],a[cols]],ignore_index=True)
    for k in ["visible","origin","control","end","mature"]:d[k]=pd.to_datetime(d[k],utc=True,format="mixed")
    assert (d.control<=d.visible).all() and (d.visible<=d.origin).all() and (d.origin<d.end).all()
    eligible=d.h.ge(5)&d.vol.isna()
    zero=d.groupby("asset")[["v5","v21","v63"]].agg(lambda x:x.isna().any()).any(axis=1)
    d["valid"]=~d.asset.isin(zero[zero].index)
    unavailable=d[eligible][["asset","h"]].drop_duplicates()
    blocked=set(map(tuple,unavailable.values))
    d["risk_ok"]=[h>=5 and (k,h) not in blocked for k,h in zip(d.asset,d.h)]
    support=d.groupby(["asset","h","clock","delay"]).agg(n=("target","size"),positive=("target",lambda v:v.gt(0).sum()),
              valid=("valid","min"),risk=("risk_ok","min")).reset_index()
    out(support,"r1468/calendar.csv")
    store(d,root/"windows.csv.gz")
    print(len(d),blocked,list(zero[zero].index))
if __name__=="__main__":run()
