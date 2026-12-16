"""WEEKLY-CREDIT-DISTRIBUTION 1.0. Same errors, stronger controls and fixed blocks."""
from weekly1336 import data,pd,np,out,nonoverlap
from update import put
from math import ceil,erf,sqrt
refs=["recent","H","P0","D","A","S","C","G"]
keys=["w","h","sample","origin"]
dates=["known","end","mature","last","n_train","y"]
def bootstrap(v,b):
    a=v.to_numpy()
    n,d=a.shape
    blocks=ceil(n/b)
    start=np.arange(n)[:,None]
    totals=a[(start+np.arange(b))%n].sum(axis=1)
    tail=a[(start+np.arange(n-(blocks-1)*b))%n].sum(axis=1)
    rng=np.random.default_rng(20261216)
    count=np.zeros(d,int)
    for j in range(0,99999,2000):
        ix=rng.integers(0,n,size=(min(2000,99999-j),blocks))
        avg=(totals[ix[:,:-1]].sum(axis=1)+tail[ix[:,-1]])/n
        count+=(avg>=2*a.mean(axis=0)).sum(axis=0)
    return (1+count)/100000
def estimates():
    a=data()
    p=pd.read_csv("r1335/paths.csv.gz",parse_dates=["origin","mature","last","end","known"])
    paths=[]
    for (w,h,name),v in p[(p.delay==0)&(p.h<p.w)].groupby(keys[:3]):
        g=a[(a.w==w)&(a.h==h)].sort_values("origin")
        if name=="since2018":g=g[g.origin.dt.year>=2018]
        e=g.error.to_numpy()
        vals=[]
        for b in v.itertuples():
            t=b.n_train
            assert g.mature.iloc[t-1]==b.last<b.origin<=g.mature.iloc[t]
            mean=e[:t].mean();sd=e[:t].std()
            vals.append(.5*(1+erf((b.known_part+mean)/sd/sqrt(2))))
        v=v.copy()
        v["G"]=vals;v["K"]=v.known_part
        paths.append(v)
    q=pd.concat(paths,ignore_index=True).sort_values(keys)
    out(q[keys+dates+["K","E"]+refs],"r1345/main.csv")
    return q
def run():
    p=estimates()
    details=[];tests=[];reports=[]
    for (w,h),g in p.groupby(["w","h"]):
        ok=True;sensitive=True;passes=0
        for name,z in g.groupby("sample"):
            e=z[refs+["E"]].sub(z.y,axis=0).pow(2)
            gap=e[refs].sub(e.E,axis=0)
            years=z.origin.dt.year;last=z.mature.dt.year
            i,j=np.where(z.mature.values[:,None]<z.origin.values[None,:])
            support=len(z)>=156 and years.nunique()>=6 and z.separate.sum()>=20 and min(z.y.sum(),len(z)-z.y.sum())>=25
            ok &= bool(support)
            if name=="all":
                for b in [13,26]:
                    for k,q in zip(refs,bootstrap(gap,b)):
                        adj=min(1.,q*96)
                        passes+=int(adj<=.05)
                        tests.append(dict(w=w,h=h,ref=k,block=b,n=len(z),p=q,adjusted=adj))
                score=float(1-e.E.mean()/e.C.mean())
                n=len(z)
            for k in refs:
                diff=gap[k].to_numpy()
                r=np.argmax(diff[i]+diff[j])
                keep=~np.isin(np.arange(len(z)),[i[r],j[r]])
                def improvement(mask):
                    den=e.loc[mask,k].sum()
                    return diff[mask].sum()/den if den else np.nan
                checks=dict(gain=improvement(years.notna()),separate=improvement(z.separate),regular=improvement(z.extra.eq(0)),
                        omit=min(improvement((years>t)|(last<t)) for t in range(years.min(),last.max()+1)),
                        trim=improvement(keep),recent=improvement(years>=2022),clean=improvement((years>2021)|(last<2020)))
                success=min(checks.values())>0 and (k not in ["S","C","G"] or checks["gain"]>=.01)
                sensitive &= bool(success)
                details.append(dict(w=w,h=h,sample=name,ref=k,n=len(z),base=e[k].mean(),D=e.E.mean(),**checks,pass_check=success))
        reports.append(dict(w=int(w),h=int(h),n=n,C_gain=score,tests_ok=passes,robust=sensitive,
               status="BLOCKED" if not ok else "HISTORICAL_LIMITED" if sensitive and passes==16 else "REJECTED"))
    out(pd.DataFrame(details),"r1345/robustness.csv")
    out(pd.DataFrame(tests),"r1345/tests.csv")
    put("r1345/results.json",dict(n=len(p),tests=len(tests),groups=reports))
    print(reports)
def match():
    info={}
    for name,main,other,ix,exact,cols in [("predictions","main","independent",keys,dates,["K","E"]+refs),
            ("tests","tests","independent_tests",["w","h","ref","block"],["n"],["p"])]:
        def load(f):return pd.read_csv(f"r1345/{f}.csv").set_index(ix).sort_index()
        a=load(main);b=load(other)
        assert a.index.is_unique and a.index.equals(b.index)
        assert (a[exact]==b[exact]).all().all()
        diff=(a[cols]-b[cols]).abs()
        assert (diff<1e-8).all().all(),diff.max()
        info[name]=dict(n=len(a),maxdiff=diff.max().to_dict())
    put("r1345/pairs.json",info)
if __name__=="__main__":
    run();match()
