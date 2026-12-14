from direct import direct,pd,np,Path,panel
from opening29 import bars,touch
from signals21 import fit,write
from validate30 import paired

def states(d,j):
    y,_=direct()
    ix=d.index.to_series()
    fee=(d.close.shift()*ix.diff().dt.days*.05/365).fillna(0).cumsum()
    level=d.close.shift(j)*1.15
    paid=fee-fee.shift(j)
    safe=(1.00036*d.high+fee).rolling(j).max()<level+fee.shift(j)
    future=(1.00036*d.high+fee).rolling(5-j).max().shift(j-5)
    active=safe&future.notna()
    fixed=(future>=level+fee.shift(j))
    reset=(future>=d.close*1.15+fee)
    assert y.shift(j)[active].eq(fixed[active]).all()
    distance=np.log((level-paid)/(1.00036*d.close))
    assert distance[active].gt(0).all()
    f,_=panel("inverse",distance)
    f=f.assign(origin=ix.shift(j),end=ix.shift(j-5),y=fixed.astype(float),reset=reset.astype(int))
    f["z"]=f.x/(f.v*np.sqrt(5-j))
    return f.loc[active]
def predict(f,first="2016",stop="2023"):
    f=f[f.end<stop].dropna()
    b=["t","dd","v","down","ew"]
    models=dict(U=[],B=b,Down=["down"],EWMA=["ew"],S=["x"],C=b+["x"],Splus=["x","z"],Cplus=b+["x","z"])
    out=[]
    for q,g in f[f.index>=first].groupby(lambda d:d.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<500:
            continue
        assert tr.end.max()<q.start_time
        z=g[["origin","end","y"]].copy()
        z["n_train"]=len(tr)
        for k,cols in models.items():
            z[k]=fit(tr[cols].values,tr.y.values,g[cols].values)
        out.append(z)
    return pd.concat(out)
def score(z,j):
    keep=[]
    cutoff=pd.Timestamp.min
    for t,g in z.iterrows():
        if g.origin>=cutoff:
            keep.append(g.y)
            cutoff=g.end
    a=z.drop(columns=["y","n_train","origin","end"]).sub(z.y,axis=0).pow(2)
    yr=a.groupby(a.index.year).sum()
    r=dict(id=f"age{j}",asset="SOXS",n=len(z),events=int(z.y.sum()),separated=len(keep),
        separated_events=int(sum(keep)),first=str(z.index[0].date()),last=str(z.index[-1].date()),**a.mean().to_dict())
    r["distance_gain"]=1-r["C"]/r["B"]
    enough=len(keep)>=100 and sum(keep)>=30 and len(yr)>=3
    ok=True
    for b in ["S","C"]:
        x=b+"plus"
        gain=1-r[x]/r[b]
        y=1-yr[x]/yr[b]
        omit=(1-(a[x].sum()-yr[x])/(a[b].sum()-yr[b])).min()
        blocks=paired(a[b],a[x])
        ok=ok and gain>=.01 and r[x]<min(r[k] for k in ["B","U","Down","EWMA"]) and (y>0).mean()>.5 and min(omit,blocks["omit2"])>0
        r.update({b+"gain":gain,b+"minyear":omit,b+"omit2":blocks["omit2"]})
        r.update({b+str(year):v for year,v in y.items()})
    r.update(skill=r["Cgain"],pass_screen=bool(ok and enough),outcome="BLOCKED" if not enough else ("EXPLORATORY" if ok else "REJECTED"))
    return r
if __name__=="__main__":
    for folder in ("r72","r73"):
        Path(folder).mkdir(exist_ok=True)
    d=bars()
    raw=touch(d,.05)
    counts=[]
    scores=[]
    for j in range(1,5):
        f=states(d,j)
        i=raw["first"].between(1,j)
        assert len(f)==len(raw)-int(i.sum()) and f.y.sum()==(raw["first"]>j).sum()
        counts.append(dict(age=j,sessions_left=5-j,alive=len(f),prior_hits=int(i.sum()),future=int(f.y.sum()),
            reset=int(f.reset.sum()),missed=int((f.y>f.reset).sum()),false=int((f.y<f.reset).sum())))
        z=predict(f)
        z.to_csv(f".local/r73-{j}.csv",lineterminator="\n")
        scores.append(score(z,j))
    a=pd.DataFrame(counts)
    b=pd.DataFrame(scores)
    write(a,"r72/reset.csv")
    write(b,"r73/scores.csv")
    print(a.to_string(index=False))
    print(b[["id","n","separated_events","distance_gain","Sgain","Cgain","Cminyear","Comit2","outcome"]].to_string(index=False))
