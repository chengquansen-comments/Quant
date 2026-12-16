"""VIX-OFFSET 1.0. Compare against the freely estimated conditional slope as well as raw levels."""
from implied1255 import pd,np,out
from predict956 import nonoverlap
from validate981 import check
from update import put
tags=["h","mode","regime","sample","vintage"]
bench=["U","hold","price","raw"]
def run():
    z=pd.read_csv("r1256/paths.csv.gz",parse_dates=["origin","last","mature","end","day"])
    a=pd.read_csv(".local/vol1254.csv",parse_dates=["origin","mature","end","day"])
    rows=[];paths=[];tests=[]
    for k,g in z[z.h.isin([21,30])].groupby(tags):
        h,mode,regime,sample,version=k
        d=a[(a.h==h)&(a["mode"]==mode)&(a.regime==regime)].sort_values("origin")
        if sample=="clean":d=d[(d.day.dt.year>2021)|(d.mature.dt.year<2020)]
        g=g.sort_values("origin").copy()
        raw=d[version].to_numpy();y=d.truth.to_numpy()
        n=np.searchsorted(d.mature.values,g.origin.values,side="left")
        assert (n==g.n_train).all()
        ols=[]
        for t,i in enumerate(n):
            x=raw[:i];target=y[:i];mu=x.mean()
            slope=(x-mu)@(target-target.mean())/((x-mu)@(x-mu))
            ols.append(target.mean()+slope*(g.raw.iloc[t]-mu))
        g["ols"]=ols
        paths.append(g[tags+["day","origin","end","last","mature","n_train","truth","bias","ols"]+bench])
        e=g[bench+["bias","ols"]].sub(g.truth,axis=0).abs()
        main=k[1:]==("base","fast","all","prior")
        for power in [1,2]:
            loss=e.pow(power)
            for name in bench+["ols"]:
                delta=loss[name]-loss.bias
                def gain(mask):return float(delta[mask].sum()/loss.loc[mask,name].sum())
                result=dict(zip(tags,k),power=power,control=name,n=len(g),gain=gain(g.index),base=loss[name].mean(),model=loss.bias.mean())
                ok=result["gain"]>=(0. if name=="ols" else .01 if power==2 else 0.)
                if main and name!="ols":
                    years=g.day.dt.year;end=g.mature.dt.year
                    i,j=np.where(g.end.values[:,None]<=g.origin.values[None,:])
                    w=delta.to_numpy()
                    peak=np.argmax(w[i]+w[j])
                    mask=~g.index.isin(g.index[[i[peak],j[peak]]])
                    diag=dict(drop=gain(mask),year=min(gain((years>q)|(end<q)) for q in range(years.min(),end.max()+1)),
                         clean=gain((years>2021)|(end<2020)),independent=gain(nonoverlap(g)),recent=gain(years>=2019))
                    ok &= min(diag.values())>0
                    result.update(diag)
                    if power==2:
                        for L in [3,6]:
                            p=check(w,L)
                            tests.append(dict(h=int(h),L=L,control=name,p=p,adjusted=min(p*576,1)))
                result.update(pass_rule=bool(ok),binding=bool(name!="ols" or main))
                rows.append(result)
    f=pd.concat(paths,ignore_index=True)
    out(f,"r1260/primary.csv")
    metrics=pd.DataFrame(rows)
    out(metrics,"r1260/criteria.csv")
    final=[]
    for h in [21,30]:
        v=metrics[metrics.h.eq(h)&metrics.binding]
        main=v.query("mode=='base' and regime=='fast' and vintage=='prior' and sample=='all'")
        adj=max(t["adjusted"] for t in tests if t["h"]==h)
        valid=bool(v.pass_rule.all() and adj<=.05)
        r=main.query("control=='raw' and power==2").iloc[0]
        print(h,len(v),sum(~v.pass_rule),adj)
        print(main[["control","power","gain","pass_rule"]].round(5).to_string(index=False))
        final.append(dict(h=h,n=int(r.n),skill=float(r.gain),criterion_failures=int(sum(~v.pass_rule)),max_adj=adj,
                         status="CONFIRMED" if valid else "REJECTED"))
    put("r1260/results.json",dict(n=len(f),family=576,draws=499999,groups=final,tests=tests))
if __name__=="__main__":run()
