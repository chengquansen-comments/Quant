"""Sequentially update the same remaining target. Test price and release content separately."""
from async1131 import s,c,delta,ridge,pd,np,out,axes,Path,nonoverlap,gzip
from effects959 import indices
keys=["asset","clock","h","wait","delay"]
market=["realized","vol","available"]
timing=["news"+k for k in axes]
content=["revision"+k for k in axes+["Demand"]]
stages=["initial","refit","waited","market","dated","new"]
def estimates(z,at_review):
    o=z.review if at_review else z.origin
    n=np.searchsorted(z.mature.to_numpy(dtype="datetime64[ns]"),o.to_numpy(dtype="datetime64[ns]"),side="left")
    at=np.flatnonzero(n>=120)
    assert len(at) and (z.mature.iloc[n[at]-1].values<o.iloc[at].values).all()
    cols=c+delta+(market+timing+content if at_review else [])
    X=z[cols].to_numpy(float);y=z.y.to_numpy()
    assert np.isfinite(X).all() and z.mature.is_monotonic_increasing
    data=np.column_stack([X,y])
    sample=n[at]
    mu=data.cumsum(axis=0)[sample-1]/sample[:,None]
    M=(data[:,:,None]*data[:,None,:]).cumsum(axis=0)[sample-1]-sample[:,None,None]*mu[:,:,None]*mu[:,None,:]
    sd=np.sqrt(np.maximum(0,np.diagonal(M,axis1=1,axis2=2)[:,:-1]/sample[:,None]))
    sd[sd<1.e-10]=1
    A=M[:,:-1,:-1]/sd[:,None,:]/sd[:,:,None]
    rhs=M[:,:-1,-1]/sd
    test=(X[at]-mu[:,:-1])/sd
    w=pd.DataFrame(index=z.index[at])
    w["train1" if at_review else "train0"]=sample
    w["mature1" if at_review else "mature0"]=z.mature.iloc[sample-1].values
    w["U" if at_review else "U0"]=mu[:,-1]
    options=[("waited",[]),("market",market),("dated",market+timing),("new",market+timing+content)] if at_review else [("initial",[])]
    for label,block in [("S",s),("C",c)]:
        for tag,add in options:
            sel=[cols.index(k) for k in block+delta+add]
            beta=np.linalg.solve(A[:,sel][:,:,sel]+4*np.eye(len(sel)),rhs[:,sel,None])[:,:,0]
            w[label+tag]=mu[:,-1]+(test[:,sel]*beta).sum(axis=1)
            for q in [0,len(at)-1]:
                i=at[q];j=n[i]
                assert abs(w[label+tag].iloc[q]-ridge(X[:j,sel],y[:j],X[i,sel]))<2.e-7
    return w
