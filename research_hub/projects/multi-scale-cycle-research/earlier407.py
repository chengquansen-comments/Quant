from index404 import inputs,pd,np,Path,labels,rolling,first,write
from opening29 import touch
from screen import panel,prices,hashlib,json
from volume236 import separate
import gzip
def legacy():
    p=Path("H:/Quant/data/local/ai_all_weather/market/raw/SOXX.json.gz")
    b=gzip.decompress(p.read_bytes())
    assert hashlib.sha256(b).hexdigest()=="0f2e83b91ce6621d1b6ff97112bdbb5cad48be0ba756a113590ccd8622b61f89"
    o=json.loads(b)["chart"]["result"][0]
    a=pd.DataFrame(o["indicators"]["quote"][0],index=pd.to_datetime(o["timestamp"],unit="s").normalize())
    assert a.index.is_unique and a.index.is_monotonic_increasing
    assert a.index.dayofweek.max()<5 and a.index[0]==pd.Timestamp("2001-07-13")
    assert a.gt(0).all(axis=None) and a.open.between(a.low,a.high).all() and a.close.between(a.low,a.high).all()
    return a
def make(s):
    c=s.close
    daily=rolling((1-3*c.pct_change()).iloc[1:])
    peak=rolling((1-3*(s.low/c.shift()-1)).iloc[1:])
    assert min(daily.min(),peak.min())>0
    risk=np.c_[np.ones(len(daily)),daily.cumprod(1)[:,:-1]]
    fees=.05/365*rolling(c.index.to_series().diff().dt.days.iloc[1:])
    v=risk*peak*1.00036+(risk*fees).cumsum(1)-1
    return pd.DataFrame(dict(proxy=first(v>=.15),severity=v.max(1)),index=s.index[:-5])
def compare():
    a=legacy()
    t,d=inputs()
    x=a.loc[t.index[0]:t.index[-1]]
    assert x.index.equals(t.index)
    original=labels()
    rows=[]
    for k in ["open","low","high","close"]:
        ratio=t[k]/x[k]
        diff=abs(ratio/3-1)*1e4
        rows.append(dict(field=k,n=len(ratio),median_scale=ratio.median(),over_one_bp=(diff>1).sum(),
            peak_bp=diff.max(),peak=diff.idxmax().date()))
    comparisons=[]
    for name,b in [("legacy",make(x)),("primary",make(t))]:
        assert b.index.equals(original.index)
        truth=original.actual.gt(0)
        v=b.proxy.gt(0)
        comparisons.append(dict(version=name,n=len(v),hits=v.sum(),missed=(truth&~v).sum(),false=(~truth&v).sum(),
            timing=(truth&v&b.proxy.ne(original.actual)).sum(),source_disagreement=(b.proxy!=original.replica).sum(),
            source_max=abs(b.severity-original.replica_loss).max()))
    return pd.DataFrame(rows),pd.DataFrame(comparisons)
cols=["t","dd","v","down","ew"]
def frames():
    x=legacy().loc[:"2016-10-12"]
    t,d=inputs()
    old=make(x)
    y=touch(d,.05)
    result=[]
    for key,ticker,v in [("early",x,old.proxy),("real",t,y["first"])]:
        prices[key]=ticker.close
        base=panel(key,ticker.close)[0][cols]
        base["y"]=v.gt(0).astype(float)
        base["end"]=ticker.index.to_series().shift(-5)
        base["length"]=(base.end-base.index).dt.days
        base["hit"]=pd.NaT
        ok=v[v>0]
        base.loc[ok.index,"hit"]=ticker.index[ticker.index.get_indexer(ok.index)+ok.to_numpy()]
        base["phase"]=np.arange(len(base))%5
        if key=="real":
            prices["actual_inv"]=1/d.close
            m=panel("actual_inv",d.close)[0][cols]
            base=base.join(m.add_prefix("inv_"))
        result.append(base.iloc[63:].dropna(subset=cols+["y","end"]))
    assert result[0].end.max()<t.index.min()
    return result
if __name__=="__main__":
    for n in (406,407):Path(f"r{n}").mkdir(exist_ok=True)
    b,c=compare()
    write(b,"r406/units.csv")
    write(c,"r406/source.csv")
    print(b.to_string(index=False),c.to_string(index=False),sep="\n")
    rows=[]
    for label,f in zip(["synthetic","actual"],frames()):
        for era,g in [("all",f),*f.groupby(f.index.year),*[("phase"+str(k),a) for k,a in f.groupby("phase")]]:
            u=separate(g)
            rows.append(dict(source=label,period=era,n=len(g),events=int(g.y.sum()),unique_hit=g.hit.nunique(),
                first=g.index.min().date(),last=g.index.max().date(),max_span=g.length.max(),
                separated=len(u),positives=int(u.y.sum()),avg_vol=g.v.mean(),rate=g.y.mean()))
    a=pd.DataFrame(rows)
    write(a,"r407/labels.csv")
    print(a[(a.period=="all")|a.period.eq(2008)].to_string(index=False))
