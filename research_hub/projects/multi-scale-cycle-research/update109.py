from morning101 import inputs,walk,np,pd,Path,write,paired

def logit(p):
    p=np.clip(np.asarray(p),1e-12,1-1e-12)
    return np.log(p)-np.log1p(-p)
def logistic(x):
    return 1/(1+np.exp(-np.clip(x,-35,35)))
def calibrate(p,y,l2,intercept_only=False):
    t=logit(p)
    x=np.stack([np.ones_like(t),t],axis=1)
    if intercept_only:
        x=x[:,:1]
    w=np.zeros(x.shape[1])
    for _ in range(100):
        pred=logistic(t+x@w)
        err=x.T@(pred-y)+l2*w
        info=(x.T*(pred*(1-pred)))@x+l2*np.eye(len(w))
        step=np.linalg.solve(info,err)
        w-=step
        if np.max(abs(step))<1e-9:
            break
    else:
        raise ArithmeticError("calibration")
    return w[0],1 if intercept_only else 1+w[1]
def nll(p,y):
    v=logit(p)
    return np.mean(np.logaddexp(0,v)-v*y)
def ci(err,h):
    n=len(err)
    starts=np.random.default_rng(108).integers(0,n,size=(9999,(n+h-1)//h))
    prefix=np.r_[0,np.cumsum(np.r_[err,err[:h]])]
    length=np.minimum(h,n-h*np.arange(starts.shape[1]))
    means=(prefix[starts+length]-prefix[starts]).sum(axis=1)/n
    return np.quantile(means,[.025,.975])
def support(g):
    limit=pd.Timestamp.min
    sample=[]
    for t,r in g.iterrows():
        if t>limit:
            sample.append(r.y)
            limit=r.end
    return len(sample),int(sum(sample))
def assess(z):
    rows=[]
    for label,g in [("all",z),*z.groupby(z.index.year)]:
        sep,e=support(g)
        for model in ("B","BG","Down","DG"):
            a,b=calibrate(g[model],g.y.to_numpy(),0.)
            err=g.y-g[model]
            r=dict(year=label,model=model,n=len(g),separated=sep,events=e,rate=g.y.mean(),pred=g[model].mean(),
               bias=err.mean(),nll=nll(g[model],g.y),intercept=a,slope=b)
            for h in (28,84):
                r["low"+str(h)],r["high"+str(h)]=ci(err.to_numpy(),h)
            rows.append(r)
    out=pd.DataFrame(rows)
    write(out,"r108/calibration.csv")
    print(out[(out.model=="DG")].to_string(index=False))
def adjust():
    f=inputs()
    z=walk(f,"risk","2017","2027")
    main=pd.read_csv(".local/r102.csv",parse_dates=["day","end"],index_col="day")
    assert z.loc["2023":].index.equals(main.index)
    for x in ("BG","DG"):
        assert np.allclose(z.loc["2023":,x],main[x],rtol=0,atol=1e-10)
    assess(main)
    details=[]
    rows=[]
    for name in ("BG","DG"):
        blocks=[]
        for q,g in main.groupby(main.index.to_period("Q")):
            tr=z[z.end<q.start_time]
            assert tr.index.max()<q.start_time and len(tr)>=500
            w=g[["y",name]].rename(columns={name:"raw"}).copy()
            for col in ["offset","recal"]:
                a,b=calibrate(tr[name],tr.y.to_numpy(),10.,col=="offset")
                w[col]=logistic(a+b*logit(g[name]))
                details.append(dict(model=name,quarter=str(q),version=col,n=len(tr),last=tr.end.max().date(),alpha=a,beta=b))
            blocks.append(w)
        v=pd.concat(blocks)
        v.to_csv(".local/r109-"+name+".csv",lineterminator="\n")
        loss=v[["raw","offset","recal"]].sub(v.y,axis=0).pow(2)
        years=loss.groupby(loss.index.year).sum()
        annual=1-years.recal/years.raw
        omit=(1-(loss.recal.sum()-years.recal)/(loss.raw.sum()-years.raw)).min()
        q=paired(loss.raw,loss.recal)
        row=dict(model=name,n=len(v),gain=1-loss.recal.mean()/loss.raw.mean(),min_year=omit,omit_two=q["omit2"],
           **loss.mean().to_dict(),**{str(i):s for i,s in annual.items()})
        for col in ("raw","offset","recal"):
            r=v.loc["2026":]
            row[col+"_bias26"]=(r.y-r[col]).mean()
            row[col+"_nll"]=nll(v[col],v.y)
        rows.append(row)
    write(pd.DataFrame(details),"r109/fits.csv")
    write(pd.DataFrame(rows),"r109/gains.csv")
    print(pd.DataFrame(rows).to_string(index=False))
if __name__=="__main__":
    for folder in ("r108","r109"):
        Path(folder).mkdir(exist_ok=True)
    adjust()
