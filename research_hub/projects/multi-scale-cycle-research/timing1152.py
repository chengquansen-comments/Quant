"""TURN-STATUS 1.0. Current and future onsets are competing outcomes."""
from market1146 import pd,np,Path,out,axes,bond,stock,nonoverlap,gzip
labels=["none","current","future"]
models=["U","cond","S","W","C","F"]
bench={"W":["U","cond","S"],"C":["U","cond","S","W"],"F":["U","cond","S","W","C"]}
def dataset():
    x=pd.read_csv("r1141/labels.csv").query("why=='ok'").copy()
    for c in ["origin","start","end","mature","first","begins"]:x[c]=pd.to_datetime(x[c])
    x["kind"]=np.select([x.begins<x.start,x.y==1],["current","future"],default="none")
    x["event"]=x["first"].where(x.kind!="none")
    assert (x.kind.eq("future")==x.y.eq(1)).all()
    intervals=pd.read_csv("r1073/events.csv",parse_dates=["day","high"]).query("credit==2")
    x=x.merge(intervals[["axis","day","high"]],left_on=["axis","event"],right_on=["axis","day"],how="left",validate="many_to_one")
    assert x.loc[x.kind!="none","high"].notna().all()
    x["timing"]=np.select([x.kind.ne("current"),x.high<x.origin,x.begins>x.origin],
                          [x.kind,"already_over","later_this_month"],default="inside")
    out(x.groupby(["axis","h","watch","kind","timing"]).agg(n=("y","size"),events=("event","nunique")).reset_index(),"r1147/states.csv")
    return x.merge(pd.read_csv("r1142/inputs.csv",parse_dates=["date"]),left_on="origin",right_on="date")
def project(x):
    b=np.sort(x,axis=1)[:,::-1]
    unscaled=(b.cumsum(axis=1)-1)/np.arange(1,4)
    k=(b>unscaled).sum(axis=1)-1
    v=np.maximum(0,x-unscaled[np.arange(len(x)),k,None])
    assert np.allclose(v.sum(axis=1),1)
    return v
def predict(d,axis):
    own=["phase"+axis,"age_phase"+axis,"flag"+axis,"read"+axis]
    w=own+["watch"]
    other=[p+j for j in axes if j!=axis for p in ["read","phase","time"]]+["newM"]
    c=w+other
    cols=c+stock+bond
    X=d[cols].to_numpy(float)
    Y=d.kind.to_numpy()[:,None]==np.asarray(labels)[None,:]
    Y=Y.astype(float)
    m=d.mature.to_numpy(dtype="datetime64[ns]");o=d.origin.to_numpy(dtype="datetime64[ns]")
    n=np.searchsorted(m,o,side="left")
    counts=np.vstack([np.zeros(3),Y.cumsum(axis=0)])[n]
    at=np.flatnonzero((n>=120)&(counts.min(axis=1)>=5))
    if not len(at):return None
    size=n[at]
    assert (m[size-1]<o[at]).all() and np.isfinite(X).all()
    f=d.iloc[at][["axis","h","regime","origin","start","mature","watch","kind","event"]].reset_index(drop=True)
    f["n_train"]=size;f["last"]=pd.to_datetime(m[size-1])
    f["separate"]=nonoverlap(f.assign(end=f.mature))
    data=np.column_stack([X,Y])
    mean=data.cumsum(axis=0)[size-1]/size[:,None]
    cov=(data[:,:,None]*data[:,None,:]).cumsum(axis=0)[size-1]-size[:,None,None]*mean[:,:,None]*mean[:,None,:]
    sd=np.sqrt(np.maximum(0,np.diagonal(cov,axis1=1,axis2=2)[:,:-3]/size[:,None]))
    sd[sd<1e-9]=1
    gram=cov[:,:-3,:-3]/sd[:,:,None]/sd[:,None,:]
    covar=cov[:,:-3,-3:]/sd[:,:,None]
    current=(X[at]-mean[:,:-3])/sd
    prob={"U":mean[:,-3:]}
    mask=d.watch.values
    cond=[]
    for i in at:
        obs=Y[:n[i]][mask[:n[i]]==mask[i]]
        cond.append((obs.sum(axis=0)+1)/(len(obs)+3))
    prob["cond"]=np.stack(cond)
    for name,params in [("S",own),("W",w),("C",c),("F",cols)]:
        p=len(params)
        beta=np.linalg.solve(gram[:,:p,:p]+4*np.eye(p),covar[:,:p])
        val=mean[:,-3:]+np.einsum("ij,ijk->ik",current[:,:p],beta)
        for j in [0,len(at)-1]:
            y=Y[:size[j]];x=X[:size[j],:p];avg=x.mean(axis=0);std=x.std(axis=0);std[std<1e-12]=1
            z=(x-avg)/std
            expected=y.mean(axis=0)+(X[at[j],:p]-avg)/std@np.linalg.solve(z.T@z+4*np.eye(p),z.T@(y-y.mean(axis=0)))
            assert np.max(abs(val[j]-expected))<1e-7
        prob[name]=project(val)
    for k in models:
        f[[k+"_"+label for label in labels]]=prob[k]
    return f
