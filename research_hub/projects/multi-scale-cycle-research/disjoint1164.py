"""Full future windows. The probability threshold depends only on the current report."""
from disjoint1160 import pd,np,out,bond,stock
from turn422 import ridge
from predict956 import nonoverlap
from pathlib import Path
import gzip
sets={"other":["other"],"money":["policy","policy93"],"credit":["credit","demand"]}
allcols=sum(sets.values(),[])
keys=["asset","h","regime","task","source"]
def run_group(d,k):
    a=d.dropna(subset=["realized","preceding","earlier","single"]+allcols+bond+stock).copy()
    assert a.origin.is_monotonic_increasing and a.mature.is_monotonic_increasing
    s=["preceding","earlier","single"]
    c=s+bond+stock
    cols=c+allcols
    X=a[cols].to_numpy(float)
    y=a.realized.to_numpy()
    threshold=a.carry.to_numpy()
    names=["change","slower"]+(["negative"] if k=="I" else [])
    Y=np.column_stack([y,y<threshold]+([y<0] if k=="I" else []))
    n=np.searchsorted(a.mature.to_numpy(dtype="datetime64[ns]"),a.origin.to_numpy(dtype="datetime64[ns]"),side="left")
    at=np.flatnonzero(n>=60)
    moments=[]
    for i in at:
        t=n[i];v=X[:t];avg=v.mean(axis=0);sd=v.std(axis=0);sd[sd<1.e-12]=1
        z=(v-avg)/sd;f=(X[i]-avg)/sd;target=Y[:t]
        mean=target.mean(axis=0)
        r={"U":mean}
        for label,block in [("S",s),("C",c)]:
            for source,omit in [("x",[]),("joint",allcols)]+list(sets.items()):
                sel=[cols.index(q) for q in block+allcols if q not in omit]
                train=z[:,sel]
                value=mean+f[sel]@np.linalg.solve(train.T@train+4*np.eye(len(sel)),train.T@(target-mean))
                value[1:]=np.clip(value[1:],.01,.99)
                r[label+source]=value
        r["default"]=np.array([threshold[i],np.mean(y[:t]<threshold[i]),np.mean(y[:t]<0)])[:len(names)]
        moments.append(r)
    results=[]
    for j,name in enumerate(names):
        pos=np.r_[0,Y[:,j].cumsum()][n[at]]
        take=(pos>=3)&(n[at]-pos>=3) if j>0 else np.ones(len(at),bool)
        idx=at[take]
        z=a.iloc[idx][["origin","h","asset","regime","start","end","mature","rolling_target"]].copy()
        z["n_train"]=n[idx];z["last"]=pd.to_datetime(a.mature.to_numpy()[n[idx]-1])
        assert (z["last"]<z.origin).all()
        z["separate"]=nonoverlap(z.assign(origin=z.start))
        z["task"]=name;z["y"]=Y[idx,j]
        for key in moments[0]:z[key]=np.array([m[key][j] for m in moments])[take]
        results.append(z)
    return results
def assess(g,source):
    v=g.copy()
    binary=v.task.iloc[0]!="change"
    v["S"]=v["S"+source];v["C"]=v["C"+source]
    v["flat"]=.5 if binary else np.nan
    right=(v.y==1).sum() if binary else (v.y>0).sum()
    left=(v.y==0).sum() if binary else (v.y<0).sum()
    start=v.start.to_numpy(dtype="datetime64[ns]");end=v.end.to_numpy(dtype="datetime64[ns]")
    i,j=np.where(end[:,None]<start[None,:])
    times=v.origin.dt.year;last=v.mature.dt.year
    info=dict(n=len(v),years=times.nunique(),independent=v.separate.sum(),positive=right,negative=left)
    ok=len(v)>=60 and times.nunique()>=8 and v.separate.sum()>=20 and (not binary or min(right,left)>=15)
    passes=True
    simple=["U","default"]+(["flat"] if binary else [])
    for power in ([2] if binary else [2,1]):
        loss=v[["S","C","Sx","Cx"]+simple].sub(v.y,axis=0).abs().pow(power)
        avg=loss.mean()
        suffix="" if power==2 else "_mae"
        info.update({q+suffix:n for q,n in avg.items()})
        for b in ["S","C"]:
            dx=(loss[b]-loss[b+"x"]).values
            def gain(mask):
                den=loss.loc[mask,b].sum()
                return dx[np.asarray(mask)].sum()/den if den else np.nan
            t=np.argmax(dx[i]+dx[j])
            keep=~v.index.isin(v.index[[i[t],j[t]]])
            diag=dict(gain=1-avg[b+"x"]/avg[b],drop=gain(keep),clean=gain((times>2021)|(last<2020)),
                 separate=gain(v.separate),year=min(gain((times>yr)|(last<yr)) for yr in range(times.min(),last.max()+1)))
            passes &= (power==1 or diag["gain"]>=.01) and min(diag.values())>0 and avg[b+"x"]<min(avg[simple])
            info.update({b+"_"+n+suffix:v for n,v in diag.items()})
    return dict(**info,support=bool(ok),pass_screen=bool(passes and ok))
def run():
    x=pd.read_csv("r1159/panel.csv",parse_dates=["origin","mature","start","end"])
    z=pd.concat([r for k,g in x.groupby(keys[:3]) for r in run_group(g,k[0])],ignore_index=True)
    path=Path("r1161/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(z.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    records=[];joint=[]
    for k,g in z.groupby(keys[:-1]):
        info=dict(zip(keys[:-1],k))
        for src in ["joint"]+list(sets):
            records.append(dict(**info,source=src,**assess(g,src)))
        if k[3]!="change" and k[2]=="fast":
            d=g.dropna(subset=["rolling_target"])
            for a,b in [(i,j) for i in [0,1] for j in [0,1]]:
                joint.append(dict(**info,change_event=a,turn=b,n=sum(d.y.eq(a)&d.rolling_target.eq(b))))
    r=pd.DataFrame(records)
    out(r,"r1162/comparisons.csv");out(pd.DataFrame(joint),"r1164/overlap.csv")
    result=[]
    for (k,src,h,t),v in r.groupby(["asset","source","h","task"]):
        assert len(v)==2
        passed=v.pass_screen.all()
        result.append(dict(id=f"FUTURE-{k}-{src}-{h}-{t}",asset=k,source=src,h=h,task=t,n=v.n.min(),distinct=v.independent.min(),
               skill=v.C_gain.min(),best=v.C_gain.max(),passes=v.pass_screen.sum(),S_min=v.S_gain.min(),pass_screen=bool(passed),
               outcome="BLOCKED" if not v.support.all() else "EXPLORATORY" if passed else "REJECTED"))
    f=pd.DataFrame(result)
    out(f,"r1163/scores.csv")
    print(len(z),f.groupby(["asset","outcome"]).size())
    print(f[f.passes>0].to_string(index=False))
if __name__=="__main__":run()
