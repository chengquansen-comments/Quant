"""Expanding event windows using mature dates, vectorized targets and independent support."""
from turn422 import pd,np,out
from pathlib import Path
groups=["event","asset","regime","h","mode"]
features=["prior21","risk21","prior5","prior63","reaction","risk5","v1","v2"]
def read():
    a=pd.read_csv(".local/windows953.csv")
    a=a[(a.status=="ok")&a["mode"].isin(["base","delay"])].dropna(subset=features).copy()
    for k in ["origin","end","mature"]:a[k]=pd.to_datetime(a[k],utc=True,format="mixed")
    assert not (a[a.h>=5].rms<=0).any()
    return a
def fit(g):
    g=g.sort_values("origin")
    n=len(g)
    begin=g.origin.to_numpy(dtype="datetime64[ns]")
    ready=g.mature.to_numpy(dtype="datetime64[ns]")
    assert np.all(ready>begin) and np.all(begin[1:]>begin[:-1]) and np.all(ready[1:]>=ready[:-1])
    eligible=np.searchsorted(ready,begin,side="left")
    risks=g.h.iloc[0]>=5
    y=g.y.to_numpy()
    targets=np.column_stack([y,(y>0).astype(float),np.log(g.rms.to_numpy())] if risks else [y,(y>0).astype(float)])
    x=g[features].to_numpy()
    rows=[];idx=[]
    for i in np.where(eligible>=30)[0]:
        count=eligible[i]
        assert count<=i and ready[count-1]<begin[i]
        v=targets[:count]
        mu=v.mean(axis=0)
        if min(v[:,1].sum(),count-v[:,1].sum())<3:continue
        train=x[:count];avg=train.mean(axis=0);std=train.std(axis=0)
        std[std<1.e-12]=1
        w=(train-avg)/std
        test=(x[i]-avg)/std
        pred=[]
        for cols in [[0,1],list(range(6)),[0,1,6,7],list(range(8))]:
            values=w[:,cols]
            beta=np.linalg.solve(values.T@values+4*np.eye(len(cols)),values.T@(v-mu))
            estimate=mu+test[cols]@beta
            estimate[1]=np.clip(estimate[1],.01,.99)
            pred.append(estimate)
        hold=np.array([0.,.5,np.log(x[i,1])][:len(mu)])
        rows.append(np.column_stack([targets[i],mu,hold]+pred))
        idx.append(i)
    if not rows:return None
    ix=np.array(idx,dtype=int)
    h=g.iloc[ix][groups+["period","origin","end","mature","side"]].copy()
    h["n_train"]=eligible[ix];h["last"]=pd.to_datetime(ready[eligible[ix]-1],utc=True)
    h["separate"]=nonoverlap(h)
    values=np.stack(rows)
    outputs=[]
    for lab,col in zip(["return","direction","risk"],range(values.shape[1])):
        f=h.copy()
        f["measure"]=lab
        f[["truth","U","hold","S","C","Sx","Cx"]]=values[:,col,:]
        outputs.append(f)
    return outputs
def nonoverlap(d):
    first=d.origin.to_numpy(dtype="datetime64[ns]")
    last=d.end.to_numpy(dtype="datetime64[ns]")
    used=np.zeros(len(d),dtype=bool)
    prior=np.datetime64("1900-01-01")
    for i in np.argsort(last,kind="stable"):
        if first[i]>=prior:
            prior=last[i];used[i]=True
    return used
def run():
    data=read()
    rows=[];counts=[]
    for values,g in data.groupby(groups,sort=False):
        record=fit(g)
        if record:rows.extend(record)
        counts.append(dict(zip(groups,values),ready_inputs=len(g),predicted=len(record[0]) if record else 0))
    d=pd.concat(rows,ignore_index=True)
    assert (d["last"]<d.origin).all()
    out(pd.DataFrame(counts),"r954/eligible.csv")
    out(d,".local/path956.csv")
    for i,name in [(954,"return"),(955,"direction"),(956,"risk")]:
        v=d[(d.measure==name)&(d["mode"]=="base")].copy()
        # Full paths kept locally. Aggregate evidence and a pinned comparison subset are published.
        cols=["event","asset","regime","h","period","origin","mature","last","n_train","side","separate","truth","U","hold","S","C","Sx","Cx"]
        path=Path(f"r{i}/origins.csv.gz")
        path.parent.mkdir(exist_ok=True)
        import gzip
        path.write_bytes(gzip.compress(v[cols].to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
        print(i,len(v),path.stat().st_size,flush=True)
if __name__=="__main__":run()
