"""Negative controls for US-ROLL-CARRY v1.0. No tuning, no trade inference."""
from carry458 import source,timeline,np,pd,Path,put
from turn422 import out
import hashlib
def ridge_rows(A,b,xx,xy,test,counts):
    # Recover train-only means, variances and cross-products from completed rows.
    mu=A/counts[:,None]
    mean=b/counts
    G=xx-counts[:,None,None]*mu[:,:,None]*mu[:,None,:]
    scales=np.sqrt(np.maximum(0,np.diagonal(G,axis1=1,axis2=2)/counts[:,None]))
    scales[scales<1e-12]=1.
    G=G/scales[:,:,None]/scales[:,None,:]
    H=(xy-A*mean[:,None])/scales
    beta=np.linalg.solve(G+4*np.eye(test.shape[-1]),H[:,:,None])[:,:,0]
    pred=mean+(((test-mu)/scales)*beta).sum(axis=1)
    return np.clip(pred,.01,.99)
def run(X,mask,independent=False,observed=False):
    # X shape experiment, time, 4. No future values enter prediction features.
    n,t,_=X.shape
    a,b,c,d=X.transpose(2,0,1)
    m=(c+d-a-b)*.5
    F=np.stack([(d-b-c)*.5,-(c+d)*.5,-d*.5],axis=-1)
    if independent:
        m=d
        F=np.zeros_like(F)
    # Missing editions are removed at identical calendar offsets in all experiments.
    starts=np.where(np.lib.stride_tricks.sliding_window_view(mask,4).all(axis=1))[0]
    T=len(starts)
    future=m[:,starts[:,None]+np.arange(1,4)]
    G=F[:,starts]
    residual=future-G
    label=m[:,starts]
    sign=np.sign(label)*(abs(label)>=1e-10)
    use=sign!=0
    def event(paths):
        return ((paths[...,0]>1e-10)&(paths[...,1]<-1e-10)&(paths[...,2]<-1e-10))
    Y=event(future*sign[:,:,None]).astype(float)
    B=np.stack((label,sign),axis=2)
    full=np.concatenate([X[:,starts],sign[:,:,None],X[:,starts]*sign[:,:,None]],axis=2)
    stats=[]
    count=np.cumsum(use,axis=1)
    total=np.cumsum(Y*use,axis=1)
    for z in [B,full]:
        x=z*use[:,:,None]
        stats.append((x,x.cumsum(axis=1),(x[:,:,:,None]*x[:,:,None,:]).cumsum(axis=1),(x*Y[:,:,None]).cumsum(axis=1)))
    losses=np.zeros((n,4));rows=np.zeros(n,int);hits=np.zeros(n,int)
    detail=[]
    for j,q in enumerate(starts):
        length=starts.searchsorted(q-3)
        if length<40:continue
        k=length-1
        eligible=use[:,j]&(count[:,k]>=40)
        if not eligible.any():continue
        current=G[:,j:j+1,:]
        values=event((current+residual[:,:length,:])*sign[:,j,None,None])
        num=count[:,k].clip(min=1)
        S=((values&use[:,:length]).sum(axis=1)+.5)/(num+1)
        U=total[:,k]/num
        forecasts=[S,U]
        for x,A,XX,XY in stats:
            forecasts.append(ridge_rows(A[:,k],total[:,k],XX[:,k],XY[:,k],x[:,j],num))
        predictions=np.stack(forecasts,axis=-1)
        losses+=eligible[:,None]*(predictions-Y[:,j,None])**2
        rows+=eligible
        hits+=eligible*Y[:,j].astype(int)
        if observed:detail.append([q,Y[0,j],*predictions[0]])
    scores=losses/rows[:,None]
    result=pd.DataFrame(scores,columns=["S","U","B","F"])
    result["n"]=rows
    result["hits"]=hits
    result["zeros"]=(~use).sum(axis=1)
    result["vs_F"]=1-result.S/result.F
    result["vs_U"]=1-result.S/result.U
    result["vs_B"]=1-result.S/result.B
    return result,detail
