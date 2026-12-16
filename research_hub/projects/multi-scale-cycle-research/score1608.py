"""BRENT-CLOCK 1.0. Fit post-publication log moves with predictors frozen before the first subsequent quote."""
from clock1605 import pd,np,out,Path,store
from eurofx1510 import ridge,nonoverlap
keys=["measure","h","delay"]
def compare(g,k,b):
    g=g.sort_values("day").reset_index(drop=True)
    sep=nonoverlap(g.assign(origin=g.day,end=g.mature+pd.Timedelta(days=1)))
    i,j=np.where(g.mature.values[:,None]<g.day.values[None,:])
    smallest=min(g.assumption.gt(0).sum(),g.assumption.lt(0).sum())
    ok=len(g)>=60 and sep.sum()>=20 and smallest>=12 and g.day.dt.year.nunique()>=10
    info=dict(n=len(g),independent=sep.sum(),least=smallest,support=ok,shared=g.shared.sum(),model=k,ref=b)
    for name,p in [("mse",2),("mae",1)]:
        loss=(g[b]-g.truth).abs()**p
        delta=loss-(g[k]-g.truth).abs()**p
        vec=delta.to_numpy()
        top=np.argmax(vec[i]+vec[j])
        def gain(mask):return delta[mask].sum()/loss[mask].sum()
        effect=dict(full=gain(g.day.notna()),shared=gain(g.shared),split=gain(sep),
                    trim=gain(~np.isin(np.arange(len(g)),[i[top],j[top]])),
                    omit=min(gain((g.day.dt.year>t)|(g.mature.dt.year<t)) for t in g.mature.dt.year.unique()))
        ok &= min(effect.values())>0 and (p==1 or effect["full"]>=.01)
        info.update({name+"_"+w:u for w,u in effect.items()})
    return dict(**info,pass_screen=bool(ok))
def train(g):
    a=g.sort_values("day")
    assert a.mature.is_monotonic_increasing and a.day.is_unique and (a.known<a.day).all() and (a.day<a.origin).all()
    n=np.searchsorted(a.mature.values,a.day.values,side="left")
    ix=np.flatnonzero(n>=24)
    z=a.iloc[ix].copy()
    z["n_train"]=n[ix];z["last"]=a.mature.iloc[n[ix]-1].array
    assert (z["last"]<z.day).all()
    s=["r21","v21"];c=s+["r5","v5","r63","v63","age","since","HICP","RGDP"]
    y=a.truth.to_numpy()
    z["U"]=[np.mean(y[:n[i]]) for i in ix]
    for k,cols in [("S",s),("C",c),("Sx",s+["assumption"]),("Cx",c+["assumption"])]:
        x=a[cols].to_numpy(float)
        assert np.isfinite(x).all()
        z[k]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix]
    return z
def shared(v):
    v["shared"]=v.groupby(["delay","period"]).h.transform("size")==12
    return v
def run():
    for n in range(1606,1609):Path("r"+str(n)).mkdir(exist_ok=True)
    d=shared(pd.read_csv("r1604/paths.csv.gz",parse_dates=["day","origin","known","mature"]))
    direct=pd.DataFrame([dict(zip(keys,key),**compare(g,"agg",b)) for key,g in d.groupby(keys)
                         for b in ["hold","old","stale","recent","median"]])
    out(direct,"r1606/levels.csv")
    paths=shared(pd.concat([train(g) for _,g in d.groupby(keys)],ignore_index=True))
    store(paths,"r1607/paths.csv.gz")
    model=pd.DataFrame([dict(zip(keys,key),**compare(g,k+"x",b)) for key,g in paths.groupby(keys) for k in ["S","C"]
                        for b in [k,"hold","recent","U"]])
    out(model,"r1608/checks.csv")
    summary=[]
    for key,g in d[d.delay==0].groupby(["measure","h"]):
        t,h=key
        def lookup(table,who,ref):
            x=table[(table.measure==t)&(table.h==h)&table.delay.eq(0)&(table.model==who)&(table.ref==ref)]
            assert len(x)==1
            return x.iloc[0]
        q=lookup(direct,"agg","hold")
        r=lookup(model,"Cx","C")
        summary.append(dict(measure=t,h=h,n=len(g),direct=q.mse_full,direct_abs=q.mae_full,
             direct_split=q.mse_split,independent=q.independent,vs_visible=lookup(direct,"agg","stale").mse_full,
             trained=r.n,increment=r.mse_full,simple=lookup(model,"Sx","S").mse_full,
             vs_flat=lookup(model,"Cx","hold").mse_full,trained_split=r.independent))
    out(pd.DataFrame(summary),"r1608/summary.csv")
    scores=[]
    for mode,table in [("direct",direct),("increment",model)]:
        for h,g in table[table.measure!="fixed"].groupby("h"):
            who,b=("agg","hold") if mode=="direct" else ("Cx","C")
            r=g[(g.measure=="avg")&g.delay.eq(0)&(g.model==who)&(g.ref==b)].iloc[0]
            passed=g.pass_screen.all()
            scores.append(dict(id=f"BRENT-{mode}-{h}",asset="BRENT",h=h,model=mode,n=r.n,skill=r.mse_full,independent=r.independent,
                pass_screen=passed,outcome="BLOCKED" if not g.support.all() else "EXPLORATORY" if passed else "REJECTED"))
    out(pd.DataFrame(scores),"r1608/scores.csv")
    print(pd.DataFrame(summary).round(3).to_string(index=False))
if __name__=="__main__":run()
