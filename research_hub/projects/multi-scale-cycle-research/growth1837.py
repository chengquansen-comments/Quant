"""ACTIVITY. Reference months and forecast horizons are different indexes."""
from days1826 import pd,np,out,store,Path
from turn422 import ridge
from predict956 import nonoverlap
from support1827 import signals
import hashlib
cache=Path(".local/activity1837")
def matrix(a,x):
    b=np.vstack([a,x])
    r=np.empty_like(b,dtype=float)
    for j,col in enumerate(b.T):
        train=np.sort(col[:-1])
        r[:,j]=(train.searchsorted(col)+train.searchsorted(col,side="right"))/(2.*len(train))
    return r
def forecasts(g,k,s,c,extra,minimum):
    g=g.sort_values("origin").reset_index(drop=True)
    assert g.mature.is_monotonic_increasing and g.origin.is_unique
    n=g.mature.searchsorted(g.origin,side="left")
    y=g.truth.to_numpy()
    data=g[c+extra].to_numpy(float)
    assert np.isfinite(data).all() and np.isfinite(y).all() and s==c[:len(s)]
    rows=[]
    for i in np.flatnonzero(n>=minimum):
        j=n[i]
        assert g.mature.iloc[j-1]<g.origin.iloc[i] and j<=i
        row=dict(i=i,n_train=j,latest=g.mature.iloc[j-1],U=y[:j].mean())
        raw=np.vstack([data[:j],data[i]])
        for kind,b in [("rank",matrix(raw[:-1],raw[-1])),("raw",raw)]:
            item=dict(**row,kind=kind)
            for label,L in [("S",len(s)),("B",len(c))]:
                for var,add in [("",[])]+[(v,[len(c)+j0]) for j0,v in enumerate(extra)]:
                    x=b[:,list(range(L))+add]
                    item[label+var]=ridge(x[:-1],y[:j],x[-1])
            rows.append(item)
    if not rows:return pd.DataFrame()
    v=pd.DataFrame(rows)
    return v.join(g,on="i").drop(columns="i")
def estimate():
    a=pd.read_csv("r1828/inputs.csv",parse_dates=["origin"])
    b=pd.read_csv("r1829/labels.csv.gz",parse_dates=["origin","mature","start","end"])
    d=b.merge(a,how="left",on=["period","origin","clock"],validate="many_to_one")
    assert d.complete.all() and d.first_in_month.all()
    out(d.groupby(["axis","clock","h"]).agg(start=("origin","min"),end=("origin","max"),n=("origin","size"),
           first_label=("mature","min"),last_label=("mature","max")).reset_index(),"r1832/inputs.csv")
    rows=[]
    for (_,k,h),g in d.groupby(["clock","axis","h"]):
        other="P" if k=="I" else "I"
        s=[k,k+"_one",k+"_prior"]
        c=s+[other,other+"_one",other+"_prior","I_age","P_age","M","M_phase","C","C_age"]
        rows.append(forecasts(g,k,s,c,["headline","net"],36))
    v=pd.concat(rows,ignore_index=True)
    v["common"]=v.groupby(["clock","axis","kind","origin"]).h.transform("size").eq(5)
    cols=["clock","axis","kind","h","period","origin","mature","n_train","latest","strict","common",
          "truth","carry","U","net","headline","S","B","Snet","Bnet","Sheadline","Bheadline"]
    v=v[cols].copy()
    v["zero"]=0.
    store(v,cache/"paths.csv.gz")
    f=cache/"paths.csv.gz"
    out(pd.DataFrame([dict(file=f.name,n=len(v),sha256=hashlib.sha256(f.read_bytes()).hexdigest())]),"r1833/digest.csv")
    return v
def loss_gain(a,b,mask):
    den=b[mask].sum()
    return a[mask].sum()/den if den>0 else np.nan
