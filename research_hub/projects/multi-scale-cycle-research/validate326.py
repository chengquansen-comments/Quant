from same325 import changes,pd,np,Path,write
from screen import fit
from update import put
from validate250 import block
from same324 import ROOT,json
def raw():
    m=json.loads((ROOT/"manifest.json").read_bytes())
    t=pd.read_csv(".local/r324.csv",parse_dates=[0],index_col=0).loc[:m["scope"][1]].copy()
    for k in ("BTCUSDT","ETHUSDT"):t[k]=changes(k,t.index)
    return t
def estimate(t,k):
    ok=t[["BTCUSDT","ETHUSDT","SOXS","SOXL","SPY"]].notna().all(axis=1)
    f=t[["scheduled"]].copy()
    f["y"]=(.5-.5*np.sign(t.SOXS*t[k])).where(ok)
    for n,v in [(21,15),(63,45)]:
        f[str(n)]=f.y.shift().rolling(n,min_periods=v).mean()
    for key in ["SOXS",k]:
        f[key]=t[key].abs().where(ok).shift().rolling(21,min_periods=15).mean()
    f["quarter"]=(f.index.month%3==0).astype(float)
    s=["21","63"]
    c=s+[k,"SOXS","quarter"]
    for label,v in [("weekday",f.index.dayofweek),("bin",np.minimum((f.index.day-1)//7,3))]:
        a=pd.get_dummies(v,prefix=label,dtype=float)
        a.index=f.index
        f=f.join(a)
        c+=list(a.columns)
    f=f.dropna()
    rows=[]
    for q,g in f.groupby(f.index.to_period("Q")):
        tr=f[f.index<q.start_time]
        if len(tr)<500:continue
        z=g[["y","scheduled"]].copy()
        z["U"]=tr.y.mean()
        z["A"]=g.scheduled.map(tr.groupby("scheduled").y.mean())
        z["H"]=.5
        for name,cols in [("S",s),("C",c)]:
            for tag,v in [("",cols),("x",cols+["scheduled"])]:
                z[name+tag]=fit(tr[v].values,tr.y.values,g[v].values)
        z["last"]=tr.index.max()
        z["n_train"]=len(tr)
        rows.append(z)
    return pd.concat(rows)
def audit(z):
    met=z.scheduled.eq(1)
    cols=["U","A","H","S","C","Sx","Cx"]
    a=z[cols].sub(z.y,axis=0).pow(2)
    y=z.loc[met,"y"]
    tests={}
    errs=[]
    if a.Cx.mean()>=a[cols[:5]].mean().min():errs.append("benchmarks")
    for name in ["S","C"]:
        def gain(g):return 1-g[name+"x"].mean()/g[name].mean()
        d=a[name]-a[name+"x"]
        by={str(yr):gain(g) for yr,g in a.groupby(a.index.year)}
        omit=min(gain(a[a.index.year!=int(i)]) for i in by)
        drop=gain(a.drop(d[met].nlargest(2).index))
        sums=np.convolve(d,np.ones(28),"valid")
        j=np.argmax(np.maximum.accumulate(sums[:-28])+sums[28:])+28
        i=np.argmax(sums[:j-27])
        trim=gain(a.drop(a.index[np.r_[i:i+28,j:j+28]]))
        nt=gain(a[z.y.ne(.5)])
        if gain(a)<.01:errs.append(name+"-threshold")
        if min(omit,drop,trim,nt,gain(a[met]))<=0:errs.append(name+"-stability")
        if gain(a[~met])<-.01:errs.append(name+"-regular")
        if np.mean([v>0 for v in by.values()])<=.5:errs.append(name+"-years")
        for L in (28,84,3,6):
            h=a if L>10 else a[met]
            p=block((h[name]-h[name+"x"]).values,L)["raw"]
            adj=min(1.,16*p)
            key=name+"_"+str(L)
            if adj>.05:errs.append(key)
            tests[key]=dict(skill=gain(h),adjusted=adj,p=p,annual=by,ordinary=gain(a[~met]),exclude_ties=nt,
                omit=omit,drop=drop,trim=trim)
    enough=len(by)>=3 and len(y)>=30 and min(y.eq(1).sum(),y.eq(0).sum())>=10
    return dict(freeze="6d4813376f4166e4553852125d8af8b4425fc4b6",n=len(z),meetings=len(y),positive=int(y.eq(1).sum()),
        negative=int(y.eq(0).sum()),ties=int(y.eq(.5).sum()),first=str(z.index.min().date()),last=str(z.index.max().date()),
        status="BLOCKED" if not enough else "REJECTED" if errs else "HISTORICAL_LIMITED",failures=errs,loss=a.mean().to_dict(),tests=tests)
if __name__=="__main__":
    Path("r326").mkdir(exist_ok=True)
    data=raw()
    out={}
    for coin in ["BTCUSDT","ETHUSDT"]:
        z=estimate(data,coin)
        z.to_csv(f".local/r326-{coin}.csv",index_label="day")
        out[coin]=a=audit(z)
        print(coin,a["n"],a["meetings"],a["positive"],a["negative"],a["status"],a["failures"],a["loss"])
        print(a["tests"]["C_28"])
    put("r326/results.json",out)
