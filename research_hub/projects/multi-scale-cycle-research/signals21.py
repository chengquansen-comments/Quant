"""Research only. Match every alternative on the identical fold and path."""
from direct import direct
from screen import panel, walk, fit, metrics, prices, pd, np, Path, hashlib, json
from source18 import connect
import urllib.request

def write(df,path):
    df.to_csv(path,index=False,float_format="%.12g",lineterminator="\n")

def cboe():
    out={}
    for key in ("VXN","VIX","VIX9D","VIX3M","VVIX","VXSMH"):
        path=Path(".local",key+".csv")
        if not path.exists():
            url=f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{key}_History.csv"
            path.write_bytes(urllib.request.urlopen(url,timeout=20).read())
        a=pd.read_csv(path,index_col=0,parse_dates=[0]).iloc[:,-1]
        assert a.index.is_unique and a.index.is_monotonic_increasing
        out[key]=a.reindex(prices["SOXS"].index)
    a=pd.DataFrame(out)
    assert a.drop(columns="VXSMH").gt(0).all().all()
    return a.shift(2)

def rates():
    d=connect("observations")
    a=d.sql("""select instrument_id,observation_time,published_at,value from observations
      where series='funding_rate' and instrument_id in ('binance:usdm:BTCUSDT','binance:usdm:ETHUSDT')
      and quality='PASS' order by observation_time,instrument_id""").df()
    assert (a.published_at==a.observation_time).all()
    a["date"]=pd.to_datetime(a.observation_time,unit="ms")
    assert a.date.dt.minute.eq(0).all() and a.date.dt.hour.isin([0,8,16]).all()
    a["key"]=a.instrument_id.str.split(":").str[-1]
    a["slot"]=a.date.dt.floor("h")
    w=a.pivot(index="slot",columns="key",values="value")
    return w.resample("D").sum(min_count=3).reindex(prices["BTCUSDT"].index).shift().rolling(7).sum()

def lock(a,path):
    value=dict(sha256=hashlib.sha256(a.to_csv(lineterminator="\n").encode()).hexdigest(),
        valid={k:[str(s.first_valid_index().date()),str(s.last_valid_index().date()),int(s.count())] for k,s in a.items()})
    p=Path(path)
    if p.exists():
        assert value==json.loads(p.read_bytes())
    else:
        p.write_text(json.dumps(value,indent=2)+"\n",encoding="utf8")

def frame(asset,x,control):
    direct_target=asset=="SOXS"
    if direct_target:
        y,_=direct()
    key="inverse" if direct_target else asset
    df,h=panel(key,x)
    c=prices[key]
    if direct_target:
        df["y"]=y
    if asset in ("RATIOUSDT","BTCETHUSDT"):
        df["y"]=(c.shift(-h)>c).astype(float).where(c.shift(-h).notna()&c.notna())
    df["fast"]=np.log(c).diff().pow(2).rolling(5).mean().pow(.5)
    df["control"]=control
    return df,h

def evaluate(df,start,stop,minimum=500):
    z=walk(df,start,stop,minimum)
    clean=df.dropna()
    for q,g in z.groupby(z.index.to_period("Q")):
        train=clean[clean.end<q.start_time]
        assert g.n_train.eq(len(train)).all() and train.end.max()<q.start_time
        for key in ("fast","control"):
            cols=["t","dd","v","down","ew",key]
            z.loc[g.index,key]=fit(train[cols].values,train.y.values,clean.loc[g.index,cols].values)
    return z

def report(folder,cases,stop,start="2016",minimum=500):
    dst=Path(folder)
    dst.mkdir(exist_ok=True)
    rows=[]
    annual=[]
    for name,asset,df,h in cases:
        z=evaluate(df,start,stop,minimum)
        assert z.end.max()<pd.Timestamp(stop)
        z.to_csv(f".local/{folder}-{name}.csv",lineterminator="\n")
        info,years=metrics(z)
        for k in ["fast","control"]:
            info[k]=((z[k]-z.y)**2).mean()
        loss=z[["B","X"]].sub(z.y,axis=0).pow(2)
        leave=loss.sum()-loss.rolling("28D").sum()
        info["omit28"]=(1-leave.X/leave.B).min()
        info["best_block_end"]=str((leave.B-leave.X).idxmin().date())
        limit=pd.Timestamp.min
        events=0
        for t,r in z.iterrows():
            if t>=limit:
                events+=int(r.y)
                limit=r.end
        info["separated_events"]=events
        info["best_base"]=min(["T","TD","Down","EWMA","U","TDV","B","fast","control"],key=info.get)
        info["pass_screen"]=bool(info["pass_screen"] and info["omit28"]>0 and info["X"]<info[info["best_base"]]
            and (asset not in ("RATIOUSDT","BTCETHUSDT") or info["X"]<.25))
        rows.append(dict(id=name,asset=asset,h=h,**info))
        annual.append(years.rename(name))
    a=pd.DataFrame(rows)
    print(a[["id","n","separated_events","skill","min_leave_year_out","omit28","best_base","pass_screen"]].to_string(index=False))
    write(a,dst/"scores.csv")
    write(pd.DataFrame(annual).rename_axis("id").reset_index(),dst/"annual.csv")

if __name__=="__main__":
    v=cboe()
    lock(v,"r21/input.json")
    factors=dict(tech=np.log(v.VXN/v.VIX),term=np.log(v.VIX9D/v.VIX3M),volvol=np.log(v.VVIX))
    report("r21",[(k,"SOXS",*frame("SOXS",x,np.log(v.VIX))) for k,x in factors.items()],"2023")
    f=rates()
    lock(f,"r22/input.json")
    prices["BTCETHUSDT"]=prices["BTCUSDT"]/prices["ETHUSDT"]
    report("r22",[(k,k,*frame(k,f.ETHUSDT-f.BTCUSDT,f.mean(axis=1))) for k in
          ("BTCUSDT","ETHUSDT","BTCETHUSDT")],"2024")
