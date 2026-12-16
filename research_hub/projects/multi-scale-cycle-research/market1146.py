"""MARKET-TO-CYCLE 1.0. Distinguish different target events from repeated coverage."""
from market1142 import pd,np,out,Path,axes
from turn422 import ridge
from predict956 import nonoverlap
import gzip
bond=["slope","short"]
stock=["Market","Banks_rel","Chips_rel","rv"]
blocks={"term":bond,"equity":stock,"joint":bond+stock}
def forecasts(v,k):
    own=["phase"+k,"age_phase"+k,"flag"+k,"read"+k]
    other=[p+j for j in axes if j!=k for p in ["read","phase","time"]]+["newM"]
    cols=own+other+stock+bond
    X=v[cols].to_numpy(float)
    assert np.isfinite(X).all()
    y=v.y.to_numpy(float)
    due=v.mature.to_numpy(dtype="datetime64[ns]")
    begin=v.origin.to_numpy(dtype="datetime64[ns]")
    n=np.searchsorted(due,begin,side="left")
    yes=np.r_[0,y.cumsum()][n]
    ix=np.flatnonzero((n>=120)&(yes>=10)&(n-yes>=10))
    if not len(ix):return []
    count=n[ix]
    z=v.iloc[ix][["origin","which","axis","regime","h","y","start","end","mature","watch","turn","first"]].copy()
    z["n_train"]=count;z["last"]=pd.to_datetime(due[count-1]);z["U"]=yes[ix]/count
    assert (z["last"]<z.origin).all()
    z["event"]=z["first"].where(z.y==1)
    z["separate"]=nonoverlap(z.assign(origin=z.start))
    data=np.column_stack([X,y])
    mean=data.cumsum(axis=0)[count-1]/count[:,None]
    raw=(data[:,:,None]*data[:,None,:]).cumsum(axis=0)[count-1]-count[:,None,None]*mean[:,:,None]*mean[:,None,:]
    sd=np.sqrt(np.maximum(0.,np.diagonal(raw,axis1=1,axis2=2)[:,:-1]/count[:,None]))
    sd[sd<1.e-9]=1.
    gram=raw[:,:-1,:-1]/sd[:,:,None]/sd[:,None,:]
    response=raw[:,:-1,-1]/sd
    test=(X[ix]-mean[:,:-1])/sd
    def model(labs):
        sel=[cols.index(f) for f in labs]
        beta=np.linalg.solve(gram[:,sel][:,:,sel]+4*np.eye(len(sel)),response[:,sel,None])[:,:,0]
        raw_pred=z.U.to_numpy()+(beta*test[:,sel]).sum(axis=1)
        for j in [0,len(ix)//2,len(ix)-1]:
            a=X[:count[j],sel];b=X[ix[j],sel]
            assert abs(raw_pred[j]-ridge(a,y[:count[j]],b))<1e-7
        return np.clip(raw_pred,.01,.99)
    z["S"]=model(own);z["C"]=model(own+other)
    rows=[]
    for name,f in blocks.items():
        a=z.copy();a["group"]=name
        a["Sx"]=model(own+f);a["Cx"]=model(own+other+f)
        rows.append(a)
    return rows
def score(v):
    n=len(v)
    y=v.y
    up=v.loc[v.turn.eq(1),"event"].nunique()
    down=v.loc[v.turn.eq(-1),"event"].nunique()
    total=v.event.nunique()
    assert up+down==total
    ix=v.origin.dt.year;end=v.mature.dt.year
    support=(n>=60 and ix.nunique()>=8 and total>=20 and min(up,down)>=8 and sum(v.separate)>=20 and min(y.sum(),n-y.sum())>=15)
    models=["S","C","Sx","Cx","U"]
    err=v[models].sub(y,axis=0).pow(2)
    avg=err.mean()
    info=dict(n=n,years=ix.nunique(),independent=sum(v.separate),distinct=total,up=up,down=down,
              frequency=y.mean(),**avg.to_dict(),**{"avg_"+k:v[k].mean() for k in models})
    passed=True
    for b in ["C","S"]:
        delta=err[b]-err[b+"x"]
        influence=delta.groupby(v.event).sum()
        keep=~v.event.isin(influence.nlargest(2).index)
        def ratio(mask):
            w=err.loc[mask,b].sum()
            return float(delta[mask].sum()/w) if w else np.nan
        vals=dict(gain=1-avg[b+"x"]/avg[b],separate=ratio(v.separate),drop=ratio(keep) if total>=2 else np.nan,
                 year=min(ratio((ix>q)|(end<q)) for q in range(ix.min(),end.max()+1)),clean=ratio((ix>2021)|(end<2020)))
        passed &= vals["gain"]>=.01 and all(t>0 for t in vals.values()) and avg[b+"x"]<min(.25,avg.U)
        info.update({b+"_"+name:t for name,t in vals.items()})
    return dict(**info,support=support,pass_screen=bool(passed and support))
def run():
    x=pd.read_csv("r1142/inputs.csv").rename(columns={"date":"origin"})
    labels=pd.read_csv("r1141/labels.csv").query("why=='ok'")
    d=labels.merge(x,on="origin")
    for tag in ["origin","start","end","mature"]:d[tag]=pd.to_datetime(d[tag])
    rows=[];coverage=[]
    for (k,h,regime),v in d.groupby(["axis","h","regime"]):
        parts=forecasts(v.sort_values("origin"),k)
        coverage.append(dict(axis=k,h=h,regime=regime,available=len(v),predicted=len(parts[0]) if parts else 0))
        rows.extend(parts)
    z=pd.concat(rows,ignore_index=True)
    out(pd.DataFrame(coverage),"r1143/coverage.csv")
    path=Path("r1143/paths.csv.gz")
    path.write_bytes(gzip.compress(z.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    keys=["axis","group","h","regime"]
    report=[];sub=[]
    for key,g in z.groupby(keys):
        meta=dict(zip(keys,key))
        report.append(dict(**meta,**score(g)))
        for field in ["which","watch"]:
            for level,v in g.groupby(field):
                err=v[["S","C","Sx","Cx","U"]].sub(v.y,axis=0).pow(2).mean()
                sub.append(dict(**meta,field=field,level=level,n=len(v),frequency=v.y.mean(),distinct=v.event.nunique(),
                     S_gain=1-err.Sx/err.S,C_gain=1-err.Cx/err.C,**err.to_dict()))
    r=pd.DataFrame(report)
    out(r,"r1144/metrics.csv");out(pd.DataFrame(sub),"r1145/groups.csv")
    outrows=[]
    for (k,g,h),b in r.groupby(keys[:-1]):
        support=len(b)==2 and b.support.all()
        ok=support and b.pass_screen.all()
        outrows.append(dict(id=f"FIN-TO-{k}-{g}-{h}",asset=k,group=g,h=h,n=b.n.min(),independent=b.independent.min(),
                   distinct=b.distinct.min(),skill=b.C_gain.min(),C_max=b.C_gain.max(),S_min=b.S_gain.min(),passes=b.pass_screen.sum(),
                   pass_screen=ok,outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED"))
    f=pd.DataFrame(outrows)
    out(f,"r1146/scores.csv")
    print(len(z),f.groupby(["asset","outcome"]).size(),f[f.passes>0].to_string(index=False))
if __name__=="__main__":run()
