from signals21 import connect,prices,frame,fit,write,lock,pd,np,Path,hashlib,json
from validate30 import paired
import gzip
from update import put
coins=["BTCUSDT","ETHUSDT"]
ROOT=Path("H:/Quant/data/local/data_center")
def collect():
    d=connect("bars")
    a=d.sql("""select symbol,session,open_time,close_time,close,quote_volume,quality,raw_ref from bars
        where market='spot' and source='binance' and interval='1d' and adjustment='raw'
        and symbol in ('BTCUSDT','ETHUSDT') order by symbol,session""").df()
    frames={}
    audit=[]
    pages=[]
    for k,g in a.groupby("symbol"):
        assert not g.open_time.duplicated().any()
        active=[]
        for key,t in g.groupby("raw_ref"):
            p=ROOT/key
            blob=p.read_bytes()
            if p.suffix==".gz":
                blob=gzip.decompress(blob)
            assert hashlib.sha256(blob).hexdigest()==p.name.split(".")[0]
            b=json.loads(blob)
            assert b["request"]["symbol"]==k
            index={int(r[0]):r for r in b["payload"]}
            assert len(index)==len(b["payload"])
            pages.append(dict(asset=k,sha256=p.name.split(".")[0],selected=len(t)))
            for r in t.itertuples():
                item=index[r.open_time]
                assert len(item)==12 and r.close_time==int(item[6]) and float(item[4])==r.close
                assert np.isclose(r.quote_volume,float(item[7]),rtol=1e-12,atol=1e-8)
                ts=pd.Timestamp(r.open_time,unit="ms")
                assert ts==pd.Timestamp(r.session)
                if r.quality!="PASS":
                    continue
                assert r.close_time==r.open_time+86400000-1 and int(item[8])>0 and 0<=float(item[10])<=r.quote_volume
                active.append(dict(day=ts,q=r.quote_volume,n=int(item[8]),balance=2*float(item[10])/r.quote_volume-1))
        f=pd.DataFrame(active).set_index("day").reindex(prices[k].index)
        assert f.q.isna().equals(prices[k].isna())
        lock(f,"r143/"+k+".json")
        f["ret"]=np.log(prices[k]).diff()
        f["volume"]=np.log(f.q/f.q.shift().rolling(28).median())
        for year,z in f.groupby(f.index.year):
            audit.append(dict(asset=k,year=year,n=z.balance.count(),buy=z.balance.gt(0).sum(),sell=z.balance.lt(0).sum(),
               min_trades=z.n.min(),median_trades=z.n.median(),correlation=z.balance.corr(z.ret)))
        frames[k]=f[["balance","ret","volume"]].shift()
    write(pd.DataFrame(audit),"r143/support.csv")
    write(pd.DataFrame(pages),"r143/pages.csv")
    return frames
def walk(k,x,first="2017",stop="2024"):
    f,h=frame(k,x.balance,x.ret)
    f["volume"]=x.volume
    f=f[f.end<stop].dropna()
    b=["t","dd","v","down","ew"]
    c=b+["control","volume"]
    s=["down","control","volume"]
    designs={"U":[],"T":["t"],"TD":["t","dd"],"TDV":["t","dd","v"],"Down":["down"],"EWMA":["ew"],
             "B":b,"fast":b+["fast"],"S":s,"C":c,"Splus":s+["x"],"Cplus":c+["x"]}
    rows=[]
    for q,g in f[f.index>=first].groupby(lambda t:t.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["end","y"]].copy()
        z["n_train"]=len(tr)
        z["last_train_end"]=tr.end.max()
        for key,cols in designs.items():
            z[key]=fit(tr[cols].values,tr.y.values,g[cols].values)
        rows.append(z)
    return pd.concat(rows)
def evaluate(k,z):
    a=z.drop(columns=["end","y","n_train","last_train_end"]).sub(z.y,axis=0).pow(2)
    y=a.groupby(a.index.year).sum()
    lim=pd.Timestamp.min
    seq=[]
    for t,m in z.iterrows():
        if t>=lim:
            seq.append(m.y)
            lim=m.end
    enough=len(seq)>=100 and sum(seq)>=30 and len(y)>=3
    row=dict(id=k,asset=k,n=len(a),separated=len(seq),separated_events=int(sum(seq)),**a.mean().to_dict())
    good=row["Cplus"]<a.drop(columns=["Splus","Cplus"]).mean().min()
    for base in ["C","S"]:
        x=base+"plus"
        p=paired(a[base],a[x])
        gain=1-row[x]/row[base]
        annual=1-y[x]/y[base]
        omit=(1-(a[x].sum()-y[x])/(a[base].sum()-y[base])).min()
        good=good and gain>=.01 and min(omit,p["omit2"])>0 and (annual>0).mean()>.5 and (k!="BTCETHUSDT" or row[x]<.25)
        row.update({base+"_gain":gain,base+"_min_year":omit,base+"_omit2":p["omit2"],
            **{base+str(year):v for year,v in annual.items()}})
    row.update(skill=row["C_gain"],pass_screen=bool(enough and good),
        outcome="BLOCKED" if not enough else ("EXPLORATORY" if good else "REJECTED"))
    return row
if __name__=="__main__":
    for name in ["r143","r144"]:
        Path(name).mkdir(exist_ok=True)
    assets=collect()
    assets["BTCETHUSDT"]=assets["BTCUSDT"]-assets["ETHUSDT"]
    prices["BTCETHUSDT"]=prices["BTCUSDT"]/prices["ETHUSDT"]
    rows=[]
    for k,x in assets.items():
        z=walk(k,x)
        z.to_csv(".local/r144-"+k+".csv",lineterminator="\n")
        rows.append(evaluate(k,z))
    a=pd.DataFrame(rows)
    print(a[["asset","n","C_gain","S_gain","C_min_year","C_omit2","outcome"]].to_string(index=False))
    write(a,"r144/scores.csv")
