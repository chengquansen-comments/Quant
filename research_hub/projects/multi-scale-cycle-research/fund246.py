from get246 import cache,starts,ms,Path,json,hashlib
from signals21 import rates,lock,pd,np,write,prices
from screen import panel
from volume236 import separate
def pages(k):
    end=ms("2026-10-22")-1
    out=[]
    log=[]
    for i in range(70):
        f=cache/f"{k}-{end}.json"
        b=f.read_bytes()
        a=json.loads(b)
        log.append(dict(asset=k,end_ms=end,n=len(a),sha256=hashlib.sha256(b).hexdigest()))
        if not a:break
        assert all(x["symbol"]==k for x in a)
        ticks=[int(x["fundingRateTimestamp"]) for x in a]
        assert max(ticks)<=end and ticks==sorted(set(ticks),reverse=True)
        out.extend(a)
        end=min(ticks)-1
        if end<ms(starts[k]):break
    else:raise ValueError("pagination did not terminate")
    z=pd.DataFrame(out)
    z.index=pd.to_datetime(z.fundingRateTimestamp.astype("int64"),unit="ms")
    v=z.fundingRate.astype(float).sort_index().loc[starts[k]:]
    assert v.index.is_unique and np.isfinite(v).all()
    return v,log
def audit(k,v):
    ix=pd.date_range(starts[k],"2026-10-21")
    t=v.index
    assert t.equals(t.floor("h"))
    a=v.resample("D").agg(["size","sum"]).reindex(ix)
    a["pattern"]=pd.Series(t.hour,index=t).groupby(t.normalize()).apply(lambda x:"-".join(map(str,x)))
    z=a.groupby([a.index.year.rename("year"),a.pattern.fillna("absent")]).size().rename("n").reset_index()
    z["asset"]=k
    return a,z
def venue(keys):
    files=[]
    stats=[]
    inputs={}
    for k in keys:
        v,l=pages(k)
        files+=l
        a,z=audit(k,v)
        stats.append(z)
        inputs[k]=a
    return inputs,pd.DataFrame(files),pd.concat(stats,ignore_index=True)
main=["BTCUSDT","ETHUSDT"]
def aligned(a):
    b=rates()
    lock(b,"r22/input.json")
    y=pd.DataFrame({k:a[k]["sum"].where(a[k].pattern.eq("0-8-16")).rolling(7).sum().shift() for k in main})
    return b,y
def case(k,b,y):
    if k=="BTCETHUSDT":
        prices[k]=prices["BTCUSDT"]/prices["ETHUSDT"]
        x=case("BTCUSDT",b,y)[["by","bin"]]-case("ETHUSDT",b,y)[["by","bin"]]
    else:x=pd.DataFrame({"by":y[k],"bin":b[k]})
    c=prices[k]
    f,_=panel(k,c)
    if k=="BTCETHUSDT":
        f["y"]=c.shift(-7).gt(c).astype(float).where(c.shift(-7).notna())
    a=f.drop(columns="x").join(x)
    a["gap"]=a["by"]-a["bin"]
    a.loc[a.gap.abs()<1e-14,"gap"]=0
    return a[a.end<"2026"].dropna()
def check(b,y):
    records=[]
    for k in main+["BTCETHUSDT"]:
        a=case(k,b,y)
        for sl,g in [("all",a),("nonoverlap",separate(a))]:
            for (year,sign),z in g.groupby([g.index.year,np.sign(g.gap)]):
                records.append(dict(asset=k,sample=sl,year=year,side=sign,n=len(z),events=int(z.y.sum()),
                    mean_bps=z.gap.mean()*1e4,peak_bps=z.gap.abs().max()*1e4,
                    top2_share=z.gap.abs().nlargest(2).sum()/z.gap.abs().sum() if sign else None))
    return pd.DataFrame(records)
if __name__=="__main__":
    Path("r246").mkdir(exist_ok=True)
    a,files,stats=venue(main)
    b,y=aligned(a)
    support=check(b,y)
    write(files,"r246/files.csv")
    write(stats,"r246/patterns.csv")
    write(support,"r246/support.csv")
    print(stats.groupby(["asset","pattern"]).n.sum())
    print(support[support["sample"]=="nonoverlap"].groupby(["asset","side"])[["n","events"]].sum())
