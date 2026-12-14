from implied221 import data,predict,score,prices,pd,np,Path,write,local,lock
import json,urllib.request
from extend194 import grid
from extend56 import crosscheck,run

def omission(z):
    rows=[]
    for i in range(30):
        days=[]
        t=pd.Timestamp.min
        for date,d in z.iloc[i:].end.items():
            if date>=t:
                days.append(date)
                t=d
        u=z.loc[days]
        for b in ("S","C"):
            x=b+"plus"
            for ref in [b,"iv"]:
                for metric in ("MSE","QLIKE"):
                    def loss(k):
                        return score(u.target,u[k]) if metric=="QLIKE" else (np.log(u.target)-u["log_"+k])**2
                    a,v=loss(ref),loss(x)
                    top=(a-v).nlargest(2).index
                    rows.append(dict(offset=i,candidate=x,comparator=ref,metric=metric,n=len(u),
                        gain=1-v.sum()/a.sum(),omit_two=1-v.drop(top).sum()/a.drop(top).sum(),
                        best1=top[0].date(),best2=top[1].date()))
    a=pd.DataFrame(rows)
    write(a,"r224/offsets.csv")
    out=a.groupby(["candidate","comparator","metric"]).agg(original_positive=("gain",lambda s:(s>0).sum()),
        trimmed_positive=("omit_two",lambda s:(s>0).sum()),min_trim=("omit_two","min"),max_trim=("omit_two","max"))
    write(out.reset_index(),"r224/concentration.csv")
    print(out.to_string())

def extend():
    p=Path(".local/btc225.json")
    if not p.exists():
        start=int(pd.Timestamp("2026-10-01").timestamp()*1000)
        end=int(pd.Timestamp("2026-12-12").timestamp()*1000)
        url=f"https://www.deribit.com/api/v2/public/get_volatility_index_data?currency=BTC&start_timestamp={start}&end_timestamp={end}&resolution=1D"
        p.write_bytes(urllib.request.urlopen(url,timeout=30).read())
    raw=json.loads(p.read_bytes())
    assert not raw["testnet"] and raw["result"]["continuation"] is None
    v=pd.DataFrame(raw["result"]["data"],columns=["date","open","high","low","close"])
    v.index=pd.to_datetime(v.pop("date"),unit="ms")
    assert v.index.equals(pd.date_range("2026-10-01","2026-12-12")) and v.close.between(v.low,v.high).all()
    lock(v,"r225/options.json")
    old=data("BTCUSDT")
    iv=(v.close/100)**2
    assert np.allclose(iv.loc[:"2026-10-20"].values,old.same.loc["2026-10-01":"2026-10-20"].values,rtol=0,atol=1e-10)
    same=pd.concat([old.same.dropna(),iv.loc["2026-10-21":]])
    assert same.index.is_unique
    market=crosscheck(run())
    close=market[market.asset=="BTCUSDT"].set_index("day").close
    c=pd.concat([prices["BTCUSDT"],close.loc["2026-10-22":]])
    u,_=grid("BTCUSDT")
    daily=np.exp(2*pd.read_csv(local/"BTCUSDT.csv",index_col=0,parse_dates=[0]).rv)
    daily=pd.concat([daily,u.loc["2026-10-22":].sum(axis=1)])
    assert daily.index.equals(pd.date_range("2020-01-01","2026-12-12"))
    def realized(h):
        return daily.rolling(h).mean()*365
    f=pd.DataFrame(dict(target=realized(30).shift(-30),lag=realized(30),
        short=np.log(realized(7)),long=np.log(realized(90)),ret=np.log(c).diff(30),
        iv=same.shift(freq="D"),same=same),index=daily.index)
    f["end"]=f.index+pd.Timedelta(days=30)
    f["logIV"]=np.log(f.iv)
    f["recent"]=np.log(f.lag)
    f["y"]=np.log(f.target)
    return predict(f)

if __name__=="__main__":
    for folder in ("r224","r225"):
        Path(folder).mkdir(exist_ok=True)
    z=pd.read_csv(".local/r222.csv",index_col=0,parse_dates=[0,"end"])
    omission(z)
    full=extend()
    check=full[full.end<="2026-10-21"]
    assert check.index.equals(z.index)
    cols=["target","Splus","Cplus","iv","S","C","log_Splus","log_Cplus"]
    assert np.allclose(check[cols],z[cols],rtol=0,atol=1e-10)
    w=full[full.end>"2026-10-21"]
    w.to_csv(".local/r225.csv",lineterminator="\n")
    rows=[]
    for label,g in [("all",w),*w.groupby(w.index.to_period("Q"))]:
        t=pd.Timestamp.min
        sep=0
        for day,v in g.end.items():
            if day>=t:
                t=v
                sep+=1
        for m in ["iv","blend","S","C","Splus","Cplus","lag"]:
            rows.append(dict(period=str(label),model=m,n=len(g),separated=sep,first=g.index[0].date(),last=g.index[-1].date(),
                MSE=(g["log_"+m]-np.log(g.target)).pow(2).mean(),QLIKE=score(g.target,g[m]).mean()))
    a=pd.DataFrame(rows)
    print(a[a.period=="all"].to_string(index=False))
    write(a,"r225/extension.csv")
