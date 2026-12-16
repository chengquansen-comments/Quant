"""ECB-REFERENCE-TURN 1.1. Confirm term forecasts, independent of event-dating interpretations."""
from reference1545 import pd,np,out
from turn422 import ridge
from validate1534 import test
from predict956 import nonoverlap
from update import put
keys=["period","h","target"]
dates=["origin","mature","last","n_train"]
values=["hold","previous","y","forecast","vote","mean","median","fixed","S","C","Sx","Cx"]
direct=["hold","mean","median","fixed","vote","S","C"]
def prepare():
    base=pd.read_csv("r1541/targets.csv",parse_dates=["origin"]).query("axis=='RGDP' & h==1 & origin==origin")
    base=base.dropna(subset=["origin"])
    base.index=pd.PeriodIndex(base.reference,freq="Q")
    assert base.index.is_unique and base.index.is_monotonic_increasing
    d=pd.read_csv("r1542/measurements.csv",parse_dates=["origin","mature"]).query("axis=='RGDP'").copy()
    records=[]
    for q in d.itertuples():
        ref=pd.Period(q.reference)
        available=base[base.origin<q.origin]
        if len(available)<8:continue
        old=available.hold.reindex(pd.period_range(ref-4,ref-1,freq="Q"))
        if not old.notna().all():continue
        assert abs(available.hold.mean()-q.mean)<1e-7
        records.append(dict(period=q.period,h=q.h,origin=q.origin,mature=q.mature,target=q.target,y=q.y,previous=old.iloc[-1],hold=q.hold,
             forecast=q.value,vote=q.median_vote,mean=q.mean,median=available.hold.median(),fixed=2.,speed=q.hold-old.iloc[-1],
             average=(old.tail(3).sum()+q.hold)/4,over_year=q.hold-old.iloc[0]))
    return pd.DataFrame(records)
def forecast(g):
    a=g.sort_values("origin")
    assert a.origin.is_unique and a.mature.is_monotonic_increasing
    n=np.searchsorted(a.mature.values,a.origin.values,side="left")
    ix=np.flatnonzero(n>=24)
    z=a.iloc[ix].copy()
    z["last"]=a.mature.iloc[n[ix]-1].array;z["n_train"]=n[ix]
    assert (z["last"]<z.origin).all()
    s=["hold","speed"];c=s+["average","over_year"]
    for name,cols in [("S",s),("C",c),("Sx",s+["forecast"]),("Cx",c+["forecast"])]:
        x=a[cols].to_numpy();y=a.y.to_numpy()
        z[name]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix]
    z["year"]=z.target.str[:4].astype(int)
    z["separate"]=nonoverlap(z.assign(end=z.mature+pd.Timedelta(days=1)))
    return z
def run():
    base=prepare();paths=[];tests=[];stats=[];direction=[];reports=[]
    for h,g in base.groupby("h"):
        z=forecast(g)
        paths.append(z[keys+dates+values])
        okay=True;count=0
        for model,ref in [("forecast",k) for k in direct]+[("Sx","S"),("Cx","C")]:
            e=(z.y-z[model]).abs();b=(z.y-z[ref]).abs()
            delta=b**2-e**2
            gain=delta.sum()/b.pow(2).sum();absolute=1-e.sum()/b.sum()
            worst=min(delta[z.year!=t].sum()/b[z.year!=t].pow(2).sum() for t in z.year.unique())
            okay &= min(gain,absolute,worst)>0
            stats.append(dict(h=h,model=model,ref=ref,n=len(z),error=e.mean(),base=b.mean(),change=absolute,
              mse=e.pow(2).mean(),mse_base=b.pow(2).mean(),gain=gain,omit=worst))
            if model=="forecast" and ref=="S":primary=float(gain)
            for l in [1,2]:
                p=test(z,delta,l);adj=min(1.,p*72)
                count+=int(adj<=.05)
                tests.append(dict(h=h,model=model,ref=ref,block=l,n=len(z),p=p,adjusted=adj))
        for key in ["forecast","vote","mean","median","fixed","S","C","Sx","Cx"]:
            for name,fn in [("slower",lambda x:x<z.hold),("reverse",lambda x:(x-z.hold)*(z.hold-z.previous)<0)]:
                y=fn(z.y);p=fn(z[key])
                direction.append(dict(h=h,model=key,target=name,n=len(z),cases=y.sum(),hit=(p&y).sum(),false=(p&~y).sum(),correct=p.eq(y).sum()))
        support=len(z)>=60 and z.year.nunique()>=12 and z.separate.sum()>=20
        reports.append(dict(h=int(h),n=len(z),independent=int(z.separate.sum()),years=z.year.nunique(),skill=primary,passed=count,
          status="BLOCKED" if not support else "HISTORICAL_LIMITED" if count==18 and okay else "REJECTED"))
    p=pd.concat(paths,ignore_index=True)
    out(p,"r1546/main.csv")
    out(pd.DataFrame(tests),"r1546/tests.csv")
    out(pd.DataFrame(stats),"r1546/errors.csv")
    out(pd.DataFrame(direction),"r1546/directions.csv")
    put("r1546/results.json",dict(n=len(p),tests=len(tests),groups=reports))
    print(reports)
def match():
    ans={}
    for f,g,idx,common,nums in [("main","independent",keys,dates,values),("tests","independent_tests",
              ["h","model","ref","block"],["n"],["p"])]:
        def load(k):return pd.read_csv(f"r1546/{k}.csv").set_index(idx).sort_index()
        x=load(f);y=load(g)
        assert x.index.is_unique and x.index.equals(y.index)
        assert x[common].eq(y[common]).all().all()
        dif=(x[nums]-y[nums]).abs().max()
        assert dif.max()<1e-8,dif
        ans[f]=dict(n=len(x),maxdiff=dif.to_dict())
    put("r1546/pairs.json",ans)
if __name__=="__main__":run();match()
