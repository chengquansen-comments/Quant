from calendar28 import C,HAR,data,pd,np,Path,write,ridge
from screen import fit
def sample(k,delay=0):
    f=data(k)
    if delay:
        old=f.index
        f[C]=f[C].reindex(pd.date_range(old[0],old[-1])).shift(delay).reindex(old)
        f=f.dropna()
    f["dow"]=f.end.dt.dayofweek
    return f.join(pd.get_dummies(f.dow,prefix="d",dtype=float))
def folds(f):
    e=f.loc["2024":]
    for q,g in e.groupby(e.index.to_period("Q")):
        tr=f[f.end<q.start_time]
        assert len(tr)>=500
        yield tr,g
def extended(k,d):
    f=sample(k,d)
    parts=[]
    for tr,g in folds(f):
        z=g[["y"]].copy()
        for name,cols in [("C",C),("X",C+["weekend"]),("full",C+[f"d_{i}" for i in range(7)])]:
            z[name]=ridge(tr,g,cols)
        z["type"]=g.dow.map(tr.groupby("dow").y.mean())
        parts.append(z)
    z=pd.concat(parts)
    if d==0:
        orig=pd.read_csv(".local/r30-"+k+".csv")
        assert np.allclose(z.X,orig.X,rtol=0,atol=1e-10)
    loss=z.drop(columns="y").sub(z.y,axis=0).pow(2)
    for label,a in [("all",loss),*loss.groupby(loss.index.year)]:
        b=a.mean()
        yield dict(asset=k,lag=d,year=label,n=len(a),**b.to_dict(),vs_C=1-b.X/b.C,
            vs_full=1-b.X/b.full,full_vs_C=1-b.full/b.C)
def high(k,forecast):
    parts=[]
    for tr,g in folds(sample(k)):
        cut=tr.y.quantile(.9)
        y=tr.y.ge(cut).astype(float)
        z=g[["weekend"]].copy()
        z["y"]=g.y.ge(cut).astype(float)
        z["cut"]=cut
        if forecast:
            z["U"]=y.mean()
            z["type"]=g.weekend.map(y.groupby(tr.weekend).mean())
            for name,cols in [("C",C),("X",C+["weekend"]),("HAR",HAR),("Hplus",HAR+["weekend"])]:
                z[name]=fit(tr[cols].values,y.values,g[cols].values)
        parts.append(z)
    return pd.concat(parts)
def tail(k):
    z=high(k,True)
    z.to_csv(".local/r32-"+k+".csv",lineterminator="\n")
    a=z[["C","X","HAR","Hplus","U","type"]].sub(z.y,axis=0).pow(2)
    b=a.mean()
    years=a.groupby(a.index.year).mean()
    rest=a.rolling("28D").sum().rsub(a.sum(),axis=1)
    out=dict(id=k,asset=k,n=len(z),events=int(z.y.sum()),**b.to_dict())
    counts=z.groupby([z.index.year,"weekend"]).y.sum()
    enough=bool(counts.min()>0 and counts.groupby(level=1).sum().min()>=30)
    good=True
    for name,x in [("C","X"),("HAR","Hplus")]:
        annual=1-years[x]/years[name]
        out[name+"_min28"]=(1-rest[x]/rest[name]).min()
        out[name+"_skill"]=1-b[x]/b[name]
        out.update({name+str(y):s for y,s in annual.items()})
        good=good and out[name+"_skill"]>=.01 and annual.min()>0 and b[x]<min(b.U,b.type) and out[name+"_min28"]>0
    out.update(skill=out["C_skill"],pass_screen=bool(enough and good),
               outcome="BLOCKED" if not enough else ("EXPLORATORY" if good else "REJECTED"))
    return out
if __name__=="__main__":
    for folder in ("r31","r32"):
        Path(folder).mkdir(exist_ok=True)
    keys=["BTCUSDT","ETHUSDT"]
    a=pd.DataFrame([row for k in keys for d in (0,1) for row in extended(k,d)])
    write(a,"r31/lag.csv")
    print(a[a.year=="all"].to_string(index=False))
    for k in keys:
        z=high(k,False)
        b=z.groupby([z.index.year.rename("year"),"weekend"]).y.agg(["size","sum"])
        write(b.reset_index(),f"r32/{k}-support.csv")
        print(k,b.to_string())
    a=pd.DataFrame([tail(k) for k in keys])
    write(a,"r32/scores.csv")
    print(a.to_string(index=False))
