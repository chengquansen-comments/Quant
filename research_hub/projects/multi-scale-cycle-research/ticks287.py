from triangle284 import pd,np,Path,files,hashlib,frozen,write
def grid():
    meta=pd.read_csv("r284/files.csv").set_index(["asset","month"])
    days=frozen().dropna().index
    price={}
    frames={}
    for k,m,p in files():
        assert hashlib.sha256(p.read_bytes()).hexdigest()==meta.loc[(k,m),"sha"]
        a=pd.read_csv(p,header=None,usecols=[0,1,2,3,4,8])
        a.index=pd.to_datetime(a[0],unit="ms")
        frames.setdefault(k,[]).append(a[a.index.normalize().isin(days)])
    idx=(days.values[:,None]+np.arange(288)*np.timedelta64(5,"m")).flatten()
    for k,v in frames.items():
        t=pd.concat(v)
        assert t.index.equals(pd.DatetimeIndex(idx))
        price[k]=t[4].values.reshape(-1,288)
        if k=="ETHBTC":
            scaled=t[[1,2,3,4]].values.reshape(len(days),-1)*1e8
            assert abs(np.rint(scaled)-scaled).max()<1e-7
            tick=np.gcd.reduce(np.rint(scaled).astype(np.int64),axis=1)[:,None]/1e8
            count=t[8].values.reshape(-1,288).sum(1)
    s=price["ETHUSDT"]/price["BTCUSDT"]
    x=price["ETHBTC"]
    low=np.floor(s/tick)*tick
    high=low+tick
    diff=np.log(x/s)*1e4
    base=np.minimum(abs(np.log(low/s)),abs(np.log(high/s)))*1e4
    extra=abs(diff)-base
    assert extra.min()>-1e-9
    a=pd.DataFrame(dict(tick=tick[:,0],step_bps=(1e4*tick/x).mean(1),count=count,
        med=np.median(abs(diff),axis=1),mean=abs(diff).mean(1),minimum=base.mean(1),
        excess=extra.mean(1),in_steps=(abs(x-s)/tick).mean(1),signed=diff.mean(1)),index=days)
    assert (a["mean"]-a.minimum-a.excess).abs().max()<1e-12
    assert abs(np.log1p(a.med)-frozen().loc[days,"gap"]).max()<1e-10
    return a
def edges(a):
    rows=[]
    for name,first in [("start","2022-07-09"),("end","2023-03-22")]:
        y=pd.date_range(first,periods=56)
        x=y-pd.Timedelta(days=56)
        keep=x.isin(a.index)&y.isin(a.index)
        if name=="start":keep&=x!=pd.Timestamp("2022-07-08")
        for k in a:
            r=pd.DataFrame(dict(before=a[k].reindex(x).values,after=a[k].reindex(y).values,week=np.arange(56)//7))[keep]
            w=r.groupby("week").mean()
            rows.append(dict(edge=name,field=k,n=len(r),before=r.before.mean(),after=r.after.mean(),
                change=r.after.mean()-r.before.mean(),up_weeks=w.after.gt(w.before).sum(),weeks=len(w)))
    return pd.DataFrame(rows)
if __name__=="__main__":
    for n in [287,288]:Path(f"r{n}").mkdir(exist_ok=True)
    a=grid()
    b=a.groupby([a.index.year.rename("year"),"tick"]).agg(n=("med","size"),**{k:(k,"mean") for k in a if k!="tick"}).reset_index()
    write(b,"r287/grid.csv")
    c=edges(a)
    write(c,"r288/fees.csv")
    print(b.to_string(index=False))
    print(c[c.field.isin(["mean","minimum","excess","count"])].to_string(index=False))
