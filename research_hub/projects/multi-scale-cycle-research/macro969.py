"""POST-RELEASE-MACRO 1.0. Event-month panel at 1, 3, 6 and 12 complete economic months."""
from future964 import pd,np,out,axes,terms
from turn422 import rolling
def assess(g,event,k,h):
    x=g.set_index("origin").sort_index().dropna(subset=["hold","y"])
    assert x.index.is_unique
    s=[k,k+"_prior"];c=axes+[t+"_prior" for t in axes]+["slope","spread"]
    z=rolling(x,s,c,["v1","v2"],24,False)
    if z.empty:return None
    z["side"]=x.loc[z.origin,"side"].values
    z["period"]=x.loc[z.origin,"period"].values
    z["hold"]=x.loc[z.origin,"hold"].values
    z["event"]=event;z["k"]=k;z["h"]=h
    assert (z["last"]<z.origin).all() and (z.mature==z.origin+h+2).all()
    separate=[];last=None
    for t in z.origin:
        free=last is None or last+h<=t
        separate.append(free)
        if free:last=t
    z["separate"]=separate
    valid=x.dropna(subset=c+["v1","v2"])
    history=[]
    for r in z.itertuples():
        trained=valid[valid.mature<r.origin]
        assert len(trained)==r.n_train
        signs=np.sign(trained.y).value_counts()
        top=signs[signs==signs.max()]
        history.append(top.index[0] if len(top)==1 else np.sign(trained.y.mean()))
    z["history"]=history
    known=z.origin.dt.year
    eligible=(len(z)>=60 and known.nunique()>=8 and sum(separate)>=20 and
                 min((z.side<0).sum(),(z.side>0).sum())>=10)
    ok=True;results={};extra=[]
    starts=z.origin.array.asi8
    candidates=np.where(starts[:,None]+h<=starts[None,:])
    for p in [2,1]:
        err=z[["U","hold","S","C","Sx","Cx"]].sub(z.y,axis=0).abs().pow(p)
        for b in ["S","C"]:
            ref=err[b]
            diff=ref-err[b+"x"]
            def score(mask):
                den=ref[mask].sum()
                return diff[mask].sum()/den if den else np.nan
            def exc(y,i=0):return (known>y+i)|(z.mature.dt.year<y)
            trim=np.nan
            if len(candidates[0]):
                i,j=candidates
                pos=np.argmax(diff.values[i]+diff.values[j])
                trim=score(~z.index.isin([i[pos],j[pos]]))
            annual=[score(exc(y)) for y in range(known.min(),z.mature.dt.year.max()+1) if exc(y).any()]
            value=score(z.y.notna())
            diag=dict(drop=trim,separate=score(z.separate),omit=min(annual) if annual else np.nan,ex=score(exc(2020,1)))
            ok &= bool(all(v>0 for v in diag.values()) and (value>=.01 if p==2 else value>0)
                       and err[b+"x"].mean()<min(err.U.mean(),err.hold.mean()))
            extra.append(dict(event=event,k=k,h=h,power=p,b=b,n=len(z),gain=value,**diag))
            results[b+("_gain" if p==2 else "_mae")]=value
        results.update({lab if p==2 else lab+"_abs":v for lab,v in err.mean().items()})
    sign=np.sign(z.y)
    for name in ["U","hold","S","C","Sx","Cx","history"]:
        results[name+"_correct"]=(np.sign(z[name])==sign).mean()
    row=dict(id=f"{event}-{k}-{h}",asset=k,event=event,h=h,n=len(z),distinct=sum(separate),
        years=known.nunique(),plus=(z.side>0).sum(),minus=(z.side<0).sum(),ties=sign.eq(0).sum(),
        first=z.origin.min(),end=z.origin.max(),skill=results["C_gain"],pass_screen=bool(eligible and ok),
        outcome="BLOCKED" if not eligible else "EXPLORATORY" if ok else "REJECTED",**results)
    return row,z,extra
def benchmark(z):
    rows=[]
    for (event,k),g in z.groupby(["event","k"]):
        joint=set.intersection(*(set(g[g.h==v].origin) for v in terms))
        for h,w in g.groupby("h"):
            v=w[w.origin.isin(joint)]
            if v.empty:continue
            loss=v[["U","S","C","Sx","Cx","hold"]].sub(v.y,axis=0).pow(2).mean()
            rows.append(dict(event=event,k=k,h=h,n=len(v),S_gain=1-loss.Sx/loss.S,C_gain=1-loss.Cx/loss.C,
                  accuracy=(np.sign(v.Cx)==np.sign(v.y)).mean(),base_accuracy=(np.sign(v.C)==np.sign(v.y)).mean(),**loss.to_dict()))
    out(pd.DataFrame(rows),"r967/common.csv")
def connect(z):
    p=pd.read_csv("r954/origins.csv.gz")
    logs=[]
    for k in ["SPY","SOXX_SPY","TLT","BTC_spot","ETH_spot"]:
        s=p[p.asset==k]
        mapping={1:30,3:90,6:180,12:365} if k.endswith("spot") else {1:21,3:63,6:126,12:252}
        for h,n in mapping.items():
            v=s[s.h==n]
            for (event,q),g in z[z.h==h].groupby(["event","k"]):
                x=g.merge(v[v.event==event],on="period",suffixes=("","_market"),validate="one_to_one")
                if not len(x):continue
                old=(x.y-x.C)**2
                delta=old-(x.y-x.Cx)**2
                b=(x.truth-x.C_market)**2
                dx=b-(x.truth-x.Cx_market)**2
                logs.append(dict(event=event,macro=q,asset=k,months=h,days=n,n=len(x),economic_gain=delta.sum()/old.sum(),
                          market_gain=dx.sum()/b.sum(),both=(delta.gt(0)&dx.gt(0)).sum(),
                          rank=delta.rank().corr(dx.rank()) if len(x)>=12 else None))
    out(pd.DataFrame(logs),"r968/shared.csv")
def run():
    f=pd.read_csv(".local/macro964.csv")
    for k in ["origin","mature"]:f[k]=pd.PeriodIndex(f[k],freq="M")
    stats=[];panels=[];checks=[]
    for (event,k,h),g in f.groupby(["event","k","h"]):
        ans=assess(g,event,k,h)
        if ans is None:continue
        info,z,diag=ans
        stats.append(info);panels.append(z);checks+=diag
    report=pd.DataFrame(stats)
    z=pd.concat(panels,ignore_index=True)
    out(report,"r965/scores.csv");out(z,"r965/predictions.csv")
    out(pd.DataFrame(checks),"r966/robustness.csv")
    benchmark(z);connect(z)
    out(report.groupby(["event","h","outcome"]).agg(tests=("n","size"),min_n=("n","min"),max_n=("n","max"),min_ind=("distinct","min"),
           max_ind=("distinct","max")).reset_index(),"r969/coverage.csv")
    print(report.groupby(["event","outcome"]).size())
    print(report[report.pass_screen][["id","n","C_gain","S_gain"]])
if __name__=="__main__":run()
