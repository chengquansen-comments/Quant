from meeting292 import markets,prepare,archive,parse,local,prices,np,pd,Path,read,write,lock
from sip67 import HALF,source
from policy35 import schedule
from calendar28 import ridge
from update import put
from validate250 import block
assets=["BTCUSDT","ETHUSDT","SOXS"]
def targets(k):
    d=prices["SOXX"].loc["2020":].index.difference(HALF)
    if k=="SOXS":
        a,info=source()
        assert info["manifest"]==read("r66/checks.json")["manifest"]
        a=a[a.day.isin(d)]
        slots=26
        idx=pd.MultiIndex.from_product([d,range(slots)])
        x=a.set_index(["day","slot"]).reindex(idx)[["o","h","l","c"]].values.reshape(len(d),slots,4)
        lo,hi=17,24
    else:
        ref=pd.read_csv(local/(k+".csv"),index_col=0,parse_dates=[0])
        lock(ref,"r174/"+k+".json")
        t=(d+pd.Timedelta(minutes=570)).tz_localize("America/New_York").tz_convert("UTC").tz_localize(None)
        idx=pd.DatetimeIndex((t.values[:,None]+np.arange(390)*np.timedelta64(1,"m")).flatten()).tz_localize("UTC")
        buf=[]
        for row in pd.read_csv("r173/pages.csv").itertuples():
            if row.symbol==k:
                a=parse(archive(k,row.month),row.sha)
                buf.append(a[a.index.isin(idx)])
        a=pd.concat(buf)
        x=a[~a.index.duplicated(keep=False)].reindex(idx).values.reshape(len(d),390,4)
        x[ref.rv.reindex(d).isna().values]=np.nan
        lo,hi=255,360
    ok=np.isfinite(x).all(axis=(1,2))&(x>0).all(axis=(1,2))
    def measure(v):
        r=np.log(v[:,:,1].max(axis=1)/v[:,:,2].min(axis=1))
        return np.log(np.where(ok&(r>0),r,np.nan))
    return pd.DataFrame(dict(y=measure(x[:,lo:hi]),whole=measure(x)),index=d)
def forecast(k,cal):
    a=targets(k)
    f=a[["y"]].copy()
    for name in ("y","whole"):
        for n,minimum in [(1,1),(5,4),(21,15)]:
            f[name+str(n)]=a[name].shift().rolling(n,min_periods=minimum).mean()
    w=pd.get_dummies(f.index.dayofweek,prefix="dow",dtype=float)
    m=pd.get_dummies(np.minimum((f.index.day-1)//7,3),prefix="bin",dtype=float)
    w.index=m.index=f.index
    f=f.join(w).join(m)
    f["lastmonth"]=(f.index.month%3==0).astype(float)
    f["scheduled"]=f.index.isin(cal).astype(float)
    s=["y1","y5","y21","lastmonth"]+list(w.columns)+list(m.columns)
    c=s+["whole1","whole5","whole21"]
    f=f.dropna()
    out=[]
    for q,g in f.groupby(f.index.to_period("Q")):
        tr=f[f.index<q.start_time]
        if len(tr)<500:continue
        z=g[["y","scheduled"]].copy()
        z["U"]=tr.y.mean()
        z["W"]=tr.groupby(tr.index.dayofweek).y.mean().reindex(g.index.dayofweek).values
        z["A"]=g.scheduled.map(tr.groupby("scheduled").y.mean())
        z["last"]=tr.index.max()
        z["n_train"]=len(tr)
        for name,feat in [("S",s),("C",c)]:
            z[name]=ridge(tr,g,feat)
            z[name+"x"]=ridge(tr,g,feat+["scheduled"])
        out.append(z)
    z=pd.concat(out)
    assert z.notna().all(axis=None)
    return z
def assess(z):
    cols=["U","W","A","S","C","Sx","Cx"]
    e=z[cols].sub(z.y,axis=0).abs()
    loss=e.pow(2)
    met=z.scheduled.eq(1)
    fail=[]
    tests={}
    if loss.Cx.mean()>=loss[cols[:5]].mean().min():fail.append("benchmarks")
    for m in ("S","C"):
        def gain(x):return 1-x[m+"x"].sum()/x[m].sum()
        delta=loss[m]-loss[m+"x"]
        s=np.convolve(delta,np.ones(28),"valid")
        i=np.argmax(np.maximum.accumulate(s[:-28])+s[28:])+28
        j=np.argmax(s[:i-27])
        drop=gain(loss.drop(loss.index[np.r_[i:i+28,j:j+28]]))
        trim=gain(loss.drop(delta[met].nlargest(2).index))
        annual={str(y):gain(g) for y,g in loss.groupby(loss.index.year)}
        omit=min(gain(loss[loss.index.year!=int(y)]) for y in annual)
        positive=np.mean(np.array(list(annual.values()))>0)
        if gain(loss)<.01:fail.append(m+"-gain")
        if min(gain(e),drop,trim,omit,gain(loss[met]))<=0:fail.append(m+"-robust")
        if gain(loss[~met])<-.01:fail.append(m+"-ordinary")
        if positive<=.5:fail.append(m+"-years")
        for l in [28,84,3,6]:
            subset=loss[met] if l<10 else loss
            p=block((subset[m]-subset[m+"x"]).values,l)["raw"]
            adj=min(1.,24*p)
            if adj>.05:fail.append(m+"-"+str(l))
            tests[m+"_"+str(l)]=dict(skill=gain(subset),raw=p,adjusted=adj,mae=gain(e),ordinary=gain(loss[~met]),
                delta_meetings=delta[met].sum(),delta_others=delta[~met].sum(),drop=drop,omit=omit,trim=trim,annual=annual)
    status="BLOCKED" if met.sum()<30 or len(annual)<3 else ("REJECTED" if fail else "HISTORICAL_LIMITED")
    return dict(freeze="3fe6d856d298b9711bcc1f0925942de739e94e48",status=status,n=len(z),meetings=int(met.sum()),
        first=str(z.index.min().date()),last=str(z.index.max().date()),failure=fail,loss=loss.mean().to_dict(),tests=tests)
if __name__=="__main__":
    Path("r295").mkdir(exist_ok=True)
    cal=schedule()
    out={}
    for k in assets:
        z=forecast(k,cal)
        z.to_csv(f".local/r295-{k}.csv",index_label="day")
        a=assess(z)
        out[k]=a
        print(k,a["n"],a["meetings"],a["status"],a["failure"],flush=True)
        print({name:(round(x["skill"],4),round(x["adjusted"],4)) for name,x in a["tests"].items()},flush=True)
    put("r295/results.json",out)