def measure(g,var):
    v=g.reset_index(drop=True)
    sep=nonoverlap(v.assign(end=v.mature+pd.Timedelta(days=1)))
    yr=v.origin.dt.year.to_numpy()
    end=v.mature.dt.year.to_numpy()
    strict=v.strict.to_numpy()
    all_=np.ones(len(v),dtype=bool)
    checks=dict(full=all_,sep=sep,common=v.common.to_numpy(),strict=strict,
        crisis=(end<2008)|(yr>2009),covid=(end<2020)|(yr>2021))
    def least(mask):
        a=v.loc[mask,var]
        return min((a>0).sum(),(a<0).sum())
    i,j=np.where(v.mature.values[:,None]<v.origin.values[None,:])
    support=len(v)>=80 and len(set(yr))>=10 and sep.sum()>=20 and least(all_)>=15 and strict.sum()>=60 and least(strict)>=12
    info=dict(n=len(v),separate=sep.sum(),strict_n=strict.sum(),min_sign=least(all_),strict_min=least(strict),
              common_n=v.common.sum(),years=len(set(yr)),support=bool(support))
    ok=True;positive=True
    labels=["zero","U","carry","S","B","Snet","Bnet","Sheadline","Bheadline"]
    err=np.abs(v[labels].to_numpy()-v.truth.to_numpy()[:,None])
    for m,pow_ in [("mae",1),("mse",2)]:
        losses=dict(zip(labels,(err**pow_).T))
        best=min(losses[f].mean() for f in labels[:3])
        for base in ["S","B"]:
            orig=losses[base]
            new=losses[base+var]
            delta=orig-new
            peak=np.argmax(delta[i]+delta[j])
            a,b=i[peak],j[peak]
            gain=lambda mask:loss_gain(delta,orig,mask)
            test={k:gain(mask) for k,mask in checks.items()}
            test.update(trim=gain(~np.isin(np.arange(len(v)),[a,b])),
                delete=min(gain((end<t)|(yr>t)) for t in np.unique(yr)),best=1-new.mean()/best)
            if var=="net":test["headline"]=1-new.mean()/losses[base+"headline"].mean()
            info.update({m+"_"+base+"_"+k:z for k,z in test.items()})
            info.update({m+"_"+base+"_first":v.period[a],m+"_"+base+"_second":v.period[b]})
            positive &= test["full"]>0
            ok &= (pow_==1 or test["full"]>=.01) and all(w>0 for w in test.values())
    return dict(**info,positive=bool(positive),gates=bool(ok))
def score(v):
    keys=["axis","h","clock","kind"]
    d=pd.DataFrame([dict(zip(keys,k),feature=f,**measure(g,f)) for k,g in v.groupby(keys) for f in ["net","headline"]])
    out(d,"r1834/metrics.csv")
    main=d.query("clock=='release' and kind=='rank'")
    out(main[["axis","feature","h","n","common_n","separate","strict_n","min_sign","mse_B_full","mse_B_common","mse_B_sep","mse_B_covid","mse_B_trim","mse_B_strict"]],"r1835/robust.csv")
    out(d[["axis","feature","h","clock","kind","mse_B_full","mae_B_full","mse_S_full","mae_S_full","mse_B_best","gates"]],"r1836/clocks.csv")
    rows=[]
    for (k,f,h),g in d.groupby(["axis","feature","h"]):
        r=g.query("clock=='release' and kind=='rank'").iloc[0]
        ok=r.support and r.gates and g.positive.all()
        rows.append(dict(id=f"ACTIVITY-{k}-{f}-{h}",asset=k,feature=f,h=h,n=r.n,separate=r.separate,
            skill=r.mse_B_full,simple=r.mse_S_full,absolute=r.mae_B_full,best=r.mse_B_best,
            pass_screen=bool(ok),outcome="BLOCKED" if not r.support else "EXPLORATORY" if ok else "REJECTED"))
    x=pd.DataFrame(rows)
    out(x,"r1837/scores.csv")
    print(x[["asset","feature","h","n","separate","skill","simple","absolute","best","outcome"]].round(4).to_string(index=False))
if __name__=="__main__":
    for i in range(1832,1838):Path("r"+str(i)).mkdir(exist_ok=True)
    cache.mkdir(exist_ok=True)
    score(estimate())
