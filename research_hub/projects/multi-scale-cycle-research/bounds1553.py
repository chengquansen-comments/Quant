"""ECB-SPF-BOUNDS. Outcomes and thresholds on the survey's reported tenth-point lattice."""
from reference1545 import pd,np,out,root,files,fields,read,hashlib,zipfile
from predict956 import nonoverlap
import re
def grid(t):
    value=10*float(t)
    assert abs(value-round(value))<1e-8
    return int(round(value))
def interval(text):
    s=text.strip().replace("%","")
    if s.startswith("<="):return -np.inf,grid(s[2:])
    if s.startswith("<"):return -np.inf,grid(s[1:])-1
    if s.startswith(">="):return grid(s[2:]),np.inf
    a,b=s.split(" to ")
    return grid(a),grid(b)
def distributions():
    path=root/files[1]
    assert hashlib.sha256(path.read_bytes()).hexdigest()==read("r1522/sources.json")[path.name]["sha256"]
    book=zipfile.ZipFile(path);rows=[];bins={}
    issues=[]
    for axis,key in fields.items():
        d=pd.read_csv(book.open(key))
        x=d[d.target_period_type.str.fullmatch("[QM]_YEAR_[12]_AHEAD")&d.table_name.eq("Probabilities")&d.forecaster_id.eq("AGG")]
        for (q,code,t),g in x.groupby(["ref_round","target_period_type","target_period"]):
            h=int(code[7]);pairs=sorted([(*interval(v.prob_interval),v.value) for v in g.itertuples()])
            a,b,w=map(np.asarray,zip(*pairs))
            assert np.all(a<=b) and np.all(a[1:]==b[:-1]+1)
            if a[0]!=-np.inf or b[-1]!=np.inf:
                issues.append(dict(axis=axis,h=h,period=q,target=t,reason="open_tail_not_reported",left=a[0]/10,last_upper=b[-1],raw_total=w.sum()))
                continue
            assert min(w)>=0 and abs(w.sum()-1)<=.001
            bins[axis,h,q]=(a,b,w/w.sum())
            rows.append(dict(axis=axis,h=h,period=q,target=t,count=len(w),raw_total=w.sum(),zero=(w==0).sum(),
                edges="|".join(str(int(i)) for i in a[1:])))
    m=pd.DataFrame(rows)
    assert len(m)+len(issues)==448
    out(pd.DataFrame(issues),"r1547/missing.csv")
    out(m,"r1547/grids.csv")
    return bins
def calculate(bins):
    data=pd.read_csv("r1542/measurements.csv",parse_dates=["origin","mature","start"])
    rows=[];pit=[]
    for r in data.itertuples():
        if (r.axis,r.h,r.period) not in bins:continue
        a,b,p=bins[r.axis,r.h,r.period]
        y=grid(r.y)
        truth=(a<=y)&(y<=b)
        assert truth.sum()==1
        cdf0=p[b<y].sum();cdf1=p[a<=y].sum()
        common=dict(axis=r.axis,h=r.h,period=r.period,target=r.target,year=r.year,origin=r.origin,mature=r.mature)
        pit.append(dict(**common,left=cdf0,right=cdf1,mass=p[truth].item()))
        for label,cut,less in [("slower",grid(r.hold),True),("negative",0,True) if r.axis=="RGDP" else ("ge2",20,False)]:
            lo=p[b<cut].sum() if less else p[a>=cut].sum()
            hi=p[a<cut].sum() if less else p[b>=cut].sum()
            outcome=int(y<cut if less else y>=cut)
            point=int(r.value<cut/10 if less else r.value>=cut/10)
            assert 0<=lo<=hi<=1.00000001
            rows.append(dict(**common,label=label,y=outcome,lower=lo,upper=hi,ambiguous=hi-lo>1e-9,width=hi-lo,
              point=point,point_loss=float((outcome-point)**2),best=(outcome-(hi if outcome else lo))**2,
              worst=(outcome-(lo if outcome else hi))**2))
    return pd.DataFrame(rows),pd.DataFrame(pit)