def main():
    a,_=source()
    x=timeline(a).loc[:"2026Q3"]
    mask=x.notna().all(axis=1).to_numpy()
    X=x.to_numpy(float)
    obs,detail=run(X[None],mask,observed=True)
    d=pd.DataFrame(detail,columns=["row","y","S","U","B","F"])
    d.index=x.index[d.row]
    ref=pd.read_csv(".local/r457.csv")
    ref=ref[(ref.axis=="g")&(ref.h==2)]
    ref.index=pd.PeriodIndex(ref.origin,freq="Q")
    assert d.index.equals(ref.index)
    gaps=(d[["y","S","U","B","F"]]-ref[["y","S","U","B","F"]]).abs().max()
    assert gaps.max()<1e-9
    Path("r608").mkdir(exist_ok=True)
    put("r608/reconcile.json",dict(n=len(d),maxima=gaps.to_dict(),real_gain=obs.vs_F.iloc[0]))
    out(pd.DataFrame({"edition":x.index,"valid":mask}),"r608/mask.csv")
    cases={}
    for name in ["normal","empirical"]:
        rng=np.random.default_rng(20261216)
        shape=(999,len(x)+3)
        if name=="normal":w=rng.standard_normal(shape)
        else:w=rng.choice(X[mask,-1],size=shape,replace=True)
        cases[name]=w
    cases["no_overlap"]=cases["normal"]
    rows=[];generators=[]
    for name,w in cases.items():
        xw=np.lib.stride_tricks.sliding_window_view(w,4,axis=1)
        results=[]
        for batch in range(0,999,48):
            scores,_=run(xw[batch:batch+48],mask,name=="no_overlap")
            results.append(scores)
        allrows=pd.concat(results,ignore_index=True)
        generators.append(dict(generator=name,sha256=hashlib.sha256(w.astype("<f8").tobytes()).hexdigest(),
            n=len(w),overall_mean=w.mean(),lag1=np.corrcoef(w[:,1:].ravel(),w[:,:-1].ravel())[0,1],
            exact_zero=int(allrows.zeros.sum()),min_origins=int(allrows.n.min()),max_origins=int(allrows.n.max())))
        for metric in ["S","U","F","B","vs_U","vs_F","vs_B"]:
            col=allrows[metric]
            vals=col.quantile([.025,.5,.975]).values
            rows.append(dict(generator=name,metric=metric,n=len(col),low=vals[0],median=vals[1],high=vals[2],
                mean=col.mean(),positive=(col>0).mean(),observed=obs[metric].iat[0] if name!="no_overlap" else None,
                below_real=(col<obs[metric].iat[0]).mean() if name!="no_overlap" else None))
        out(allrows,".local/null-"+name+".csv")
        print(name,rows[-2],flush=True)
    out(pd.DataFrame(generators),"r609/seeds.csv")
    out(pd.DataFrame(rows[:-7]),"r610/summary.csv")
    out(pd.DataFrame(rows[-7:]),"r611/summary.csv")
    first=pd.read_csv("r479/targets.csv").set_index("origin")
    first.index=pd.PeriodIndex(first.index,freq="Q")
    assert d.index.equals(first.index)
    summary=[]
    for name,g in [("all",first),("before",first[first.index.year<2000]),("after",first[first.index.year>=2000]),
               ("exclude_2020",first[((first.index+3).year<2020)|(first.index.year>2021)])]:
        for label in ["y","stitched","updated"]:
            loss=g[["S","B","F"]].sub(g[label],axis=0).pow(2).mean()
            summary.append(dict(sample=name,truth=label,n=len(g),positive=g[label].sum(),
                changed=g.y.ne(g[label]).sum(),B=loss.B,S=loss.S,F=loss.F,vs_F=1-loss.S/loss.F))
    out(pd.DataFrame(summary),"r612/structure.csv")
if __name__=="__main__":main()
