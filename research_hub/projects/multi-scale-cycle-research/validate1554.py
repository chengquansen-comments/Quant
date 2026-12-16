"""ECB-SPF-BOUNDS 1.1. Least favorable Brier vs six frozen controls."""
from bounds1553 import pd,np,out,nonoverlap
from validate1534 import test
from update import put
from math import erf,sqrt
refs=["S","L","hard","half","E","G"]
ids=["axis","period","target"]
exact=["origin","mature","y","n_train","last"]
nums=["lower","upper","best","worst"]+refs
def estimates(k,g):
    z=g.sort_values("origin")
    assert z.mature.is_monotonic_increasing and z.period.is_unique
    n=np.searchsorted(z.mature.values,z.origin.values,side="left")
    assert np.array_equal(n,z.n_train.to_numpy())
    i=np.flatnonzero(n>=24)
    a=z.iloc[i].copy()
    a["last"]=z.mature.iloc[n[i]-1].array
    a["S"]=a.base;a["L"]=a.hold.ge(2).astype(int) if k=="HICP" else a.hold.lt(0).astype(int)
    a["hard"]=a.point;a["half"]=.5
    a["separate"]=nonoverlap(a.assign(end=a.mature+pd.Timedelta(days=1)))
    r=(z.actual-z.value).to_numpy()
    empirical=[];gaussian=[]
    for j in i:
        sample=r[:n[j]]
        v=z.value.iloc[j]
        if k=="HICP":
            empirical.append((sample+v>=2-1e-10).mean())
            distance=v+sample.mean()-2
        else:
            empirical.append((sample+v<-1e-10).mean())
            distance=-v-sample.mean()
        gaussian.append(.5*(1+erf(distance/(sample.std()*sqrt(2)))))
    a["E"]=empirical;a["G"]=gaussian
    return a
def run():
    z=pd.read_csv("r1548/intervals.csv",parse_dates=["origin","mature"]).query("h==1 & label!='slower'")
    x=pd.read_csv("r1542/measurements.csv").query("h==1")[ids+["hold","value","y"]].rename(columns={"y":"actual"})
    a=z.merge(x,on=ids,validate="one_to_one")
    assert len(a)==len(z)
    forecasts=[];diagnostics=[];tests=[];reports=[]
    for k,g in a.groupby("axis"):
        v=estimates(k,g)
        forecasts.append(v[ids+exact+nums])
        i,j=np.where(v.mature.values[:,None]<v.origin.values[None,:])
        good=True;passes=0
        sufficient=len(v)>=60 and v.year.nunique()>=12 and v.separate.sum()>=20 and min(v.y.sum(),len(v)-v.y.sum())>=15
        for ref in refs:
            base=(v.y-v[ref])**2
            delta=base-v.worst
            vec=delta.to_numpy()
            best=np.argmax(vec[i]+vec[j])
            keep=~np.isin(np.arange(len(v)),[i[best],j[best]])
            def gain(mask):
                den=base[mask].sum()
                return delta[mask].sum()/den if den else np.nan
            d=dict(gain=gain(v.year.notna()),trim=gain(keep),split=gain(v.separate),clean=gain(~v.year.between(2020,2022)),
                  omit=min(gain(v.year!=y) for y in v.year.unique()))
            good &= d["gain"]>=.01 and all(q>0 for q in d.values())
            if ref=="E":score=d["gain"]
            diagnostics.append(dict(axis=k,ref=ref,n=len(v),base=base.mean(),worst=v.worst.mean(),best=v.best.mean(),**d))
            for length in [1,2]:
                p=test(v,delta,length);adj=min(1.,p*96)
                passes+=int(adj<=.05)
                tests.append(dict(axis=k,ref=ref,block=length,n=len(v),p=p,adjusted=adj))
        reports.append(dict(axis=k,n=len(v),events=int(v.y.sum()),independent=int(v.separate.sum()),skill=float(score),
             robust=bool(good),passed=passes,status="BLOCKED" if not sufficient else "HISTORICAL_LIMITED" if passes==12 and good else "REJECTED"))
    tab=pd.concat(forecasts,ignore_index=True)
    out(tab,"r1554/main.csv");out(pd.DataFrame(tests),"r1554/tests.csv")
    out(pd.DataFrame(diagnostics),"r1554/controls.csv")
    put("r1554/results.json",dict(n=len(tab),tests=len(tests),groups=reports))
    print(reports)
def match():
    info={}
    for name,other,key,columns,metrics in [("main","independent",ids,exact,nums),("tests","independent_tests",["axis","ref","block"],["n"],["p"])]:
        def read(f):return pd.read_csv("r1554/"+f+".csv").set_index(key).sort_index()
        a=read(name);b=read(other)
        assert a.index.equals(b.index) and a.index.is_unique
        assert a[columns].eq(b[columns]).all().all()
        gap=(a[metrics]-b[metrics]).abs().max()
        assert gap.max()<1e-8,gap
        info[name]=dict(n=len(a),maxdiff=gap.to_dict())
    put("r1554/pairs.json",info)
if __name__=="__main__":run();match()
