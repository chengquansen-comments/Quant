"""MACRO-SPOT-INTRADAY 1.0. Score after the first complete five-minute interval only."""
from predict956 import pd,np,out,nonoverlap,Path
from effects959 import indices,variables
from intraday1111 import steps
from turn422 import ridge
import gzip
cols=["r288","v288","r12","v12","r2016","v2016","first","absolute","v1","v2"]
groups=['event','asset','h','mode']
keys=["event","asset","h","measure"]
def forecast(g):
    g=g.sort_values("origin")
    o=g.origin.to_numpy(dtype="datetime64[ns]");m=g.mature.to_numpy(dtype="datetime64[ns]")
    assert (o[1:]>o[:-1]).all() and (m[1:]>m[:-1]).all()
    n=np.searchsorted(m,o,side="left")
    ix=np.where(n>=30)[0]
    if len(ix)==0:return []
    assert (m[n[ix]-1]<o[ix]).all()
    y=g.y.to_numpy()
    Y=np.column_stack([y,(y>0).astype(float)]+([np.log(g.rms.to_numpy())] if g.h.iloc[0]>=6 else []))
    X=g[cols].to_numpy()
    assert np.isfinite(X).all() and np.isfinite(Y).all()
    mu=[];results=[]
    for i in ix:
        size=n[i]
        train=X[:size];avg=train.mean(axis=0);sd=train.std(axis=0);sd[sd<1e-12]=1
        z=(train-avg)/sd;test=(X[i]-avg)/sd;mean=Y[:size].mean(axis=0)
        mu.append(mean);est=[]
        for sel in [[0,1],list(range(8)),[0,1,8,9],list(range(10))]:
            v=z[:,sel]
            value=mean+test[sel]@np.linalg.solve(v.T@v+4*np.eye(len(sel)),v.T@(Y[:size]-mean))
            if i==ix[-1]:assert abs(value[0]-ridge(train[:,sel],Y[:size,0],X[i,sel]))<1.e-8
            value[1]=np.clip(value[1],.01,.99)
            est.append(value)
        results.append(est)
    result=np.array(results);prior=np.array(mu)
    pos=np.r_[0,Y[:,1].cumsum()][n[ix]]
    rows=[]
    for j,lab in enumerate(["return","direction","risk"][:Y.shape[1]]):
        take=(pos>=3)&(n[ix]-pos>=3) if lab=="direction" else np.ones(len(ix),bool)
        keep=ix[take]
        if not len(keep):continue
        z=g.iloc[keep][groups+["minutes","period","stamp","side","origin","end","mature"]].copy()
        z["last"]=pd.to_datetime(m[n[keep]-1],utc=True)
        z["n_train"]=n[keep]
        z["measure"]=lab;z["separate"]=nonoverlap(z)
        z["truth"]=Y[keep,j];z["U"]=prior[take,j]
        z["hold"]=[0.,.5,g.v288.to_numpy()[keep]][j]
        z[["S","C","Sx","Cx"]]=result[take,:,j]
        rows.append(z)
    return rows
def run():
    a=pd.read_csv(".local/intraday1110.csv")
    for k in ["stamp","origin","end","mature"]:a[k]=pd.to_datetime(a[k],utc=True,format="mixed")
    z=pd.concat([v for _,g in a.groupby(groups) for v in forecast(g)],ignore_index=True)
    assert z.notna().all().all() and (z["last"]<z.origin).all()
    delay={k:g for k,g in z[z["mode"]=="delay"].groupby(keys)}
    b=z[z["mode"]=="base"]
    path=Path("r1112/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(b.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    scores=[];common=[];signed=[]
    sections=pd.read_csv("r1111/segments.csv")
    first=pd.read_csv("r1109/first.csv")
    for (event,asset),v in first.groupby(["event","asset"]):
        info=dict(event=event,asset=asset)
        p=sections[(sections.event==event)&(sections.asset==asset)]
        joint=set.intersection(*[set(p[p.minutes==val].period) for val in [60,1440,10080]])
        same=v[v.period.isin(joint)]
        def record(t,w,field):
            x=w[field]
            signed.append(dict(**info,window=t,n=len(w),avg=x.mean(),median=x.median(),abs_mean=x.abs().mean(),abs_median=x.abs().median(),
               rank=w.v1.rank().corr(x.rank()),up=sum(x>0)))
        record("pre",same,"before");record("first",same,"first")
        for h,g in p[p.period.isin(joint)].groupby("minutes"):record("after5_to_"+str(h),g,"after")
    for (event,asset,metric),w in b.groupby(["event","asset","measure"]):
        labels=steps[1:] if metric=="risk" else steps
        joint=set.intersection(*[set(w[w.h==h].period) for h in labels])
        for h,v in w.groupby("h"):
            info=dict(event=event,asset=asset,h=h,minutes=h*5,measure=metric)
            result=indices(v,delay.get((event,asset,h,metric)))
            scores.append(dict(**info,**result))
            r=v[v.period.isin(joint)]
            if r.empty:continue
            loss=r[variables].sub(r.truth,axis=0).pow(2).mean()
            common.append(dict(**info,n=len(r),independent=sum(nonoverlap(r)),S_gain=1-loss.Sx/loss.S,
                              C_gain=1-loss.Cx/loss.C,**loss.to_dict()))
    s=pd.DataFrame(scores)
    assert s[["S_gain","C_gain"]+variables].notna().all().all()
    out(s,"r1113/comparisons.csv")
    out(pd.DataFrame(common),"r1114/shared.csv")
    out(pd.DataFrame(signed),"r1114/reaction.csv")
    out(s.groupby(["event","measure","outcome"]).agg(tests=("h","size"),min_n=("n","min"),max_n=("n","max"),
                       years=("years","max")).reset_index(),"r1115/coverage.csv")
    print(len(b),s.outcome.value_counts())
    print(s[s.pass_screen][keys+["S_gain","C_gain"]])
if __name__=="__main__":run()