def audit(v):
    truth=(v.kind.to_numpy()[:,None]==np.asarray(labels)[None,:]).astype(float)
    squared={m:(v[[m+"_"+l for l in labels]].to_numpy()-truth)**2 for m in models}
    dates=v.origin.dt.year;finish=v.mature.dt.year
    counts=v.groupby("kind").event.nunique()
    n1=counts.get("current",0);n2=counts.get("future",0)
    support=(len(v)>=60 and dates.nunique()>=8 and v.separate.sum()>=20 and min(n1,n2)>=10 and sum(v.kind=="none")>=15)
    counts=dict(n=len(v),current=n1,future=n2,none=sum(v.kind=="none"),separate=sum(v.separate),years=dates.nunique())
    for task in ["three","future"]:
        err=pd.DataFrame({k:(u.sum(axis=1) if task=="three" else u[:,2]) for k,u in squared.items()},index=v.index)
        for model,refs in bench.items():
            for ref in refs:
                delta=err[ref]-err[model]
                impact=delta.groupby(v.event).sum()
                keep=~v.event.isin(impact.nlargest(2).index)
                def gain(q):
                    den=err.loc[q,ref].sum()
                    return delta[q].sum()/den if den>1e-14 else np.nan
                value=gain(v.index)
                yearly=[gain((dates>r)|(finish<r)) for r in range(dates.min(),finish.max()+1) if ((dates>r)|(finish<r)).any()]
                tests=dict(drop=gain(keep),clean=gain((dates>2021)|(finish<2020)),ind=gain(v.separate),year=min(yearly) if yearly else np.nan)
                passed=value>=.01 and all(t>0 for t in tests.values())
                yield dict(model=model,ref=ref,task=task,**counts,support=support,gain=value,stable=passed,**tests)
def run():
    d=dataset()
    paths=[];log=[]
    for (k,h,r),v in d.groupby(["axis","h","regime"]):
        f=predict(v.sort_values("origin"),k)
        log.append(dict(axis=k,h=h,regime=r,n=len(v),score=0 if f is None else len(f)))
        if f is not None:paths.append(f)
    out(pd.DataFrame(log),"r1148/support.csv")
    z=pd.concat(paths,ignore_index=True)
    path=Path("r1148/paths.csv.gz")
    path.write_bytes(gzip.compress(z.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    records=[];tests=[]
    for (k,h,r),v in z.groupby(["axis","h","regime"]):
        meta=dict(axis=k,h=h,regime=r)
        for m in models:
            if r=="slow" and m!="F":continue
            pred=v[[m+"_"+l for l in labels]].to_numpy()
            y=(v.kind.to_numpy()[:,None]==np.asarray(labels)[None,:]).astype(float)
            per=((pred-y)**2).mean(axis=0)
            records.append(dict(**meta,model=m,n=len(v),three=per.sum(),**{l:per[i] for i,l in enumerate(labels)},
                   **{"avg_"+l:pred[:,i].mean() for i,l in enumerate(labels)},**{"rate_"+l:y[:,i].mean() for i,l in enumerate(labels)}))
        tests.extend([dict(**meta,**u) for u in audit(v) if r!="slow" or u["model"]=="F"])
    out(pd.DataFrame(records),"r1149/brier.csv")
    s=pd.DataFrame(tests)
    out(s,"r1150/comparisons.csv")
    out(s[s.ref.isin(["S","W","C"])].groupby(["axis","h","model","ref","task"]).agg(low=("gain","min"),high=("gain","max"),support=("support","min")).reset_index(),"r1151/sensitivity.csv")
    result=[]
    for (k,h,model),v in s.groupby(["axis","h","model"]):
        support=v.support.all()
        ok=support and v.stable.all()
        result.append(dict(id=f"TURN-STATUS-{k}-{h}-{model}",asset=k,h=h,model=model,n=v.n.min(),separate=v.separate.min(),
                       current=v.current.min(),future=v.future.min(),skill=v.gain.min(),best=v.gain.max(),
                       outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED",pass_screen=ok))
    result=pd.DataFrame(result)
    out(result,"r1152/scores.csv")
    print(len(z),result.groupby(["asset","outcome"]).size(),result[result.pass_screen])
if __name__=="__main__":run()
