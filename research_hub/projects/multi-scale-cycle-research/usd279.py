from get279 import tasks,pd,json,Path
from stress268 import write,assess,extend,np
from spot270 import scored,hashlib
def source(k):
    chunks={86400:[],900:[]}
    logs=[]
    for sym,step,d,end,p in tasks():
        if sym!=k:continue
        item=dict(asset=k,seconds=step,start=d.date(),last=end.date())
        logs.append(item)
        if not p.is_file():continue
        b=p.read_bytes()
        x=json.loads(b)
        assert x["pair"].lower().replace("/","")==k
        a=pd.DataFrame(x["ohlc"])
        a.index=pd.to_datetime(a.timestamp.astype("int64"),unit="s")
        a=a[["open","high","low","close","volume"]].astype(float)
        assert a.index.min()>=d and a.index.max()<end+pd.Timedelta(days=1)
        assert a.index.equals(a.index.floor(f"{step}s"))
        assert a.close.between(a.low,a.high).all() and a.open.between(a.low,a.high).all()
        item.update(sha=hashlib.sha256(b).hexdigest(),n=len(a))
        chunks[step].append(a)
    days=pd.date_range("2024-01-01","2026-12-12")
    def data(step):
        t=pd.concat(chunks[step])
        return t[~t.index.duplicated(keep=False)].sort_index()
    a=data(900).reindex(pd.date_range(days[0],periods=len(days)*96,freq="15min"))
    d=data(86400).reindex(days)
    c=a.close.values.reshape(-1,96)
    op=a.open.values.reshape(-1,96)
    live=(a.volume.values.reshape(-1,96)>0).all(axis=1)
    complete=np.isfinite(op+c).all(1)&(op>0).all(1)&(c>0).all(1)
    match=(c[:,-1]==d.close.values)
    ok=complete&match
    returns=np.diff(np.log(np.c_[op[:,0],c]),axis=1)
    returns[~ok]=np.nan
    f=pd.DataFrame(dict(complete=complete,match=match,all_live=live,valid=ok),index=days)
    return returns,f,pd.DataFrame(logs)
def paired():
    x,a,h=source("btcusd")
    y,b,i=source("ethusd")
    w=pd.concat([h,i])
    if Path("r279/pages.csv").exists():
        assert w.sha.fillna("").tolist()==pd.read_csv("r279/pages.csv").sha.fillna("").tolist()
    write(w,"r279/pages.csv")
    out=[]
    for name,d in [("BTC",a),("ETH",b)]:
        for yr,g in d.groupby(d.index.year):
            out.append(dict(asset=name,year=yr,days=len(g),incomplete=(~g.complete).sum(),
                missing_or_mismatch=(g.complete&~g.match).sum(),n=g.valid.sum(),live=(g.valid&g.all_live).sum()))
    q=pd.DataFrame(out)
    write(q,"r279/quality.csv")
    print(q.to_string(index=False))
    dot=lambda a,b:(a*b).sum(axis=1)
    with np.errstate(divide="ignore",invalid="ignore"):
        rho=dot(x,y)/np.sqrt(dot(x,x)*dot(y,y))
        z=np.arctanh(rho)
        q=.5*np.log(dot(x-y,x-y))
    f=pd.DataFrame(dict(z=z,q=q,live=a.all_live&b.all_live),index=a.index)
    return f[np.isfinite(z)&np.isfinite(q)]
if __name__=="__main__":
    Path("r279").mkdir(exist_ok=True)
    Path("r280").mkdir(exist_ok=True)
    f=paired()
    v=extend()[1]["coarse"]
    rows=[]
    for k in ["z","q"]:
        for period in ["old","recent"]:
            a=scored(k,period)
            for label,idx in [("covered",f.index),("traded",f.index[f.live])]:
                g=a[a.end.isin(idx)&a.end.isin(v.index)]
                for key,y in [("usd",f.loc[g.end,k].values),("mark15",v.loc[g.end,k].values),("mark5",g.y.values)]:
                    if len(g)>=7:rows+=assess(k,g.assign(y=y),period+"-"+label+"-"+key,0)
    z=pd.DataFrame(rows)
    write(z,"r280/labels.csv")
    print(z[z.model.eq("C")&z.version.eq("full")&z["sample"].str.endswith("usd")][["sample","target","n","gain","MAE","omit7"]].to_string(index=False))
