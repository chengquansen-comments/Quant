from get248 import files,folder,names,hashlib
from fund246 import venue,main,aligned,write,Path,pd,np,separate,panel,prices
from clock51 import matrix
switch=pd.Timestamp("2025-09-05")
def monthly():
    log=[]
    blocks={k:[] for k in names}
    for k,name in files():
        f=folder/name
        sha=hashlib.sha256(f.read_bytes()).hexdigest()
        assert sha==Path(str(f)+".CHECKSUM").read_text().split()[0]
        a=pd.read_csv(f)
        dates=pd.to_datetime(a.calc_time,unit="ms")
        assert dates.dt.strftime("%Y-%m").eq(name[-11:-4]).all()
        assert dates.is_unique and dates.is_monotonic_increasing
        a.index=dates.dt.floor("h")
        assert (dates-dates.dt.floor("h")).dt.total_seconds().lt(60).all()
        log.append(dict(asset=k,file=name,sha=sha,n=len(a),start=dates.min(),end=dates.max()))
        blocks[k].append(a)
    return {k:pd.concat(v) for k,v in blocks.items()},pd.DataFrame(log)
def rolling(v):
    return v.rolling(7).sum().shift(freq="D")
def process(save=False):
    matrix()
    ix=prices["RATIOUSDT"].index
    a,hashes,stats=venue(main+names)
    assert hashes[hashes.asset.isin(main)].reset_index(drop=True).equals(pd.read_csv("r246/files.csv"))
    b,y=aligned(a)
    monthly_data,log=monthly()
    checks=[]
    schedules=[]
    for k,d in monthly_data.items():
        assert d.index.is_unique and d.index.is_monotonic_increasing and d.last_funding_rate.notna().all()
        gap=d.index.to_series().diff().dt.total_seconds()/3600
        bad=gap.notna()&gap.ne(d.funding_interval_hours)
        for ts in d.index[bad]:
            checks.append(dict(asset=k,timestamp=ts,recorded=d.loc[ts,"funding_interval_hours"],actual=gap.loc[ts]))
        for ts in d.index[d.funding_interval_hours.diff().ne(0)]:
            schedules.append(dict(asset=k,timestamp=ts,hours=d.loc[ts,"funding_interval_hours"]))
    if save:
        write(log,"r248/binance.csv")
        write(pd.DataFrame(checks,columns=["asset","timestamp","recorded","actual"]),"r248/irregular.csv")
        write(pd.DataFrame(schedules),"r248/schedules.csv")
        write(hashes[hashes.asset.isin(names)],"r248/bybit.csv")
        write(stats[stats.asset.isin(names)],"r248/patterns.csv")
    else:
        assert pd.read_csv("r248/binance.csv").sha.tolist()==list(log.sha)
        assert pd.read_csv("r248/bybit.csv").sha256.tolist()==list(hashes[hashes.asset.isin(names)].sha256)
    out={}
    for mode in ["strict","observed"]:
        binance=b.copy()
        bybit=y.copy()
        for k,d in monthly_data.items():
            # Primary uses a three-slot day for SOL and the exchange's declared schedule for HYPE.
            v=d.last_funding_rate.resample("D").sum(min_count=1)
            gap=d.index.to_series().diff().dt.total_seconds()/3600
            bad=gap.notna()&gap.ne(d.funding_interval_hours)
            valid=bad.resample("D").sum().eq(0)
            if k=="SOLUSDT" and mode=="strict":
                valid&=d.funding_interval_hours.eq(8).resample("D").sum().eq(3)&d.resample("D").size().eq(3)
            if k=="HYPEUSDT":
                valid&=d.funding_interval_hours.eq(4).resample("D").sum().eq(6)
            assert gap.dropna().isin([2,4,8]).all()
            binance[k]=rolling(v.where(valid))
            w=a[k]
            if mode=="strict":w=w.where(w.pattern.eq("0-8-16"))
            else:
                from fund246 import pages
                t=pages(k)[0].index
                assert (t.to_series().diff().dropna().dt.total_seconds()/3600).isin([2,8]).all()
            bybit[k]=rolling(w["sum"])
        def pressure(f):
            legs=f.ETHUSDT+f.SOLUSDT
            p=f.BTCUSDT-(legs/2).where(f.index<switch,(legs+f.HYPEUSDT)/3)
            return p.reindex(ix).mask((ix>=switch)&(ix<switch+pd.Timedelta(days=7)))
        q=pd.DataFrame({"bin":pressure(binance),"by":pressure(bybit)})
        q["gap"]=q["by"]-q["bin"]
        out[mode]=q
    return out
def sample(k,q):
    c=prices[k]
    a,_=panel(k,c)
    if k=="RATIOUSDT":a["y"]=c.shift(-7).gt(c).astype(float).where(c.shift(-7).notna())
    return a.drop(columns="x").join(q).dropna()
if __name__=="__main__":
    Path("r248").mkdir(exist_ok=True)
    rows=[]
    for mode,q in process(True).items():
        for k in ("RATIOUSDT","Z2ALTUSDT"):
            f=sample(k,q)
            for period,z in [("two",f[f.end<switch]),("three",f[f.index>=switch])]:
                s=separate(z)
                rows.append(dict(mode=mode,target=k,period=period,n=len(z),first=z.index.min().date(),last=z.index.max().date(),
                    separated=len(s),positive_gap=s.gap.gt(0).sum(),negative_gap=s.gap.lt(0).sum(),
                    events=int(s.y.sum()) if period=="two" else None))
    b=pd.DataFrame(rows)
    write(b,"r248/coverage.csv")
    print(b.to_string(index=False))
