"""ASYNC-CYCLE-INFORMATION 1.0. Expanding models at the union of releases."""
from panel1129 import axes,pd,np,out,Path
from turn422 import ridge
from predict956 import nonoverlap
import gzip
from itertools import chain
flags=["flag"+k for k in axes]
s=["r21","v21"]+flags
c=s+["r63","v63","r252","v252"]+["old"+k for k in axes]+["oldDemand","previous_action"]+["age"+k for k in axes]
changes={k:["diff"+k]+(["diffDemand"] if k=="C" else []) for k in axes}
delta=list(chain(*changes.values()))
keys=["asset","clock","mode","h"]
def block(d):
    o=d.origin.to_numpy(dtype="datetime64[ns]");m=d.mature.to_numpy(dtype="datetime64[ns]")
    assert (m[1:]>m[:-1]).all() and (o[1:]>o[:-1]).all()
    n=np.searchsorted(m,o,side="left")
    at=np.where(n>=120)[0]
    if not len(at):return
    assert (m[n[at]-1]<o[at]).all()
    risk=d.h.iloc[0]>=5 and not (d.asset.iloc[0]=="DGS2" and d.h.iloc[0]==5)
    z=d.iloc[at][keys+["date","which","origin","end","mature","more","simultaneous","v21"]+flags+delta].copy()
    z["last"]=pd.to_datetime(m[n[at]-1],utc=True);z["n_train"]=n[at]
    cols=c+delta
    X=d[cols].to_numpy(dtype=float)
    Y=d.y.to_numpy()[:,None]
    if risk:Y=np.column_stack([Y,np.log(d.risk.to_numpy())])
    assert np.isfinite(X).all() and np.isfinite(Y).all()
    for k in axes:z["seen"+k]=d["flag"+k].to_numpy().cumsum()[n[at]-1]
    raw=np.column_stack([X,Y])
    mean=raw.cumsum(axis=0)[n[at]-1]/n[at,None]
    M=np.cumsum(raw[:,:,None]*raw[:,None,:],axis=0)[n[at]-1]-n[at,None,None]*mean[:,:,None]*mean[:,None,:]
    std=np.sqrt(np.maximum(0,np.diagonal(M,axis1=1,axis2=2)[:,:len(cols)]/n[at,None]))
    std[std<1e-10]=1
    gram=M[:,:len(cols),:len(cols)]/std[:,None,:]/std[:,:,None]
    score=M[:,:len(cols),len(cols):]/std[:,:,None]
    test=(X[at]-mean[:,:len(cols)])/std
    mu=mean[:,len(cols):]
    preds={}
    for label,base in [("S",s),("C",c)]:
        for k in ["x","all"]+axes:
            select=base+([] if k=="all" else [j for j in delta if j not in changes.get(k,[])])
            ids=[cols.index(a) for a in select]
            A=gram[:,ids][:,:,ids]+4*np.eye(len(ids))
            beta=np.linalg.solve(A,score[:,ids,:])
            est=mu+np.einsum("ij,ijk->ik",test[:,ids],beta)
            for j in [0,len(at)-1]:
                i=at[j];q=n[i]
                for t in range(Y.shape[1]):
                    exact=ridge(X[:q,ids],Y[:q,t],X[i,ids])
                    assert abs(est[j,t]-exact)<2e-7,(label,k,j,t,exact,est[j,t])
            preds[label+k]=est
    for t,metric in enumerate(["return","risk"][:Y.shape[1]]):
        a=z.copy();a["measure"]=metric;a["truth"]=Y[at,t]
        a["hold"]=0 if not t else a.v21
        a["U"]=mu[:,t]
        for name,v in preds.items():a[name]=v[:,t]
        yield a
def run():
    prices=pd.read_csv(".local/cross1130.csv")
    for k in ["origin","end","mature"]:prices[k]=pd.to_datetime(prices[k],utc=True,format="mixed")
    for h in [21,63,252]:prices["v"+str(h)]=np.log(prices["v"+str(h)])
    x=prices.merge(pd.read_csv("r1128/panel.csv"),on="date",validate="many_to_one")
    result=[]
    for k,g in x.groupby(keys):
        result.extend(block(g.sort_values("origin")))
    d=pd.concat(result,ignore_index=True)
    assert (d["last"]<d.origin).all() and d.drop(columns=["more"]).notna().all().all()
    out(d,".local/async1131.csv")
    path=Path("r1131/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    v=d[(d.clock=="slow")&(d["mode"]=="base")]
    path.write_bytes(gzip.compress(v.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    print(len(d),len(v),path.stat().st_size)
if __name__=="__main__":run()
