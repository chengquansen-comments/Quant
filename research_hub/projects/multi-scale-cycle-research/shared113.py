from signals21 import pd,np,Path,write,prices
def common():
    g={}
    shared=None
    for r in ["r92","r96","r111"]:
        a=pd.read_csv(f".local/{r}-BTCETHUSDT.csv",parse_dates=["day","end","last_train_end"],index_col="day")
        assert a.index.is_unique and a.index.is_monotonic_increasing
        assert (a.last_train_end<a.index.to_period("Q").start_time).all()
        assert (a.end-a.index).dt.days.eq(7).all()
        shared=a.index if shared is None else shared.intersection(a.index)
        g[r]=a
    c=prices["BTCUSDT"]/prices["ETHUSDT"]
    y=c.shift(-7).gt(c).loc[shared].astype(float)
    checks=[]
    for k,a in g.items():
        z=a.loc[shared].copy()
        assert y.equals(z.y)
        checks.append(dict(study=k,original=len(a),common=len(z),positives=int(z.y.sum()),
            first=z.index[0].date(),last=z.index[-1].date(),min_train=z.n_train.min(),max_train=z.n_train.max(),
            first_U=z.U.iloc[0],first_B=z.B.iloc[0]))
        z["half"]=.5
        g[k]=z
    u=pd.concat([a.U for a in g.values()],axis=1)
    print("max U spread",u.max(axis=1).sub(u.min(axis=1)).max())
    write(pd.DataFrame(checks),"r112/intervals.csv")
    return g
def compare(k,a):
    cols=["U","half","B","T","TD","TDV","Down","EWMA"]
    rows=[]
    components=[]
    phase=(a.index-a.index.min()).days%7
    for key,z in [("all",a),*a.groupby(a.index.year),*[("phase"+str(j),a[phase==j]) for j in range(7)]]:
        e=z[cols+["X"]].sub(z.y,axis=0)
        loss=e.pow(2)
        excess=loss.B.mean()-loss.U.mean()
        bias=e.B.mean()**2-e.U.mean()**2
        rest=e.B.var(ddof=0)-e.U.var(ddof=0)
        assert abs(excess-bias-rest)<1e-12
        components.append(dict(study=k,slice=key,n=len(z),base=loss.B.mean(),historical=loss.U.mean(),candidate=loss.X.mean(),
            excess=excess,bias_sq_diff=bias,centered_diff=rest,
            skill_B=1-loss.X.mean()/loss.B.mean(),skill_U=1-loss.X.mean()/loss.U.mean(),skill_half=1-loss.X.mean()/.25))
        for name in cols:
            diff=loss[name]-loss.X
            rows.append(dict(study=k,slice=key,base=name,n=len(z),brier=loss[name].mean(),
                delta=diff.mean(),skill=1-loss.X.sum()/loss[name].sum(),wins=(diff>0).sum(),ties=diff.eq(0).sum()))
    return components,rows
if __name__=="__main__":
    for f in ["r112","r113"]:
        Path(f).mkdir(exist_ok=True)
    groups=common()
    components=[]
    rows=[]
    for k,g in groups.items():
        a,b=compare(k,g)
        components+=a
        rows+=b
    c=pd.DataFrame(components)
    write(c,"r113/components.csv")
    write(pd.DataFrame(rows),"r113/paired.csv")
    print(c[c["slice"]=="all"].to_string(index=False))
    print(c[c["slice"].astype(str).str.startswith("phase")].groupby("study")[["skill_B","skill_U","skill_half"]].agg(lambda t:(t>0).sum()))