def run():
    d=pd.read_csv(".local/fixed1135.csv")
    p=pd.read_csv(".local/cross1130.csv")
    prev=p[p["mode"]=="base"][["asset","clock","h","date","r21","r63","r252","v21","v63","v252"]].copy()
    for k in ["v21","v63","v252"]:prev[k]=np.log(prev[k])
    d=d.merge(prev,on=["asset","clock","h","date"],validate="many_to_one").merge(pd.read_csv("r1128/panel.csv"),on="date",validate="many_to_one")
    for name in ["origin","review","end","mature"]:d[name]=pd.to_datetime(d[name],utc=True,format="mixed")
    paths=[]
    for k,g in d.groupby(keys):
        g=g.sort_values("origin")
        initial=estimates(g,False)
        mature=estimates(g,True) if g.status.eq("ok").all() else estimates(g[g.status=="ok"],True)
        # Separate waiting for training labels from the change in the available history.
        fresh=estimates(g.assign(origin=g.review),False)
        fresh=fresh.rename(columns={"Sinitial":"Srefit","Cinitial":"Crefit","train0":"refit_n","mature0":"refit_last","U0":"refit_U"})
        both=initial.join(fresh,how="inner").join(mature,how="inner")
        assert (both.refit_n>=both.train0).all() and (both.refit_n>=both.train1).all()
        assert (both.refit_last<g.loc[both.index,"review"].dt.tz_convert(None)).all()
        v=g.loc[both.index,keys+["date","origin","review","end","mature","y","count","available"]+timing].join(both)
        assert (v.mature0<v.origin.dt.tz_convert(None)).all() and (v.mature1<v.review.dt.tz_convert(None)).all()
        paths.append(v)
    z=pd.concat(paths,ignore_index=True)
    assert z.notna().all().all()
    for name in ["mature0","mature1","refit_last"]:z[name]=z[name].dt.tz_localize("UTC")
    out(z,".local/recheck1136.csv")
    path=Path("r1136/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(z[z.delay==0].to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    print(len(z),flush=True)
    explain=[];cases=[];by=[]
    for k,d in z.groupby(keys[:-1]):
        info=dict(zip(keys[:-1],k))
        a=d[d.delay.eq(0)]
        for label,v in [("all",a),("changed",a[a["count"]>0]),("no_update",a[a["count"]==0])]:
            if not len(v):continue
            for model in ["S","C"]:
                fields=[model+t for t in stages]
                err=v[fields].sub(v.y,axis=0).pow(2).mean()
                gain=1-err.to_numpy()[1:]/err.to_numpy()[:-1]
                explain.append(dict(**info,scope=label,model=model,n=len(v),with_price=int(v.available.sum()),
                      **dict(zip(stages,err)),**dict(zip(["new_labels","filter","prices","calendar","content"],gain)),total=1-err.iloc[-1]/err.iloc[0]))
        for f in timing:
            part=a[a[f]==1]
            if not len(part):continue
            loss=part[["Cdated","Cnew"]].sub(part.y,axis=0).pow(2).mean()
            by.append(dict(**info,source=f[-1],n=len(part),avg_reports=part["count"].mean(),gain=1-loss.Cnew/loss.Cdated))
        w=d[d["count"].gt(0)].copy()
        w["period"]=w.date;w["truth"]=w.y;w["measure"]="return";w["side"]=0
        w["hold"]=0.;w["S"]=w.Sdated;w["C"]=w.Cdated;w["Sx"]=w.Snew;w["Cx"]=w.Cnew
        b=w[w.delay==0].copy();v=w[w.delay==1]
        if len(b)<2:continue
        first=sum(nonoverlap(b))
        b["origin"]=b.review;b["separate"]=nonoverlap(b)
        r=indices(b,v)
        support=r["n"]>=60 and r["years"]>=8 and r["independent"]>=20
        ok=True
        e=b[["Sx","Cx","U","hold"]].sub(b.y,axis=0).abs().mean()
        for model in ["S","C"]:
            ok &= r[model+"_gain"]>=.01 and all(r[model+"_"+name]>0 for name in ["year","drop","delay","separate","clean","mae"])
            ok &= r[model+"x"]<min(r["U"],r["hold"]) and e[model+"x"]<min(e.U,e.hold)
        r.update(pass_screen=bool(support and ok),outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED")
        cases.append(dict(**info,whole=first,**r))
    out(pd.DataFrame(explain),"r1137/decomposition.csv")
    t=pd.DataFrame(cases)
    out(t,"r1138/metrics.csv")
    out(pd.DataFrame(by),"r1140/updates.csv")
    records=[]
    for (asset,h,wait),v in t.groupby(["asset","h","wait"]):
        good=len(v)==2 and not v.outcome.eq("BLOCKED").any()
        ok=good and v.pass_screen.all()
        records.append(dict(id=f"REFRESH-{asset}-{h}-{wait}",asset=asset,h=h,wait=wait,n=v.n.min(),
                    separate=v.independent.min(),whole=v.whole.min(),skill=v.C_gain.min(),best=v.C_gain.max(),
                    passes=v.pass_screen.sum(),pass_screen=ok,outcome="BLOCKED" if not good else "EXPLORATORY" if ok else "REJECTED"))
    result=pd.DataFrame(records)
    out(result,"r1139/scores.csv")
    print(result.outcome.value_counts(),result[result.passes>0])
if __name__=="__main__":run()
