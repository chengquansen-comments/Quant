"""Separate vintage updates, rolling geometry and contraction events."""
from carry458 import source,timeline,history,delta,fixed,pd,np,Path
from dispersion449 import panel
from turn422 import out,rolling,metrics,valid
def sigmoid(z):
    return 1/(1+np.exp(-np.clip(z,-40,40)))
def logit(x,y,t,prior,penalty,offset=0.,new_offset=0.):
    b=prior.copy()
    for _ in range(100):
        p=sigmoid(x@b+offset)
        grad=x.T@(p-y)+penalty*(b-prior)
        if abs(grad).max()<1e-9:break
        H=x.T@(x*(p*(1-p))[:,None])+np.diag(penalty)
        step=np.linalg.solve(H,grad)
        b-=step/max(1,np.max(abs(x@step))/4)
    else:raise ValueError("logit iteration limit")
    return float(sigmoid(t@b+new_offset))
def labels():
    f=panel()
    a,_=source()
    x=timeline(a)
    d=pd.read_csv(".local/r457.csv")
    d=d[(d.axis=="g")&(d.h==2)].copy()
    d.index=pd.PeriodIndex(d.origin,freq="Q")
    assert len(d)==178
    return a,f,x,d
def classify(path,sign):
    return int(np.sign(path[0])==sign and np.sign(path[1])==np.sign(path[2])==-sign)
def revision(a,f,x,d):
    full=a.iloc[:,-1].dropna()
    ret=400*np.log(full/full.shift())
    m=(ret+ret.shift()-ret.shift(2)-ret.shift(3))/2
    rows=[]
    for q,r in d.iterrows():
        old=x.loc[q].values
        first=f.gfirst.loc[q:q+2].values
        if not np.isfinite(first).all():continue
        future=100*np.log1p(first/100)
        v=np.r_[old,future]
        firstpath=[delta(v[j:j+4]) for j in [1,2,3]]
        rows.append(dict(origin=q,y=r.y,S=r.S,B=r.B,F=r.F,start=r.sign,
            stitched=classify(firstpath,r.sign),updated=classify(m.loc[q:q+2].values,np.sign(m[q-1])),
            cum_first=future[:2].mean(),cum_updated=200*np.log(full[q+1]/full[q-1])))
    z=pd.DataFrame(rows)
    out(z,"r479/targets.csv")
    groups=[]
    for label in ["y","stitched","updated"]:
        g=z[["S","B","F"]].sub(z[label],axis=0).pow(2).mean()
        groups.append(dict(label=label,n=len(z),events=z[label].sum(),same_hits=(z.y*z[label]).sum(),
                         **g.to_dict(),vs_B=1-g.S/g.B,vs_F=1-g.S/g.F))
    out(pd.DataFrame(groups),"r479/diagnostics.csv")
    stats=[]
    for side,g in z.groupby("start"):
        for k in ["cum_first","cum_updated"]:
            for name,h in [("all",g),("flip",g[g.y==1]),("other",g[g.y==0])]:
                stats.append(dict(start=side,measure=k,group=name,n=len(h),negative=h[k].lt(0).sum(),
                  mean=h[k].mean(),median=h[k].median(),rank=h.S.rank().corr(h[k].rank())))
    out(pd.DataFrame(stats),"r483/levels.csv")
def alternatives(x,d):
    real=x.apply(lambda r:delta(r.values),axis=1)
    draws=np.random.default_rng(20261216).standard_normal((32768,3))
    history=[];rows=[]
    for q in x.index:
        if q>pd.Period("2024Q4"):break
        levels=x.loc[q].values
        v=real.loc[q+1:q+3].values
        if not np.isfinite(np.r_[levels,v]).all():continue
        side=np.sign(real[q])
        y=classify(v,side)
        w=np.r_[levels,side,side*levels]
        train=[r for r in history if r[0]+3<q]
        if len(train)>=40:
            raw=np.array([r[1] for r in train])
            labels=np.array([r[2] for r in train])
            err=np.array([r[3] for r in train])
            mu,sd=raw.mean(axis=0),raw.std(axis=0)
            sd[sd<1e-12]=1
            design=np.column_stack([np.ones(len(raw)),(raw-mu)/sd])
            query=np.r_[1,(w-mu)/sd]
            lr=logit(design,labels,query,np.zeros(10),np.r_[0,np.full(9,4.)])
            residuals=draws@np.linalg.cholesky(np.cov(err.T,ddof=0)).T+err.mean(axis=0)
            paths=side*(residuals+fixed(levels))
            count=((paths[:,0]>0)&(paths[:,1]<0)&(paths[:,2]<0)).sum()
            r=d.loc[q]
            assert r.n_train==len(train) and r.y==y and str(train[-1][0]+3)==r["last"]
            rows.append(dict(origin=q,y=y,S=r.S,F=r.F,logistic=lr,gaussian=(count+.5)/(len(draws)+1)))
        history.append((q,w,y,v-fixed(levels)))
    pred=pd.DataFrame(rows)
    assert len(pred)==len(d)==178
    out(pred,"r480/predictions.csv")
    summarize(pred,["S","F","logistic","gaussian"],"r480/sensitivity.csv")
