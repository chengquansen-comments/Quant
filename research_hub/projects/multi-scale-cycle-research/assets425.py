"""US-ASSET v1.0, split-only price outcomes on complete calendar windows."""
from turn422 import frames,keys,out,rolling,metrics,valid,np,pd,Path,json,hashlib
from source18 import connect
import exchange_calendars as xc
spot=["BTCUSDT","ETHUSDT"]
etf="SPY QQQ IWM SOXX SMH EEM TLT IEF HYG LQD GLD SLV DBC UUP VNQ".split()
def data():
    d=connect("bars")
    t=d.execute("""select symbol,session,open,high,low,close,volume,close_time,quality from bars
        where interval='1d' and ((source='alpaca' and market='us_equity' and adjustment='split' and symbol in (select unnest(?)))
        or (source='binance' and market='spot' and adjustment='raw' and symbol in (select unnest(?))))
        order by symbol,session,available_at""",[etf,spot]).df()
    d.close()
    cal=xc.get_calendar("XNYS")
    ny=cal.sessions_in_range("2016-10-01","2026-10-21").tz_localize(None)
    days=pd.date_range("2016-10-01","2026-10-21")
    log={}; summaries=[]
    for k in etf+spot:
        a=t[t.symbol==k].copy()
        a.index=pd.to_datetime(a.session)
        same=a.duplicated()
        duplicate=a.index.duplicated(keep=False)
        conflict=duplicate&~a.index.isin(a[same].index)
        conflicts=a.index[conflict].unique()
        a=a[~same&~a.index.isin(conflicts)]
        assert a.index.is_unique
        normal=(a.low>0)&(a.low<=a[["open","close"]].min(axis=1))&(a[["open","close"]].max(axis=1)<=a.high)&(a.volume>=0)
        normal &= np.isfinite(a[["open","high","low","close","volume"]]).all(axis=1)
        if k in spot:
            ix=days
            normal &= pd.to_datetime(a.close_time,unit="ms").eq(a.index+pd.Timedelta(days=1)-pd.Timedelta(milliseconds=1))
        else:ix=ny
        ok=a.quality.eq("PASS")&normal
        assert a.index.isin(ix).all()
        series=a.close.where(ok).reindex(ix)
        assert not series.dropna().empty
        log[k]=np.log(series)
        summaries.append(dict(symbol=k,first=str(a.index.min().date()),last=str(a.index.max().date()),rows=len(a),
              removed_same=same.sum(),quarantined=len(conflicts),excluded=(~ok).sum(),missing_sessions=len(ix[(ix>=a.index.min())&(ix<=a.index.max())].difference(a.index)),
              digest=hashlib.sha256(series.to_csv(lineterminator="\n").encode()).hexdigest()))
    log["ETH_BTC"]=log["ETHUSDT"]-log["BTCUSDT"]
    log["SOXX_SPY"]=log["SOXX"]-log["SPY"]
    z=pd.DataFrame(summaries)
    p=Path("r423/assets.csv")
    if p.exists():assert z.digest.tolist()==pd.read_csv(p).digest.tolist()
    out(z,p)
    return log
def features(ts,a):
    ix=ts.index
    qtr=ix.to_period("Q")
    starts={q:x.iloc[2] for q,x in ix.to_series().groupby(qtr) if len(x)>=3}
    samples=[]
    for q in sorted(starts):
        if q-4 not in starts or q+1 not in starts:continue
        if q-1 not in a.index:continue
        old,prev,start,last=[starts[q+i] for i in [-4,-1,0,1]]
        assert (q-1).end_time<start<last
        prices=ts.loc[old:last]
        if prices.isna().any():continue
        def measure(l,r):
            u=prices.loc[l:r].diff().iloc[1:]
            return u.sum(),np.log(np.sqrt(u.pow(2).mean()))
        trend,risk=measure(prev,start)
        trend4,risk4=measure(old,start)
        gain,vol=measure(start,last)
        samples.append(dict(origin=q,input_q=q-1,mature=q+1,start=start.date(),end=last.date(),
             trend=trend,risk=risk,trend4=trend4,risk4=risk4,gain=gain,vol=vol,**a.loc[q-1,keys+["short"]].to_dict()))
    return pd.DataFrame(samples).set_index("origin")
def evaluate(log,a):
    coverage=[]
    tests=[]
    forecasts=[]
    for k,ts in log.items():
        f=features(ts,a)
        z=f.dropna()
        coverage.append(dict(asset=k,complete=len(f),macro=len(z),dropped=" ".join(map(str,f.index.difference(z.index))),
            first=z.start.min(),last=z.end.max()))
        for y,s in [("gain","trend"),("vol","risk")]:
            g=rolling(z.assign(y=z[y]),[s],["trend","risk","trend4","risk4","short"],keys,16,False)
            assert not g.empty and (g["last"]<g.origin).all()
            g["start"]=z.start.loc[g.origin].values
            g["end"]=z.end.loc[g.origin].values
            g["train_end"]=z.end.loc[g["last"]-1].values
            assert (g.train_end<g.start).all()
            forecasts.append(g.assign(asset=k,measure=y))
            r,m=metrics(g),metrics(g,1)
            eligible=len(g)>=24 and r["years"]>=8
            passed=eligible and valid(r) and valid(m)
            tests.append(dict(id=k,asset=k,n=len(g),measure=y,skill=r["C_gain"],pass_screen=passed,
              outcome="BLOCKED" if not eligible else "EXPLORATORY" if passed else "REJECTED",
              **r,**{"mae_"+col:v for col,v in m.items() if col not in ["first","final","years"]}))
    out(pd.DataFrame(coverage),"r423/coverage.csv")
    tests=pd.DataFrame(tests)
    predictions=pd.concat(forecasts,ignore_index=True)
    for i,k in [(424,"gain"),(425,"vol")]:
        r=tests[tests.measure==k]
        out(r,f"r{i}/scores.csv")
        out(predictions[predictions.measure==k],f"r{i}/predictions.csv")
        print(k,r[["asset","n","years","S_gain","C_gain","C_trim","C_ex","mae_C_gain"]].round(3).to_string(index=False))
if __name__=="__main__":
    evaluate(data(),frames()[0])
