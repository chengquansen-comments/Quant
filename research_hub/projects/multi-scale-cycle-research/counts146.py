from flow144 import ROOT,connect,prices,pd,np,gzip,json,hashlib,Path,lock,write,paired
from stress31 import sample,ridge,HAR,C

def raw(k):
    assert k in ("BTCUSDT","ETHUSDT")
    d=connect("bars")
    a=d.sql(f"""select open_time,raw_ref,quality from bars where source='binance' and market='spot'
        and symbol='{k}' and interval='1d' and adjustment='raw' order by open_time""").df()
    rows=[]
    for ref,g in a[a.quality=="PASS"].groupby("raw_ref"):
        path=ROOT/ref
        data=path.read_bytes()
        if path.suffix==".gz":
            data=gzip.decompress(data)
        assert hashlib.sha256(data).hexdigest()==path.name.split(".")[0]
        b=json.loads(data)
        assert b["request"]["symbol"]==k
        r={v[0]:v for v in b["payload"]}
        for t in g.open_time:
            v=r[t]
            rows.append(dict(day=pd.Timestamp(t,unit="ms"),q=float(v[7]),n=int(v[8]),balance=2*float(v[10])/float(v[7])-1))
    z=pd.DataFrame(rows).set_index("day").reindex(prices[k].index)
    lock(z,"r143/"+k+".json")
    x=np.log(z[["n","q"]]/z[["n","q"]].shift().rolling(28).median())
    return x
def audit(k,x):
    rows=[]
    for q,g in x.dropna().groupby(lambda t:t.to_period("Q")):
        rows.append(dict(asset=k,quarter=str(q),days=len(g),corr=g.n.corr(g.q),max_abs_n=g.n.abs().max(),
            top_n_share=g.n.pow(2).max()/g.n.pow(2).sum(),max_abs_q=g.q.abs().max(),top_q_share=g.q.pow(2).max()/g.q.pow(2).sum()))
    return rows
def forecast(k,x,lag,start="2017",stop="2024"):
    f=sample(k).join(x.shift(lag)).dropna()
    days=["d_"+str(j) for j in range(7)]
    rows=[]
    for q,g in f[(f.index>=start)&(f.end<stop)].groupby(lambda t:t.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["end","weekend","y"]].copy()
        z["last_train_end"]=tr.end.max()
        for b,c in [("HAR",HAR),("C",C)]:
            for name,extra in [("",[]),("q",["q"]),("n",["n"]),("qn",["q","n"])]:
                z[b+name]=ridge(tr,g,c+days+extra)
        rows.append(z)
    return pd.concat(rows)
def loss(z):
    return z.drop(columns=["end","weekend","y","last_train_end"]).sub(z.y,axis=0).pow(2)
def score(k,x):
    z=forecast(k,x,0)
    z1=forecast(k,x,1)
    z.to_csv(".local/r146-"+k+".csv",lineterminator="\n")
    a,lag=loss(z),loss(z1)
    yr=a.groupby(a.index.year).sum()
    day=a.groupby(z.weekend).sum()
    out=dict(id=k,asset=k,n=len(z),lag_n=len(z1),**a.mean().to_dict())
    good=len(yr)>=3
    for b in ["C","HAR"]:
        t=b+"q"
        u=b+"qn"
        def gain(v):
            return 1-v[u]/v[t]
        p=paired(a[t],a[u])
        omit=gain(yr.rsub(a.sum(),axis=1)).min()
        annual=gain(yr)
        skill=gain(a.mean())
        delayed=gain(lag.mean())
        good=good and skill>=.01 and out[u]<out[b] and (annual>0).mean()>.5 and min(omit,p["omit2"],delayed)>0 and gain(day).min()>=-.01
        out.update({b+"_gain":skill,b+"_min_year":omit,b+"_omit2":p["omit2"],b+"_lag":delayed,
            b+"_weekend":gain(day)[1.],b+"_business":gain(day)[0.],**{b+str(i):v for i,v in annual.items()}})
    out.update(skill=out["C_gain"],pass_screen=bool(good))
    return out
if __name__=="__main__":
    for folder in ["r145","r146"]:
        Path(folder).mkdir(exist_ok=True)
    info=[]
    scores=[]
    for k in ("BTCUSDT","ETHUSDT"):
        x=raw(k)
        info+=audit(k,x)
        scores.append(score(k,x))
    a=pd.DataFrame(scores)
    write(pd.DataFrame(info),"r145/activity.csv")
    write(a,"r146/scores.csv")
    print(a[["asset","n","C_gain","C_min_year","C_omit2","C_lag","HAR_gain","HAR_lag","pass_screen"]].to_string(index=False))
