from participation24 import pd,np,json,Path,prices,lock,score,write
import urllib.request

def get(name,unit):
    file=Path(".local",name+"93.json")
    if not file.exists():
        url=f"https://api.blockchain.info/charts/{name}?timespan=all&sampled=false&format=json"
        file.write_bytes(urllib.request.urlopen(url,timeout=30).read())
    a=json.loads(file.read_bytes())
    assert a["unit"]==unit
    z=pd.DataFrame(a["values"])
    z.index=pd.to_datetime(z.x,unit="s")
    assert z.index.is_monotonic_increasing and z.index.is_unique and z.index.equals(z.index.normalize())
    x=z.y.loc["2017-01-01":"2026-12-08"]
    assert x.gt(0).all()
    return x.reindex(pd.date_range("2017-01-01","2026-12-08",name="observation"))
def activity():
    a=pd.DataFrame(dict(fee=get("transaction-fees","BTC"),count_tx=get("n-transactions","Transactions")))
    lock(a,"r93/input.json")
    short=a.rolling(7).sum()
    long=a.shift(7).rolling(28).sum()
    x=np.log(short.fee/short.count_tx)-np.log(long.fee/long.count_tx)
    control=np.log(4*short.count_tx/long.count_tx)
    f=pd.DataFrame(dict(x=x,control=control))
    f.index+=pd.Timedelta(days=7)
    ix=a.index[a.isna().any(axis=1)]
    missing=f.loc["2017-08-17":"2026-10-21"].dropna(how="all")
    print(ix,len(missing),f.loc["2017-08-17":"2026-10-21"].isna().sum())
    write(pd.DataFrame(dict(missing=ix.date)),"r93/gaps.csv")
    write(f.loc["2017-08-17":"2026-10-21"].groupby(lambda t:t.year).agg(n=("x","count"),
         low=("x","min"),median=("x","median"),high=("x","max")).rename_axis("year").reset_index(),"r93/support.csv")
    return f
if __name__=="__main__":
    for k in ("r93","r94"):
        Path(k).mkdir(exist_ok=True)
    f=activity()
    prices["BTCETHUSDT"]=prices["BTCUSDT"]/prices["ETHUSDT"]
    score("r94",[(k,f.x,f.control,None,"2024") for k in ("BTCUSDT","ETHUSDT","BTCETHUSDT")])
    p="r94/scores.csv"
    a=pd.read_csv(p)
    test=(a.asset=="BTCETHUSDT")&(a.X>=.25)
    a.loc[test,"pass_screen"]=False
    a.loc[test&a.outcome.eq("EXPLORATORY"),"outcome"]="REJECTED"
    write(a,p)
    print(a[["asset","X","outcome"]].to_string(index=False))
