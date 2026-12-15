"""US-COMPONENTS 1.0. Component transfer, chronological roles and aggregation tests."""
from get584 import root,parts
from carry458 import timeline,delta,fixed,history,source
from challenge483 import classify,logit
from turn422 import np,pd,Path,out,hashlib,ridge,valid,metrics,rolling,leads
from expect429 import survey,compare
from long436 import assets,features
from update import put,read
def load(k):
    file=next(root.glob(k+"QvQd.xlsx"))
    x=pd.read_excel(file,index_col=0)
    dates=pd.period_range("1965Q4","2026Q4",freq="Q")
    assert list(x.columns.str.lower())==[k+str(q)[2:].lower() for q in dates]
    x.columns=dates
    x.index=pd.PeriodIndex(x.index.str.replace(":",""),freq="Q")
    assert x.index.equals(pd.period_range("1947Q1","2026Q3",freq="Q"))
    assert x.min().min()>0
    assert all(x[q].last_valid_index()<q for q in dates if x[q].notna().any())
    return x,dict(id=k,filename=file.name,hash=hashlib.sha256(file.read_bytes()).hexdigest(),
                url="https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/"+k)
def annual(a):
    t=timeline(a).loc[:"2026Q3"]
    r=t.apply(lambda row:delta(row.to_numpy()),axis=1)
    recent=400*np.log(a.iloc[:,-1]/a.iloc[:,-1].shift())
    revised=(recent+recent.shift()-recent.shift(2)-recent.shift(3))/2
    revised=revised.reindex(t.index-1).set_axis(t.index)
    gaps=dict(n=r.count(),missing=int(r.isna().sum()),flipped=int((r*revised<0).sum()),
             first=r.first_valid_index(),last=r.last_valid_index(),positive=int(r.gt(0).sum()))
    return t,r,gaps
def linear(tr,y,w):
    return np.clip(ridge(tr,y,w),.01,.99)
def evaluate(t,r,draws):
    rows=[];earlier=[]
    for q,row in t.iterrows():
        v=r.loc[q:q+3]
        if len(v)!=4 or v.isna().any():continue
        raw=row.to_numpy()
        d=np.sign(v.iloc[0])
        if d==0:continue
        y=classify(v.values[1:],d)
        x=np.r_[raw,d,d*raw]
        b=np.array([v.iloc[0],d])
        prior=[e for e in earlier if e[0]+3<q]
        if len(prior)>=40:
            X=np.stack([e[1] for e in prior])
            Y=np.array([e[2] for e in prior])
            E=np.stack([e[3] for e in prior])
            B=np.stack([e[4] for e in prior])
            n=len(prior)
            def score(values):
                signs=(values+fixed(raw))*d
                event=(signs[:,0]>1e-10)&(signs[:,1]<-1e-10)&(signs[:,2]<-1e-10)
                return (event.sum()+.5)/(len(signs)+1)
            z=draws@np.linalg.cholesky(np.cov(E.T,ddof=0)).T+E.mean(axis=0)
            sd=X.std(axis=0)
            sd[sd<1e-12]=1
            LR=logit(np.column_stack((np.ones(n),(X-X.mean(axis=0))/sd)),Y,
                     np.r_[1,(x-X.mean(axis=0))/sd],np.zeros(10),np.r_[0,np.full(9,4.)])
            rows.append(dict(origin=q,mature=q+3,last=prior[-1][0]+3,n_train=n,side=d,y=y,U=Y.mean(),
                       S=score(E),F=linear(X,Y,x),B=linear(B,Y,b),logistic=LR,gaussian=score(z)))
        earlier.append((q,x,y,v.values[1:]-fixed(raw),b))
    return pd.DataFrame(rows)
def tests(k,z):
    errors=z[["U","S","B","F","logistic","gaussian"]].sub(z.y,axis=0).pow(2)
    events=int(z.y.sum())
    down=int((z.y*(z.side==1)).sum())
    eligible=len(z)>=100 and z.origin.dt.year.nunique()>=20 and min(events,len(z)-events)>=30 and min(down,events-down)>=10
    ok=errors.S.mean()<errors.U.mean()
    checks=[]
    for b in ["B","F","logistic","gaussian"]:
        delta=errors[b]-errors.S
        def gain(mask):return float(delta[mask].sum()/errors.loc[mask,b].sum())
        m=delta.rolling(4).sum().values
        _,i,j=max((m[i]+m[j],i,j) for i in range(3,len(z)-4) for j in range(i+4,len(z)))
        keep=np.ones(len(z),bool);keep[i-3:i+1]=False;keep[j-3:j+1]=False
        r=dict(id=k,base=b,skill=gain(z.y.notna()),blocks=gain(keep),drop=gain(~z.index.isin(delta.nlargest(2).index)),
               early=gain(z.origin.dt.year<2000),recent=gain(z.origin.dt.year>=2000),
               omit=min(gain((z.origin.dt.year>v)|(z.mature.dt.year<v)) for v in range(z.origin.dt.year.min(),z.mature.dt.year.max()+1)),
               **{"phase"+str(n):gain(z.origin.array.asi8%3==n) for n in range(3)})
        ok=ok and r["skill"]>=.01 and min(list(r.values())[3:])>0
        checks.append(r)
    return dict(id=k,asset=k,n=len(z),positive=events,down=down,skill=checks[1]["skill"],pass_screen=bool(ok and eligible),
             outcome="BLOCKED" if not eligible else "EXPLORATORY" if ok else "REJECTED",**errors.mean().to_dict()),checks