def periods(g):
    y=g.year
    ordered=g.sort_values("mature")
    mask=nonoverlap(ordered.assign(end=ordered.mature+pd.Timedelta(days=1)))
    return [("all",g),("through2019",g[y<2020]),("2020_22",g[y.between(2020,2022)]),("since2023",g[y>=2023]),
            ("separate",ordered[mask])]
def rates(events):
    results=[];loss=[];steps=[]
    for (k,h,tag),g in events.groupby(["axis","h","label"]):
        g=g.sort_values("origin").copy()
        info=dict(axis=k,h=h,label=tag)
        assert g.mature.is_monotonic_increasing
        n=np.searchsorted(g.mature.values,g.origin.values,side="left")
        g["n_train"]=n;g["base"]=[g.y.iloc[:i].mean() if i>=24 else np.nan for i in n]
        g["base_loss"]=(g.base-g.y)**2
        steps.append(g)
        for name,v in periods(g):
            if v.empty:continue
            results.append(dict(**info,sample=name,n=len(v),events=v.y.sum(),observed=v.y.mean(),minimum=v.lower.mean(),
                     maximum=v.upper.mean(),uncertain=v.ambiguous.sum(),width=v.width.mean(),max_width=v.width.max(),
                     under=v.y.mean()-v.upper.mean(),over=v.lower.mean()-v.y.mean()))
            q=v.dropna(subset=["base"])
            if not len(q):continue
            loss.append(dict(**info,sample=name,n=len(q),events=q.y.sum(),best=q.best.mean(),worst=q.worst.mean(),
                      hard=q.point_loss.mean(),historical=q.base_loss.mean(),half=.25,guaranteed=q.worst.mean()<min(.25,q.point_loss.mean(),q.base_loss.mean())))
    out(pd.concat(steps,ignore_index=True),"r1548/intervals.csv")
    out(pd.DataFrame(loss),"r1549/brier.csv")
    out(pd.DataFrame(results),"r1551/coverage.csv")
def tails(pit):
    out(pit,"r1550/pit.csv")
    results=[]
    for (k,h),g in pit.groupby(["axis","h"]):
        for name,v in periods(g):
            for t in [.05,.1]:
                lo=v.right<=t+1e-10;hi=v.left>=1-t-1e-10
                poslo=v.left<t-1e-10;poshi=v.right>1-t+1e-10
                zero=v.mass<=1.e-15
                results.append(dict(axis=k,h=h,sample=name,n=len(v),tail=t,impossible=zero.sum(),
                  definite_low=(lo&~zero).sum(),possible_low=(poslo&~zero).sum(),
                  definite_high=(hi&~zero).sum(),possible_high=(poshi&~zero).sum(),
                  any_definite=((lo|hi)&~zero).sum(),any_possible=((poslo|poshi)&~zero).sum()))
    out(pd.DataFrame(results),"r1550/counts.csv")
def joint(v):
    x=v[v.h==1].merge(v[v.h==2],on=["axis","target","year","label"],validate="one_to_one",suffixes=("_later","_earlier"))
    assert x.mature_later.eq(x.mature_earlier).all() and x.origin_later.gt(x.origin_earlier).all()
    x["same_outcome"]=x.y_later==x.y_earlier
    x["minimum_gain"]=x.best_earlier-x.worst_later
    x["maximum_gain"]=x.worst_earlier-x.best_later
    out(x[["axis","label","target","origin_earlier","origin_later","same_outcome","minimum_gain","maximum_gain"]],"r1552/pairs.csv")
    # Slower uses a changing reference. Comparisons across horizons cannot hold that threshold fixed.
    a=x[x.label!="slower"]
    assert a.same_outcome.all()
    out(a.groupby(["axis","label"]).agg(n=("target","size"),years=("year","nunique"),minimum=("minimum_gain","mean"),
                maximum=("maximum_gain","mean"),sure_better=("minimum_gain",lambda u:u.gt(1.e-10).sum()),
                sure_worse=("maximum_gain",lambda u:u.lt(-1.e-10).sum())).reset_index(),"r1553/terms.csv")
def run():
    v,pit=calculate(distributions())
    rates(v);tails(pit);joint(v)
if __name__=="__main__":run()
