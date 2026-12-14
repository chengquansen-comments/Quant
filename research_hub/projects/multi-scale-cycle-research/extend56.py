from archives55 import run,assets
from transfer33 import candles
from calendar28 import C,HAR,ridge,pd,np,Path,prices,panel,write
import hashlib

def crosscheck(raw):
    rows=[]
    info=[]
    for (k,stamp),(sha,items) in raw.items():
        assert sha,(k,stamp)
        for row in items:
            start=pd.Timestamp(int(row[0]),unit="us")
            assert start.normalize()==start and str(start.date()).startswith(stamp)
            assert int(row[6])-int(row[0])==86400*1000000-1
            o,h,l,c=map(float,row[1:5])
            assert 0<l<=min(o,c)<=max(o,c)<=h and h>l
            rows.append((k,start,o,h,l,c))
        info.append(dict(asset=k,stamp=stamp,sha256=sha,count=len(items)))
    fixed=Path("r55/inputs.csv")
    meta=pd.DataFrame(info)
    if fixed.exists():
        assert pd.read_csv(fixed).equals(meta)
    else:
        write(meta,fixed)
    return pd.DataFrame(rows,columns=["asset","day","open","high","low","close"])
def original(k):
    if k in ("BTCUSDT","ETHUSDT"):
        p=Path(".local/range.csv")
        assert hashlib.sha256(p.read_bytes()).hexdigest()==Path("range.sha256").read_text().strip()
        g=pd.read_csv(p,parse_dates=["day"])
        return g[g.symbol==k].set_index("day")[["high","low","close"]].reindex(prices[k].index)
    return candles(k)
def predict(a,k):
    old=original(k)
    g=a[a.asset==k].set_index("day")[["high","low","close"]]
    assert g.index.equals(pd.date_range("2026-10-01","2026-12-12"))
    overlap=old.index.intersection(g.index)
    diff=(old.loc[overlap]-g.loc[overlap]).abs().max()
    record=dict(asset=k,overlap=len(overlap),**diff.to_dict())
    if len(overlap)!=21 or diff.max()>1e-8:
        return record,None
    allbars=pd.concat([old,g[g.index>old.index[-1]]])
    assert allbars.index.equals(pd.date_range(allbars.index.min(),allbars.index.max()))
    prices[k]=allbars.close
    r=np.log(np.log(allbars.high/allbars.low))
    f=panel(k,r)[0]
    f=f.assign(today=r,mean7=r.rolling(7).mean(),mean30=r.rolling(30).mean(),
               y=r.shift(-1),end=r.index.to_series().shift(-1)).dropna()
    f["weekend"]=f.end.dt.dayofweek.ge(5).astype(float)
    days=pd.get_dummies(f.end.dt.dayofweek,prefix="d",dtype=float)
    f=f.join(days)
    tr=f[f.end<"2026-10-01"]
    te=f.loc["2026-10-01":]
    z=te[["y","weekend"]].copy()
    stage=30 if k in ("BTCUSDT","ETHUSDT") else 33
    prior=pd.read_csv(f".local/r{stage}-{k}.csv",index_col="day",parse_dates=["day"]).loc["2026-10-01":]
    assert len(prior)==20
    for b,x,u,cols in [("C","X","full",C),("HAR","Hplus","Hfull",HAR)]:
        z[b]=ridge(tr,te,cols)
        z[x]=ridge(tr,te,cols+["weekend"])
        if stage==33:
            z[u]=ridge(tr,te,cols+list(days.columns))
    cols=z.columns.difference(["weekend"])
    record["max_model_error"]=(prior[cols]-z.loc[prior.index,cols]).abs().max().max()
    assert record["max_model_error"]<1e-10
    z=z.loc["2026-10-21":]
    assert len(z)==52
    z.to_csv(".local/r56-"+k+".csv",lineterminator="\n")
    rows=[]
    for name,s,t in [("C","X","full"),("HAR","Hplus","Hfull")]:
        base,x=(name,s) if stage==30 else (s,t)
        left=(z.y-z[base]).pow(2)
        right=(z.y-z[x]).pow(2)
        gain=left-right
        j=gain.rolling(7).sum().idxmax()
        keep=(z.index>j)|(z.index<=j-pd.Timedelta(days=7))
        assert keep.sum()==45
        skills=1-right.groupby(z.weekend).sum()/left.groupby(z.weekend).sum()
        rows.append(dict(asset=k,model=name,baseline=base,candidate=x,n=len(z),weekends=int(z.weekend.sum()),
            mse=right.mean(),base_mse=left.mean(),bias=(z.y-z[x]).mean(),base_bias=(z.y-z[base]).mean(),
            skill=1-right.sum()/left.sum(),business=skills[0.],weekend=skills[1.],
            omit_week=1-right[keep].sum()/left[keep].sum(),best_week_end=j.date()))
    return record,rows
if __name__=="__main__":
    for folder in ("r55","r56"):
        Path(folder).mkdir(exist_ok=True)
    a=crosscheck(run())
    checks=[]
    scores=[]
    for k in assets:
        record,rows=predict(a,k)
        checks.append(record)
        if rows:
            scores+=rows
    print(pd.DataFrame(checks).to_string(index=False))
    write(pd.DataFrame(checks),"r55/checks.csv")
    if scores:
        b=pd.DataFrame(scores)
        write(b,"r56/extension.csv")
        print(b[["asset","model","skill","business","weekend","omit_week","bias"]].to_string(index=False))
