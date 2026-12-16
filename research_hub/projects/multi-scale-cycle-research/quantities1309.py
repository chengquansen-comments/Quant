"""Separate borrower demand, standards and the joint update. No trading interpretation."""
from quantities1305 import pd,np,out,axes,series
from predict956 import nonoverlap
from reprice1293 import store
from turn422 import ridge
keys=["target","h","offset"]
news=["supply","demand"]
def load():
    x=pd.read_csv("r1190/inputs.csv")
    origin=pd.read_csv("r1304/origins.csv")
    targets=pd.read_csv("r1305/labels.csv")
    a=targets.merge(origin,on="origin",validate="many_to_one").merge(x.drop(columns=["version","last"]),on="origin",validate="many_to_one")
    a=a.dropna(subset=["y","hold","supply_prior","demand_prior","loans","money","loans_prior","money_prior","slope","spread"]+axes)
    for k in ["origin","mature","start","end"]:a[k]=pd.PeriodIndex(a[k],freq="M")
    return a.sort_values("origin")
def predict(g,k):
    small=[k,k+"_prior","supply_prior","demand_prior"]
    big=small+[v for v in series if v!=k]+axes+["spread","slope"]
    assert g.mature.is_monotonic_increasing and g.origin.is_unique
    n=np.searchsorted(g.mature.array.asi8,g.origin.array.asi8,side="left")
    ix=np.flatnonzero(n>=24)
    z=g.iloc[ix][keys+["origin","start","end","mature","history","y","hold"]+news].copy()
    z["last"]=g.mature.iloc[n[ix]-1].values
    z["n_train"]=n[ix]
    assert (z["last"]<z.origin).all()
    z["separate"]=nonoverlap(z.assign(origin=(z.origin+1).dt.to_timestamp(),end=z.end.dt.to_timestamp(how="end")))
    y=g.y.to_numpy()
    z["U"]=[y[:n[i]].mean() for i in ix]
    z["zero"]=0.
    for label,c in [("S",small),("C",big)]:
        for name,add in [("both",[]),("demand",["supply"]),("supply",["demand"]),("x",news)]:
            X=g[c+add].to_numpy()
            z[label+name]=[ridge(X[:n[i]],y[:n[i]],X[i]) for i in ix]
            if name=="x":
                coefs=[]
                for i in ix:
                    a=X[:n[i]]
                    sd=a.std(axis=0);sd[sd<1e-12]=1
                    w=(a-a.mean(axis=0))/sd
                    b=np.linalg.solve(w.T@w+4*np.eye(w.shape[1]),w.T@(y[:n[i]]-y[:n[i]].mean()))
                    coefs.append(b[-2:]/sd[-2:])
                z[[label+"_supply",label+"_demand"]]=np.asarray(coefs)
    return z
def score(z,field):
    predictors=news if field=="both" else [field]
    minside=min(min((z[k]>0).sum(),(z[k]<0).sum()) for k in predictors)
    yr=z.origin.dt.year;last=z.mature.dt.year
    i,j=np.where(z.end.array.asi8[:,None]<=z.origin.array.asi8[None,:])
    dry=len(z)>=60 and minside>=10 and yr.nunique()>=8 and z.separate.sum()>=20
    record=dict(n=len(z),years=yr.nunique(),least=minside,independent=z.separate.sum(),first=z.origin.min(),last=z.origin.max())
    yes=True
    for p in [2,1]:
        suffix="" if p==2 else "_abs"
        alt=z[["U","zero","hold"]].sub(z.y,axis=0).abs().pow(p).mean()
        record.update({k+suffix:v for k,v in alt.items()})
        for b in ["S","C"]:
            base=(z[b+field]-z.y).abs().pow(p)
            new=(z[b+"x"]-z.y).abs().pow(p)
            delta=(base-new).to_numpy()
            r=np.argmax(delta[i]+delta[j])
            mask=~np.isin(np.arange(len(z)),[i[r],j[r]])
            def gain(v):
                den=base[v].sum()
                return delta[v].sum()/den if den>0 else np.nan
            diag=dict(gain=gain(yr.notna()),drop=gain(mask),separate=gain(z.separate),
               year=min(gain((yr>q)|(last<q)) for q in range(yr.min(),last.max()+1)),published=gain(z.history=="published"),
               pandemic=gain((last<2020)|(yr>2021)),crisis=gain((last<2008)|(yr>2009)))
            yes &= new.mean()<alt.min() and (p==1 or diag["gain"]>=.01) and all(u>0 for u in diag.values())
            record[b+suffix]=base.mean();record[b+"x"+suffix]=new.mean()
            record.update({b+"_"+k+suffix:v for k,v in diag.items()})
    return dict(**record,pass_screen=bool(yes and dry),outcome="BLOCKED" if not dry else "EXPLORATORY" if yes else "REJECTED")
def run():
    a=load()
    rows=[];paths=[];coefs=[]
    for gname,v in a.groupby(keys):
        info=dict(zip(keys,gname))
        for mode,d in [("all",v),("published",v[v.history=="published"])]:
            z=predict(d,gname[0])
            z["sample"]=mode
            paths.append(z)
            for field in ["both"]+news:
                rows.append(dict(**info,sample=mode,field=field,**score(z,field)))
            for b in ["S","C"]:
                for k in news:
                    coef=z[b+"_"+k]
                    coefs.append(dict(**info,sample=mode,model=b,field=k,n=len(coef),negative=(coef<0).sum(),
                          mean=coef.mean(),median=coef.median(),last=coef.iloc[-1]))
    store(pd.concat(paths,ignore_index=True),"r1306/paths.csv.gz")
    m=pd.DataFrame(rows)
    out(m,"r1307/metrics.csv")
    out(pd.DataFrame(coefs),"r1308/sign.csv")
    scores=[]
    for (k,h,l,field),v in m.groupby(keys+["field"]):
        assert len(v)==2
        r=v[v["sample"]=="all"].iloc[0]
        small=v[v["sample"]=="published"].iloc[0]
        enough=v.outcome.ne("BLOCKED").all()
        ok=v.pass_screen.all()
        scores.append(dict(id=f"SLOOS-{k}-{h}-{l}-{field}",asset=k,h=h,offset=l,field=field,n=r.n,independent=r.independent,
            skill=r.C_gain,simple=r.S_gain,after=r.C_published,public_n=small.n,public_gain=small.C_gain,
            pass_screen=ok,outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED"))
    out(pd.DataFrame(scores),"r1309/scores.csv")
    print(m.groupby(["sample","outcome"]).size(),len(pd.concat(paths)))
if __name__=="__main__":run()
