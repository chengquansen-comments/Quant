from calendar341 import build,prices,Path,pd,np,write
from clock51 import C,HAR,panel,ridge
def forecast(k,meta):
    c=prices[k]
    r=np.log(c).diff().abs()
    f=panel(k,r)[0][["t","v","dd","down","ew"]]
    f=f.assign(today=r,mean7=r.rolling(7).mean(),mean30=r.rolling(30).mean(),y=r.shift(-1))
    f=f.join(meta[["event","fed","end","two"]],how="inner")
    f=f[f.two].dropna()
    f["dow"]=f.end.dt.dayofweek
    d=pd.get_dummies(f.dow,prefix="d",dtype=float)
    a=f.join(d)
    rows=[]
    for q,g in a.groupby(a.index.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:continue
        z=g[["y","end","event","fed"]].copy()
        z["last"]=tr.end.max()
        z["n_train"]=len(tr)
        z["U"]=tr.y.mean()
        z["weekday"]=g.dow.map(tr.groupby("dow").y.mean())
        z["type"]=g.event.map(tr.groupby("event").y.mean())
        for tag,cols in [("C",C),("HAR",HAR)]:
            for label,extra in [("0",[]),("",["fed"]),("x",["fed","event"])]:
                names=cols+list(d.columns)+extra
                assert (tr[names].std(ddof=0)>0).all()
                z[tag+label]=ridge(tr,g,names)
        rows.append(z)
    return pd.concat(rows)
def assess(k,z):
    cols=["U","type","weekday","HAR0","C0","HAR","C","HARx","Cx"]
    err=z[cols].sub(z.y,axis=0).abs()
    a=err.pow(2)
    avg=a.mean()
    ok=avg.Cx<avg[cols[:-2]].min()
    scheduled=z.event.eq(1)
    r=dict(asset=k,id=k,n=len(z),first=z.index.min().date(),last=z.index.max().date(),events=scheduled.sum(),**avg.to_dict())
    for m in ["C","HAR"]:
        def gain(g):return 1-g[m+"x"].sum()/g[m].sum()
        delta=a[m]-a[m+"x"]
        v=np.convolve(delta,np.ones(28),"valid")
        i=np.argmax(np.maximum.accumulate(v[:-28])+v[28:])+28
        j=np.argmax(v[:i-27])
        trim=gain(a.drop(a.index[np.r_[i:i+28,j:j+28]]))
        peak=gain(a.drop(z.y.nlargest(3).index))
        event=gain(a[scheduled])
        regular=gain(a[~scheduled])
        top=gain(a.drop(delta[scheduled].nlargest(2).index))
        years={str(y):gain(b) for y,b in a.groupby(a.index.year)}
        omit=min(gain(a[a.index.year!=int(y)]) for y in years)
        ok=ok and gain(a)>=.01 and min(omit,trim,peak,top,event,gain(err))>0 and regular>=-.01 and np.mean([v>0 for v in years.values()])>.5
        r.update({m+"_gain":gain(a),m+"_omit":omit,m+"_trim":trim,m+"_top":top,m+"_event":event,
            m+"_ordinary":regular,m+"_peak":peak,m+"_mae":gain(err),**{m+y:v for y,v in years.items()}})
    support=len(years)>=3 and scheduled.sum()>=30
    r.update(skill=r["C_gain"],pass_screen=bool(ok and support),outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED")
    return r
if __name__=="__main__":
    meta=build()
    for n,keys in [(342,["BTC20USDT","Z2ALTUSDT"]),(343,["RATIOUSDT"])]:
        Path(f"r{n}").mkdir(exist_ok=True)
        rows=[]
        for k in keys:
            g=forecast(k,meta)
            g.to_csv(f".local/r{n}-{k}.csv",index_label="day")
            rows.append(assess(k,g))
        x=pd.DataFrame(rows)
        write(x,f"r{n}/scores.csv")
        print(x[["asset","n","events","C_gain","HAR_gain","C_omit","C_trim","C_event","C_ordinary","C_mae","outcome"]].to_string(index=False))
