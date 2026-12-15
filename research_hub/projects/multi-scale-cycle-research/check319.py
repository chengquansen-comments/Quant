from decompose316 import stock,pd,np,Path,write,bars
from early315 import ROOT,read,json,hashlib
from notices307 import notices
def sources():
    ref=pd.concat([pd.read_csv(f".local/r{n}-SOXS.csv",index_col=0,parse_dates=[0]) for n in [308,309]])
    assert ref.index.is_unique and ref.index.is_monotonic_increasing
    d=ref.index
    x,_=stock(d)
    assert np.isfinite(x).all()
    prev=bars().close.shift().loc[d].values
    out=pd.DataFrame(index=d)
    for k,p in [("",x[:,0,3]),("2",x[:,1,0])]:
        out["u"+k]=np.maximum(x[:,1,1]-p,0)*1.00036/prev
        out["d"+k]=np.maximum(p-x[:,1,2],0)*1.00036/prev
    out["signed"]=(x[:,1,3]-x[:,0,3])/prev
    rows=[]
    for item in read(ROOT/"manifest.json")["pages"]:
        b=(ROOT/item["path"]).read_bytes()
        assert hashlib.sha256(b).hexdigest()==item["sha256"]
        rows+=json.loads(b)["bars"]["SOXS"]
    a=pd.DataFrame(rows).drop_duplicates()
    a.index=pd.to_datetime(a.t,utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
    u=a.loc[d+pd.Timedelta(minutes=510)]
    assert np.all(u.l<=u.h) and u.n.gt(0).all() and u.v.ge(0).all()
    out["inside"]=u.vw.between(u.l,u.h).values
    out["trades"]=u.n.values
    out["volume"]=u.v.values
    out["scheduled"]=ref.scheduled
    out["real"]=d.isin(notices().day)
    return out
if __name__=="__main__":
    Path("r319").mkdir(exist_ok=True)
    data=sources()
    measures=["d","u","d2","u2","signed"]
    rows=[]
    coverage=[]
    allv=[]
    for period,g in [("early",data.loc[:"2024"]),("late",data.loc["2025":])]:
        e=g[g.scheduled==1].index
        c=g[g.scheduled==0].index
        h=pd.Timedelta(days=7)
        t=e[(e-h).isin(c)&(e+h).isin(c)]
        controls=(t-h).append(t+h)
        for tag,idx in [("event",t),("control",controls)]:
            v=g.loc[idx]
            coverage.append(dict(period=period,group=tag,n=len(idx),unique=idx.nunique(),real=v.real.sum(),
                vwap_outside=(~v.inside).sum(),min_trades=v.trades.min(),min_volume=v.volume.min(),zero_volume=v.volume.eq(0).sum()))
        a=g.loc[t,measures]-.5*(g.loc[t-h,measures].values+g.loc[t+h,measures].values)
        allv.append(a)
        for year,w in [("all",a),*a.groupby(a.index.year)]:
            for metric in measures:
                v=w[metric]
                rows.append(dict(period=period,year=year,measure=metric,n=len(v),positive=v.gt(0).sum(),mean_bps=v.mean()*1e4,
                    median_bps=v.median()*1e4,omit2_bps=v.drop(v.nlargest(2).index).mean()*1e4,
                    top2=v.clip(lower=0).nlargest(2).sum()/v.clip(lower=0).sum() if v.gt(0).any() else None))
    pd.concat(allv).to_csv(".local/r319.csv",index_label="day")
    write(pd.DataFrame(coverage),"r319/coverage.csv")
    b=pd.DataFrame(rows)
    write(b,"r319/profile.csv")
    print(b[b.year=="all"].round(4).to_string(index=False))
    print(pd.DataFrame(coverage).to_string(index=False))