def coverage():
    meta=[]; scores=[];checks=[];panel=[];momentum={};lags=[]
    draws=np.random.default_rng(20261216).standard_normal((32768,3))
    base,_=source()
    _,mom,_=annual(base)
    for k in parts:
        a,ref=load(k)
        t,r,status=annual(a)
        meta.append({**ref,**status})
        momentum[k]=r
        z=evaluate(t,r,draws)
        assert (z["last"]<z.origin).all() and z.mature.max()<=pd.Period("2026Q3")
        result,v=tests(k,z)
        print(k,result["n"],result["positive"],round(result["skill"],4),result["outcome"],flush=True)
        scores.append(result);checks+=v;panel.append(z.assign(id=k))
        f=pd.DataFrame({k:r,"g":mom})
        for sample,reg in [("all",f),("early",f.loc[:"1999Q4"]),("recent",f.loc["2000Q1":])]:
            lags.append(leads(reg,[k,"g"]).assign(sample=sample))
    p=Path("r584/editions.csv")
    if p.exists():assert pd.read_csv(p).hash.tolist()==[r["hash"] for r in meta]
    out(pd.DataFrame(meta),p)
    out(pd.DataFrame(scores),"r585/scores.csv")
    out(pd.concat(panel,ignore_index=True),".local/components585.csv")
    out(pd.DataFrame(checks),"r586/challenges.csv")
    out(pd.concat(lags,ignore_index=True),"r587/ordering.csv")
    return pd.DataFrame(momentum)
def additional(a,s,c,ref,k,i):
    z=rolling(a[a.mature<=pd.Period("2026Q3")],s,c,["consumer","investment"],40,i==588)
    if i==588:
        r=metrics(z)
        ok=valid(r)
        eligible=len(z)>=80 and z.origin.dt.year.nunique()>=20 and min(z.y.sum(),len(z)-z.y.sum())>=25
        r["events"]=int(z.y.sum())
    else:
        r,ok=compare(z)
        eligible=len(z)>=100 and z.origin.dt.year.nunique()>=20
    details=[]
    for power in ([2] if i==588 else [2,1]):
        e=z[["S","Sx","C","Cx"]].sub(z.y,axis=0).abs().pow(power)
        if ref:
            raw=a.loc[z.origin,ref].values
            r["benchmark"+str(power)]=np.mean(abs(raw-z.y)**power)
            ok=ok and max(e.Sx.mean(),e.Cx.mean())<r["benchmark"+str(power)]
        for name,idx in [("early",z.origin.dt.year<2000),("late",z.origin.dt.year>=2000),
                    *[("phase"+str(n),z.origin.array.asi8%3==n) for n in range(3)]]:
            x=e[idx].sum()
            gs=1-x.Sx/x.S
            gc=1-x.Cx/x.C
            ok=ok and min(gs,gc)>0
            details.append(dict(id=k,power=power,sample=name,n=idx.sum(),S_gain=gs,C_gain=gc))
    return dict(id=k,asset=k,n=len(z),skill=r["C_gain"],pass_screen=bool(ok and eligible),
                 outcome="BLOCKED" if not eligible else "EXPLORATORY" if ok else "REJECTED",**r),details
def breadth(x):
    f=survey()
    for name,cols in [("consumer",["rcond","rconnd","rcons"]),("investment",["rinvbf","rinvresid"])]:
        f[name]=x[cols].gt(0).mean(axis=1).where(x[cols].notna().all(axis=1))
    a,_=source()
    h=history(a)
    h.index=pd.PeriodIndex(h.index,freq="Q")
    f=f.join(h[["direction","probability"]])
    old=pd.read_csv(".local/r457.csv")
    old=old[(old.axis=="g")&(old.h==2)]
    old.index=pd.PeriodIndex(old.origin,freq="Q")
    f["flip"]=old.y
    markets=assets()
    for i in [588,589,590]:
        rows=[];checks=[]
        for k in (["US_REAL_GDP"] if i!=590 else list(markets)):
            if i==588:
                a=f.assign(y=f.flip,mature=f.index+3)
                s=["probability"]
                c=s+["direction","g","p","gnext"]
                ref="probability"
            elif i==589:
                a=f.assign(y=f.gfirst.shift(-1),mature=f.index+2)
                s=["gknown","g"]
                c=s+["p","p_recent","g_recent","gnext"]
                ref="gnext"
            else:
                a=features(k,markets,f)
                s=["recent","g","p"]
                c=s+["annual","risk"]+(["market"] if k!="market" else [])
                ref=None
            r,b=additional(a,s,c,ref,k,i)
            rows.append(r);checks+=b
        scores=pd.DataFrame(rows)
        out(scores,f"r{i}/scores.csv")
        out(pd.DataFrame(checks),f"r{i}/subsets.csv")
        print(i,scores[["id","n","S_gain","C_gain","outcome"]].round(4).to_string(index=False))
    diag=[]
    for k in ["consumer","investment"]:
        for sample,g in [("all",f),("before",f.loc[:"1999Q4"]),("after",f.loc["2000Q1":])]:
            v=g[[k,"g","gnext"]].copy()
            v["first"]=g.gfirst.shift(-1)
            v=v.dropna()
            diag.append(dict(series=k,period=sample,n=len(v),same=v[k].corr(v.g),lead=v[k].corr(v["first"]),
                             error=v[k].corr(v["first"]-v.gnext)))
    out(pd.DataFrame(diag),"r591/correlation.csv")
if __name__=="__main__":breadth(coverage())
