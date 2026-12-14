from flow144 import ROOT,connect,pd,np,gzip,json,hashlib,Path,lock,write,prices
from venue95 import fetch
def market(k):
    d=connect("bars")
    a=d.sql(f"""select open_time,quote_volume,volume,raw_ref from bars where market='spot' and source='binance'
      and symbol='{k}USDT' and adjustment='raw' and interval='1d' and quality='PASS' order by open_time""").df()
    trades={}
    for ref,g in a.groupby("raw_ref"):
        p=ROOT/ref
        data=p.read_bytes()
        if p.suffix==".gz":
            data=gzip.decompress(data)
        assert hashlib.sha256(data).hexdigest()==p.name.split(".")[0]
        b=json.loads(data)
        assert b["request"]["symbol"]==k+"USDT"
        raw={r[0]:r for r in b["payload"]}
        for v in g.itertuples():
            line=raw[v.open_time]
            assert abs(float(line[5])-v.volume)<1e-7 and abs(float(line[7])-v.quote_volume)<1e-4
            trades[v.open_time]=int(line[8])
    a["n"]=a.open_time.map(trades)
    a["amount"]=a.quote_volume/a.n
    a.index=pd.to_datetime(a.open_time,unit="ms")
    key=k.lower()+"usd"
    t=pd.Timestamp("2025-06-30")
    chunks=[fetch((key,x)) for x in [pd.Timestamp("2026-10-21"),t,t-pd.Timedelta(days=990),t-pd.Timedelta(days=1980)]]
    b=pd.concat(chunks).sort_index()
    assert b.groupby(level=0).nunique().max().max()==1
    b=b[~b.index.duplicated()]
    lock(b,"r95/"+key+".json")
    a["cross"]=a.volume/b.volume
    return a[["quote_volume","n","amount","cross"]]

def effect():
    btc,eth=market("BTC"),market("ETH")
    a=np.log(btc/eth)
    a=a.rename(columns={"cross":"cross_difference"})
    a["btc_cross"]=np.log(btc.cross)
    a["eth_cross"]=np.log(eth.cross)
    rows=[]
    for name,last,first in [("start","2022-07-07","2022-07-09"),("stop","2023-03-21","2023-03-22")]:
        pre=a.loc[pd.date_range(end=last,periods=56)]
        post=a.loc[pd.date_range(start=first,periods=56)]
        assert np.isfinite(pre.values).all() and np.isfinite(post.values).all()
        for j in range(9):
            left,right=(pre,post) if j==0 else (pre.iloc[-j*7:][:7],post.iloc[(j-1)*7:j*7])
            for k in a.columns:
                change=right[k].mean()-left[k].mean()
                rows.append(dict(event=name,week=j,series=k,pre=left[k].mean(),post=right[k].mean(),log_change=change,ratio=np.exp(change)))
    baseline=a.loc["2022-07-09":"2023-03-21"]
    write(baseline.agg(["size","mean","median"]).reset_index(),"r165/active.csv")
    b=pd.DataFrame(rows)
    write(b,"r165/contrasts.csv")
    print(b[b.week==0][["event","series","ratio"]].to_string(index=False))

def loss():
    a=pd.read_csv(".local/r146-BTCUSDT.csv",index_col=0,parse_dates=[0])
    inside=a.index.to_series().between("2022-07-08","2023-04-18")
    groups={"all":a,"overlap":a[inside],"outside":a[~inside],"before":a.loc[:"2022-07-07"],
        "after":a.loc["2023-04-19":],"full_fee_waiver":a.loc["2022-08-06":"2023-03-21"]}
    rows=[]
    for group,g in groups.items():
        for model in ("C","HAR"):
            l=(g[model]-g.y).pow(2)
            r=(g[model+"q"]-g.y).pow(2)
            rows.append(dict(subset=group,model=model,n=len(g),loss=l.mean(),with_q=r.mean(),gain=1-r.sum()/l.sum(),sum_gain=(l-r).sum()))
    b=pd.DataFrame(rows)
    write(b,"r166/decomposition.csv")
    print(b[b.model=="C"].to_string(index=False))
if __name__=="__main__":
    for k in ("r165","r166"):
        Path(k).mkdir(exist_ok=True)
    effect()
    loss()