def summarize(pred,names,path):
    rows=[]
    for name in names:
        for period,part in [("all",pred),("early",pred[pred.origin.dt.year<2000]),("recent",pred[pred.origin.dt.year>=2000])]:
            if len(part)==0:continue
            a=part[name].clip(1e-8,1-1e-8)
            loss=(a-part.y)**2
            cross=-part.y*np.log(a)-(1-part.y)*np.log(1-a)
            diff=(part.S-part.y)**2-loss
            ids=diff.nlargest(2).index
            g=part.drop(ids)
            rows.append(dict(model=name,period=period,n=len(part),mean_score=a.mean(),frequency=part.y.mean(),
                brier=loss.mean(),log_loss=cross.mean(),vs_S=diff.sum()/((part.S-part.y)**2).sum(),
                drop_vs_S=diff.drop(ids).sum()/((g.S-g.y)**2).sum(),
                worst_delete_year=min(diff[part.origin.dt.year!=y].sum()/((part.S-part.y)**2)[part.origin.dt.year!=y].sum()
                     for y in part.origin.dt.year.unique()) if part.origin.dt.year.nunique()>1 else None))
    out(pd.DataFrame(rows),path)
def direction(a,f):
    p=history(a)
    p.index=pd.PeriodIndex(p.index,freq="Q")
    b=f.join(p[["direction","probability","magnitude"]])
    b["directed"]=-b.probability*b.direction
    b=b.join(timeline(a))
    rows=[]; panels=[]
    for k in ["negative","slower"]:
        t=b.gfirst.shift(-1)
        if k=="slower":t=t-b.gknown
        b["y"]=t.lt(0).astype(float).where(t.notna())
        s=["gknown","direction"]
        c=s+list("abcd")+["gnext","Mean"]
        z=rolling(b[b.mature<=pd.Period("2026Q3")],s,c,["probability","directed"],40,True)
        r=metrics(z)
        eligible=len(z)>=80 and min(z.y.sum(),len(z)-z.y.sum())>=30
        ok=valid(r)
        if k=="negative":
            z["anxious"]=b.Mean.loc[z.origin].values
            r["survey_brier"]=((z.anxious-z.y)**2).mean()
            ok=ok and max(r["Sx"],r["Cx"])<r["survey_brier"]
        rows.append(dict(id=k,n=len(z),asset="US_REAL_GDP",skill=r["C_gain"],events=int(z.y.sum()),
            pass_screen=bool(ok and eligible),outcome="BLOCKED" if not eligible else "EXPLORATORY" if ok else "REJECTED",**r))
        panels.append(z.assign(id=k))
    out(pd.DataFrame(rows),"r481/scores.csv")
    out(pd.concat(panels,ignore_index=True),"r481/predictions.csv")
def calibration(d):
    z=d.copy()
    z["eta"]=np.log(z.S/(1-z.S))
    rows=[]
    for q,r in z.iterrows():
        tr=z[z.index+3<q]
        if len(tr)<40:continue
        b=np.ones((len(tr),1))
        intercept=logit(b,tr.y.values,np.ones(1),np.zeros(1),np.array([4.]),tr.eta.values,r.eta)
        scale=logit(np.column_stack([b,tr.eta.values]),tr.y.values,np.array([1.,r.eta]),np.array([0.,1.]),np.array([4.,4.]))
        rows.append(dict(origin=q,last=tr.index[-1]+3,n=len(tr),y=r.y,S=r.S,F=r.F,U=tr.y.mean(),intercept=intercept,scale=scale))
    g=pd.DataFrame(rows)
    assert (g["last"]<g.origin).all()
    out(g,"r482/predictions.csv")
    summarize(g,["S","F","U","intercept","scale"],"r482/diagnostics.csv")
if __name__=="__main__":
    a,f,x,d=labels()
    revision(a,f,x,d)
    alternatives(x,d)
    direction(a,f)
    calibration(d)
