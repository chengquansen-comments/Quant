from validate295 import assets,targets,schedule,source,ridge,pd,np,read,Path,write
from extend194 import storage,parse,archive
from extension137 import daily
def more(k):
    if k=="SOXS":
        dates=daily()[0].loc["2026-10-22":"2026-11-05"].index
        a=source()[0]
        a=a[a.day.isin(dates)]
        x=a.set_index(["day","slot"]).reindex(pd.MultiIndex.from_product([dates,range(26)]))[["o","h","l","c"]].values.reshape(-1,26,4)
        l,r=17,24
    else:
        dates=pd.bdate_range("2026-10-22","2026-12-11").difference(pd.to_datetime(["2026-11-26","2026-11-27"]))
        pr=pd.read_csv("r173/pages.csv")
        m=pr[(pr.symbol==k)&pr.month.eq("2026-10")].iloc[0]
        rows=[parse(archive(k,m.month),m.sha)]
        for v in pd.read_csv("r194/page_hashes.csv").itertuples():
            if v.asset==k and v.status=="OK":rows.append(parse(storage/f"{k}-1m-{v.period}.zip",v.sha))
        t=pd.concat(rows)
        start=(dates+pd.Timedelta(minutes=570)).tz_localize("America/New_York").tz_convert("UTC").tz_localize(None)
        ix=(start.values[:,None]+np.arange(390)*np.timedelta64(1,"m")).flatten()
        x=t[~t.index.duplicated(keep=False)].reindex(pd.DatetimeIndex(ix).tz_localize("UTC")).values.reshape(-1,390,4)
        l,r=255,360
    assert np.isfinite(x).all() and (x>0).all()
    def y(t):return np.log(np.log(t[:,:,1].max(axis=1)/t[:,:,2].min(axis=1)))
    return pd.DataFrame(dict(y=y(x[:,l:r]),whole=y(x)),index=dates)
def analyze(k,cal):
    a=pd.concat([targets(k),more(k)])
    f=a[["y"]].copy()
    for key in ["y","whole"]:
        for v,h in [(1,1),(5,4),(21,15)]:
            f[key+str(v)]=a[key].shift().rolling(v,min_periods=h).mean()
    f["scheduled"]=f.index.isin(cal).astype(float)
    f["lastmonth"]=(f.index.month%3==0).astype(float)
    extra=[]
    for tag,col in [("w",f.index.dayofweek),("bin",np.minimum((f.index.day-1)//7,3))]:
        b=pd.get_dummies(col,prefix=tag,dtype=float)
        b.index=f.index
        extra.extend(b.columns)
        f=f.join(b)
    old=pd.read_csv(f".local/r295-{k}.csv",index_col=0,parse_dates=[0])
    f=f.dropna()
    out=[]
    effects=[]
    for q,g in f.loc[old.index.min():].groupby(lambda t:t.to_period("Q")):
        tr=f[f.index<q.start_time]
        z=g[["scheduled","y"]].copy()
        both=g.iloc[[0,0]].copy()
        both["scheduled"]=[0.,1.]
        for m,market in [("S",["y"]),("C",["y","whole"])]:
            cols=[x+str(t) for x in market for t in (1,5,21)]+["lastmonth"]+extra
            z[m]=ridge(tr,g,cols)
            z[m+"x"]=ridge(tr,g,cols+["scheduled"])
            diff=np.diff(ridge(tr,both,cols+["scheduled"]))[0]
            effects.append(dict(asset=k,model=m,quarter=str(q),shift=diff,multiple=np.exp(diff)))
        out.append(z)
    allpred=pd.concat(out)
    assert old.index.equals(allpred.loc[:"2026-10-21"].index)
    assert (allpred.loc[old.index]-old[allpred.columns]).abs().max().max()<1e-12
    new=allpred[allpred.index>old.index.max()]
    new.to_csv(f".local/r297-{k}.csv",index_label="day")
    return old,new,effects
if __name__=="__main__":
    for n in (296,297):Path(f"r{n}").mkdir(exist_ok=True)
    effects=[]
    scores=[]
    events=[]
    cal=schedule()
    actual=pd.read_csv("r289/clock.csv",parse_dates=["Date"])
    actual=actual.loc[actual.Unscheduled==0,"Date"]
    for k in assets:
        old,new,m=analyze(k,cal)
        effects+=m
        for label,a in [("old",old),("new",new)]:
            for name in ["C","S"]:
                err=a[[name,name+"x"]].sub(a.y,axis=0).pow(2)
                d=err[name]-err[name+"x"]
                met=a.scheduled.eq(1)
                for day in a.index[met]:
                    events.append(dict(asset=k,sample=label,model=name,day=day.date(),contribution=d.loc[day],
                        actual_meeting=day in actual.values if label=="old" else None))
                gain=lambda x:1-x[name+"x"].sum()/x[name].sum()
                scores.append(dict(asset=k,sample=label,model=name,n=len(a),meetings=met.sum(),gain=gain(err),meeting_gain=gain(err[met]),
                    regular_gain=gain(err[~met]),meeting_contribution=d[met].sum(),total_contribution=d.sum(),
                    drop2=gain(err.drop(d[met].nlargest(2).index)) if met.sum()>2 else None))
    b=pd.DataFrame(scores)
    write(pd.DataFrame(effects),"r296/effects.csv")
    write(b,"r297/scores_by_period.csv")
    write(pd.DataFrame(events),"r297/events.csv")
    print(b[b.model=="C"].to_string(index=False))
    print(pd.DataFrame(effects).groupby(["asset","model"]).multiple.agg(["min","max"]))
