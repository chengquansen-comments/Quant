from notices307 import prices308,events,notices,schedule,pd,np,Path,write,read,lock,assets
from validate295 import ridge
from new297 import storage,parse,archive
def last_data(k):
    if k=="SOXS":
        return prices308(k,pd.bdate_range("2026-10-22","2026-11-05"))
    d=pd.bdate_range("2026-10-22","2026-12-11").difference(pd.to_datetime(["2026-11-26","2026-11-27"]))
    m=pd.read_csv("r173/pages.csv")
    h=m[m.symbol.eq(k)&m.month.eq("2026-10")].iloc[0]
    parts=[parse(archive(k,h.month),h.sha)]
    for v in pd.read_csv("r194/page_hashes.csv").itertuples():
        if v.asset==k and v.status=="OK":parts.append(parse(storage/f"{k}-1m-{v.period}.zip",v.sha))
    a=pd.concat(parts).tz_convert("America/New_York").tz_localize(None)
    t=d.values[:,None]+np.arange(495,960)*np.timedelta64(1,"m")
    x=a[~a.index.duplicated(keep=False)].reindex(pd.DatetimeIndex(t.flatten())).values.reshape(len(d),465,4)
    assert np.isfinite(x).all() and (x>0).all()
    def value(w):return np.log(np.log(w[:,:,1].max(1)/w[:,:,2].min(1)))
    return pd.DataFrame(dict(y=value(x[:,:30]),whole=value(x[:,75:])),index=d)
def panel(k):
    a=pd.read_csv(f".local/r307-{k}.csv",index_col=0,parse_dates=[0])
    lock(a,f"r307/{k}.json")
    x=pd.concat([a,last_data(k)])
    cal=pd.concat([notices()[["name","day","target"]],pd.read_csv("r311/next.csv",parse_dates=["published","announced"]).rename(columns=dict(published="day",announced="target"))[["name","day","target"]]])
    for name in ["jobs","cpi"]:
        c=cal[cal.name==name].set_index("day").target.sort_index()
        idx=c.index.searchsorted(x.index,side="left")-1
        assert idx.min()>=0 and (c.index[idx]<x.index).all()
        t=pd.Series(c.iloc[idx].values,index=x.index)
        x[name]=t.eq(t.index).astype(float).where(t.ge(t.index))
    x["scheduled"]=x[["jobs","cpi"]].max(axis=1,skipna=False)
    x["actual"]=x.index.isin(cal.day)
    x["fed"]=x.index.isin(schedule()).astype(float)
    x["quarter_end"]=(x.index.month%3==0).astype(float)
    assert x.loc[a.index,"scheduled"].equals(events().scheduled)
    for name in ["y","whole"]:
        for j,h in [(1,1),(5,4),(21,15)]:x[name+str(j)]=x[name].shift().rolling(j,min_periods=h).mean()
    cols=["fed","quarter_end"]
    for tag,v in [("d",x.index.dayofweek),("w",np.minimum((x.index.day-1)//7,3))]:
        b=pd.get_dummies(v,dtype=float,prefix=tag)
        b.index=x.index
        cols+=list(b.columns)
        x=x.join(b)
    price=[f"{m}{n}" for m in ["y","whole"] for n in (1,5,21)]
    return x.dropna(subset=["y"]+cols+price),cols,price
def estimates(k):
    f,cols,price=panel(k)
    out=[]
    for q,g in f.loc["2025":].groupby(lambda t:t.to_period("Q")):
        all_train=f[f.index<q.start_time]
        tr=all_train.dropna(subset=["scheduled"])
        assert len(tr)>=500
        a=g[["y","scheduled","actual"]].copy()
        valid=g.scheduled.notna()
        for m,v in [("S",price[:3]+cols),("C",price+cols)]:
            a[m]=ridge(tr,g,v)
            a[m+"x"]=a[m]
            if valid.any():a.loc[valid,m+"x"]=ridge(tr,g[valid],v+["scheduled"])
            a[m+"all"]=ridge(all_train,g,v)
        out.append(a)
    z=pd.concat(out)
    p=pd.read_csv(f".local/r309-{k}.csv",index_col=0,parse_dates=[0])
    assert p.index.equals(z.loc[:"2026-10-21"].dropna().index)
    for key in ["S","C","Sx","Cx","y"]:assert abs(z.loc[p.index,key]-p[key]).max()<1e-12
    return z
if __name__=="__main__":
    data=[]
    details=[]
    for k in assets:
        z=estimates(k)
        z.to_csv(f".local/r311-{k}.csv",index_label="day")
        for name,x in [("old",z.loc[:"2026-10-21"]),("new",z.loc["2026-10-22":])]:
            for label,g in [("all",x),("known",x.dropna()),("unknown",x[x.scheduled.isna()]),("announced",x[x.scheduled.eq(1)])]:
                if g.empty:continue
                for m in ["S","C"]:
                    l=g[[m,m+"x",m+"all"]].sub(g.y,axis=0).pow(2)
                    d=l[m]-l[m+"x"]
                    data.append(dict(asset=k,model=m,period=name,group=label,n=len(g),actual=int(g.actual.sum()),
                        original=l[m].mean(),fallback=l[m+"x"].mean(),market=l[m+"all"].mean(),skill=d.sum()/l[m].sum(),
                        vs_market=1-l[m+"x"].sum()/l[m+"all"].sum()))
                    if name=="new" and label=="announced":
                        for t in g.index:details.append(dict(asset=k,model=m,target=t.date(),delta=d.loc[t]))
    a=pd.DataFrame(data)
    write(a[a.period=="old"],"r310/fallback.csv")
    write(a[a.period=="new"],"r311/extension.csv")
    write(pd.DataFrame(details),"r311/events.csv")
    print(a[a.model=="C"].round(5).to_string(index=False))
