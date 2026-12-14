from survey188 import pd,np,Path,cache,keys,quarters,run,write,get
from calendar28 import prices,ridge
import json,hashlib,gzip

def verified():
    registry=Path("r188/vintages.csv")
    if not registry.exists():
        p=cache/"first_pull.csv"
        a=pd.read_csv(p,dtype={"status":str},keep_default_na=False)
        assert len(a)==len(quarters)*len(keys)
        assert not a.duplicated(["quarter","series"]).any()
        assert set(a.quarter)==set(str(q) for q in quarters)
        for idx,v in a[a.status!="OK"].iterrows():
            if v.status!="network_error" and not (cache/f"{v.quarter}-{v.series}.csv").exists():
                continue
            retry=get((pd.Period(v.quarter),v.series))
            if retry["status"]!="OK":
                a.loc[idx,"status"]=retry["status"]
                continue
            for field,value in retry.items():
                a.loc[idx,field]=str(value)
        write(a.drop(columns=["value"]),registry)
    a=run()
    f=a.pivot(index="quarter",columns="series",values="value").dropna()
    f.index=pd.PeriodIndex(f.index,freq="Q").end_time.normalize()
    return f.rename(columns=dict(DRTSCILM="supply",DRSDCILM="demand",DGS2="short"))

def aligned(data,k):
    if k=="legacy":
        raw=gzip.decompress(Path("H:/Quant/data/local/ai_all_weather/market/raw/SOXX.json.gz").read_bytes())
        assert hashlib.sha256(raw).hexdigest()=="0f2e83b91ce6621d1b6ff97112bdbb5cad48be0ba756a113590ccd8622b61f89"
        a=json.loads(raw)["chart"]["result"][0]
        c=pd.Series(a["indicators"]["quote"][0]["close"],index=pd.to_datetime(a["timestamp"],unit="s").normalize()).loc[:"2016-10-12"]
    else:
        c=prices["SOXX"]
    ix=c.index
    x=data[data.index>=ix[0]].copy()
    pos=ix.searchsorted(x.index,side="right")+2
    x=x[pos<len(ix)].copy()
    x["source"]=x.index
    x.index=ix[pos[pos<len(ix)]]
    r=np.log(c)
    y=(r-r.rolling(63).min().shift(-63)).clip(lower=0)
    price=pd.DataFrame(dict(trend=r.diff(63),vol=r.diff().rolling(63).std(),y=y,end=ix.to_series().shift(-63)))
    out=x.join(price)
    return out.dropna()
def score(f,k):
    rows=[]
    for q,g in f.groupby(f.index.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<16:
            continue
        z=g[["source","y","end"]].copy()
        z["last_train_end"]=tr.end.max()
        z["n_train"]=len(tr)
        z["U"]=tr.y.mean()
        for b,c in [("price",["trend","vol"]),("base",["trend","vol","short","demand"]),("expanded",["trend","vol","short","demand","supply"])]:
            assert tr[c].std(ddof=0).min()>0
            z[b]=np.maximum(0,ridge(tr,g,c))
        rows.append(z)
    if not rows:
        return [dict(window=k,status="NO_FOLD",n=0)]
    z=pd.concat(rows)
    z.to_csv(f".local/r189-{k}.csv",lineterminator="\n")
    out=[]
    lim=pd.Timestamp.min
    sep=0
    for date,r in z.iterrows():
        if date>=lim:
            lim=r.end
            sep+=1
    for p,m in [(1,"MAE"),(2,"MSE")]:
        a=z[["U","price","base","expanded"]].sub(z.y,axis=0).abs().pow(p)
        y=a.groupby(a.index.year).sum()
        def gain(v):
            return 1-v.expanded/v.base
        best=(a.base-a.expanded).nlargest(2).index
        out.append(dict(window=k,status="DESCRIPTIVE_ONLY",n=len(z),separated=sep,max_train=int(z.n_train.max()),metric=m,
            **a.mean().to_dict(),gain=gain(a.sum()),worst_year=gain(y.rsub(a.sum(),axis=1)).min(),
            omit_two=gain(a.drop(best).sum()),positive_years=int((gain(y)>0).sum()),n_years=len(y)))
    return out
if __name__=="__main__":
    for path in ["r188","r189"]:
        Path(path).mkdir(exist_ok=True)
    f=verified()
    print(len(f),f.index.min(),f.index.max())
    rows=[]
    profiles=[]
    dates=[]
    for k in ["legacy","SOXX"]:
        a=aligned(f,k)
        print(k,len(a))
        for t,v in a.iterrows():
            dates.append(dict(window=k,observation=v.source.date(),origin=t.date(),end=v.end.date()))
        if len(a):
            profiles.append(dict(window=k,n=len(a),tight_supply=(a.supply>0).sum(),strong_demand=(a.demand>0).sum(),
                tight_weak=((a.supply>0)&(a.demand<0)).sum(),tight_strong=((a.supply>0)&(a.demand>0)).sum(),
                supply_short=a.supply.corr(a.short),demand_short=a.demand.corr(a.short)))
        rows+=score(a,k)
    if dates:
        write(pd.DataFrame(dates),"r189/events.csv")
        write(pd.DataFrame(profiles),"r189/support.csv")
    b=pd.DataFrame(rows)
    write(b,"r189/diagnosis.csv")
    print(b.to_string(index=False))
