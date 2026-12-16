"""CREDIT-RELEASE-PATH 1.0. Separate conditioning on the other side of credit."""
from predict956 import pd,np,groups,nonoverlap,out,Path
from effects959 import indices,variables
from long978 import main
import gzip
s=["ret21","risk21","prior_s","prior_d"]
c=s+["ret63","ret252","risk63","risk252","policy","pol93","pol365"]
targets={"both":([],["supply","demand"]),"supply":(["demand"],["supply"]),"demand":(["supply"],["demand"])}
def paths(d,k):
    d=d.sort_values("origin")
    y=d.y.to_numpy();up=(y>0).astype(float)
    o=d.origin.to_numpy(dtype="datetime64[ns]");m=d.mature.to_numpy(dtype="datetime64[ns]")
    assert np.all(np.diff(m)>np.timedelta64(0,"D"))
    n=np.searchsorted(m,o,side="left")
    at=np.flatnonzero(n>=30)
    assert (m[n[at]-1]<o[at]).all()
    target=np.column_stack([y,up]+([np.log(d.rms.to_numpy())] if k[3]>1 else []))
    x=d[c+["supply","demand"]].to_numpy()
    dex={f:i for i,f in enumerate(c+["supply","demand"])}
    colsets={tuple(cols+extra) for cols in [s,c] for extra in [[],["supply"],["demand"],["supply","demand"]]}
    pred={cols:[] for cols in colsets}
    mu=[]
    for i in at:
        tr=x[:n[i]]
        avg=tr.mean(axis=0);std=tr.std(axis=0)
        std[std<1e-12]=1
        X=(tr-avg)/std
        test=(x[i]-avg)/std
        Y=target[:n[i]]
        mean=Y.mean(axis=0);mu.append(mean)
        for cols in colsets:
            ab=[dex[j] for j in cols]
            v=X[:,ab]
            b=np.linalg.solve(v.T@v+4*np.eye(len(cols)),v.T@(Y-mean))
            p=mean+test[ab]@b
            p[1]=np.clip(p[1],.01,.99)
            pred[cols].append(p)
    mu=np.array(mu)
    pos=np.r_[0,up.cumsum()][n[at]]
    outlist=[]
    for name,(condition,add) in targets.items():
        cols=["supply","demand"]
        sides=np.sign(d[add[0]].to_numpy())
        for ix,measure in enumerate(["return","direction","risk"][:target.shape[1]]):
            use=(pos>=3)&(n[at]-pos>=3) if ix==1 else np.ones(len(at),bool)
            u=at[use]
            g=d.iloc[u][groups+["origin","period","end","mature","supply","demand"]].copy()
            g["last"]=pd.to_datetime(m[n[u]-1],utc=True)
            g["n_train"]=n[u]
            g["side"]=sides[u];g["measure"]=measure;g["added"]=name
            g["truth"]=target[u,ix];g["U"]=mu[use,ix]
            g["hold"]=[0.,.5,d.risk21.to_numpy()[u]][ix]
            for lab,base in [("S",s),("C",c)]:
                g[lab]=np.array(pred[tuple(base+condition)])[use,ix]
                g[lab+"x"]=np.array(pred[tuple(base+cols)])[use,ix]
            g["separate"]=nonoverlap(g)
            outlist.append(g)
    return outlist
def run():
    d=pd.read_csv(".local/loans1010.csv")
    for col in ["origin","end","mature"]:d[col]=pd.to_datetime(d[col],utc=True,format="mixed")
    assert (d[d.h>=5].rms>0).all()
    a=pd.concat([item for k,g in d.groupby(groups) for item in paths(g,k)],ignore_index=True)
    b=a[a["mode"]=="base"].copy()
    assert (b["last"]<b.origin).all()
    path=Path("r1011/origins.csv.gz")
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(b.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    items=["asset","regime","measure","added"]
    others={k:g for k,g in a[a["mode"]=="delay"].groupby(items+["h"])}
    decisions=pd.DatetimeIndex(pd.read_csv("r976/clock.csv",parse_dates=["ready"]).query("event=='FOMC'").ready)
    scores=[];matched=[]
    for k,g in b.groupby(items):
        shared=set.intersection(*[set(g[g.h==h].period) for h in (main if k[2]!="risk" else main[1:])])
        for h,v in g.groupby("h"):
            info=dict(zip(items,k),h=h)
            result=indices(v,others[k+(h,)])
            scores.append(dict(**info,**result))
            subsets=[("shared",v[v.period.isin(shared)])]
            if h in [1,21]:
                mask=(decisions.searchsorted(v.origin,side="right")==decisions.searchsorted(v.end,side="right"))&(v.end<=decisions[-1])
                subsets.append(("no_next_policy",v[mask]))
            for scope,w in subsets:
                if not len(w):continue
                m=w[variables].sub(w.truth,axis=0).pow(2).mean()
                matched.append(dict(**info,scope=scope,n=len(w),removed=len(v)-len(w),separate=sum(nonoverlap(w)),
                        S_gain=1-m.Sx/m.S,C_gain=1-m.Cx/m.C,**m.to_dict()))
    z=pd.DataFrame(scores)
    out(z,"r1012/comparisons.csv")
    out(pd.DataFrame(matched),"r1013/common.csv")
    out(z.groupby(["measure","added","outcome"]).agg(tests=("n","size"),min_n=("n","min"),max_n=("n","max"),min_separate=("independent","min"),
        max_separate=("independent","max")).reset_index(),"r1014/coverage.csv")
    print(len(b),len(z),z.outcome.value_counts())
if __name__=="__main__":run()
