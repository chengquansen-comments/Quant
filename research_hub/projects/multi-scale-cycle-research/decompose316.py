from early315 import ROOT,read,pd,np,Path,write,json,hashlib,bars,active
from notices307 import events,assets,parse,archive,lock,local
def stock(dates):
    manifest=read(ROOT/"manifest.json")
    rows=[]
    for rec in manifest["pages"]:
        b=(ROOT/rec["path"]).read_bytes()
        assert hashlib.sha256(b).hexdigest()==rec["sha256"]
        rows.extend(json.loads(b)["bars"]["SOXS"])
    x=pd.DataFrame(rows).drop_duplicates()
    times=pd.to_datetime(x.t,utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
    assert times.is_unique
    x.index=times
    x.loc[~x.n.gt(0),["o","h","l","c"]]=np.nan
    v=x[["o","h","l","c"]].reindex(pd.DatetimeIndex((dates.values[:,None]+np.array([495,510])*np.timedelta64(1,"m")).flatten())).values.reshape(-1,2,4)
    return v,x.c.reindex(dates+pd.Timedelta(minutes=945)).to_numpy()
def mark(k,dates):
    raw=[]
    for row in pd.read_csv("r173/pages.csv").itertuples():
        if row.symbol!=k:continue
        a=parse(archive(k,row.month),row.sha).tz_convert("America/New_York").tz_localize(None)
        ix=a.index.hour*60+a.index.minute
        raw.append(a[((ix>=495)&(ix<525))|(ix==959)])
    a=pd.concat(raw)
    a=a[~a.index.duplicated(keep=False)]
    old=pd.read_csv(local/(k+".csv"),index_col=0,parse_dates=[0])
    lock(old,"r174/"+k+".json")
    t=(dates.values[:,None]+np.arange(495,525)*np.timedelta64(1,"m")).flatten()
    x=a.reindex(pd.DatetimeIndex(t)).values.reshape(-1,30,4)
    y=a[4].reindex(dates+pd.Timedelta(minutes=959)).to_numpy().copy()
    ok=old.rv.reindex(dates).notna().values
    x[~ok]=np.nan
    y[~ok]=np.nan
    return x,y
def bridge(x,ix):
    ref=active()
    a=bars()
    close=a.close.shift().loc[ix].values
    cost=(a.index.to_series().diff().dt.days*.05/365).loc[ix].values
    scale=1.00036/close
    u=x[:,0,3]*scale+cost-1
    h=np.maximum(0,x[:,0,1]*scale+cost-1)
    up=np.maximum(0,(x[:,1,1]-x[:,0,3])*scale)
    down=np.maximum(0,(x[:,0,3]-x[:,1,2])*scale)
    gap=h-u
    t=pd.DataFrame(dict(up=up,down=down,gap=gap,u=u,step=np.maximum(0,up-gap)),index=ix).loc[ref.index]
    assert (t.step-ref.step).abs().max()<1e-12
    t["scheduled"]=ref.scheduled
    rows=[]
    missed=pd.to_datetime(["2025-10-03","2026-02-06"])
    for name,g in [("ordinary",t[t.scheduled==0]),("event",t[t.scheduled==1]),("missed",t.loc[t.index.intersection(missed)])]:
        for key in ["up","down","gap","u","step"]:
            v=g[key]*1e4
            rows.append(dict(sample=name,field=key,n=len(v),positive=v.gt(0).sum(),mean_bps=v.mean(),median_bps=v.median(),
                max_bps=v.max(),omit2=v.drop(v.nlargest(2).index).mean()))
    p=t[t.scheduled==1].index
    ctrl=t[t.scheduled==0].index
    w=pd.Timedelta(days=7)
    p=p[(p-w).isin(ctrl)&(p+w).isin(ctrl)]
    d=t.loc[p]-.5*(t.loc[p-w].values+t.loc[p+w].values)
    for key in ["up","down","gap","u","step"]:
        v=d[key]*1e4
        rows.append(dict(sample="paired_delta",field=key,n=len(v),positive=v.gt(0).sum(),mean_bps=v.mean(),median_bps=v.median(),
            max_bps=v.max(),omit2=v.drop(v.nlargest(2).index).mean()))
    return pd.DataFrame(rows)
def raw(k,cal):
    x,cl=stock(cal.index) if k=="SOXS" else mark(k,cal.index)
    if k=="SOXS":write(bridge(x,cal.index),"r316/bridge.csv")
    t=cal.copy()
    t["gap"]=t.index.to_series().diff().dt.days
    prior=pd.Series(cl,index=t.index).shift()
    t["up"]=np.log(x[:,:,1].max(1)/prior).clip(lower=0)
    t["down"]=np.log(prior/x[:,:,2].min(1)).clip(lower=0)
    a=pd.read_csv(f".local/r307-{k}.csv",index_col=0,parse_dates=[0])
    lock(a,f"r307/{k}.json")
    ratio=np.log(x[:,:,1].max(1)/x[:,:,2].min(1))
    expected=np.log(np.where(ratio>0,ratio,np.nan))
    assert np.allclose(expected,a.y,equal_nan=True,atol=1e-12,rtol=0)
    t["y"]=a.y
    t["whole"]=a.whole
    t.loc[t.y.isna(),["up","down"]]=np.nan
    return t
if __name__=="__main__":
    for n in [316,317]:Path(f"r{n}").mkdir(exist_ok=True)
    cal=events()
    rows=[]
    for k in assets:
        t=raw(k,cal)
        t.to_csv(f".local/r317-{k}.csv",index_label="day")
        ref=pd.read_csv(f".local/r308-{k}.csv",index_col=0,parse_dates=[0])
        v=t.loc[ref.index].dropna(subset=["up","down"])
        for (flag,weekend),a in v.groupby(["scheduled",v.gap.ge(3)]):
            for side in ["up","down"]:
                z=a[side]
                rows.append(dict(asset=k,scheduled=flag,weekend_span=weekend,side=side,n=len(z),positive=z.gt(0).sum(),
                    mean_bps=z.mean()*1e4,top2=z.nlargest(2).sum()/z.sum() if z.sum()>0 else None))
    b=pd.DataFrame(rows)
    write(b,"r317/support.csv")
    print(b[b.asset=="SOXS"].to_string(index=False))
