"""ECB-EPISODE-COVERAGE 1.0. Analyze risk stretches; no optimization, signal or causal attribution."""
from bounds1553 import pd,np,out,distributions,grid,nonoverlap
def extract():
    data=pd.read_csv("r1542/measurements.csv",parse_dates=["origin","mature","start"])
    x=pd.read_csv("r1548/intervals.csv",parse_dates=["origin","mature"]).query("label!='slower'")
    keys=["period","axis","h","year","target","origin","mature"]
    z=x.merge(data[keys+["hold","y","start"]].rename(columns={"y":"actual"}),on=keys,validate="one_to_one")
    bins=distributions()
    rows=[]
    for r in z.itertuples():
        a,b,p=bins[r.axis,r.h,r.period]
        u=r.axis=="RGDP"
        threshold=1 if u else 21
        lo=p[b<threshold].sum() if u else p[a>=threshold].sum()
        hi=p[a<threshold].sum() if u else p[b>=threshold].sum()
        rows.append(dict(weak_low=lo,weak_high=hi,alternate=int(grid(r.actual)<threshold if u else grid(r.actual)>=threshold),
              on_boundary=int(grid(r.actual)==(0 if u else 20)),active=int(r.hold<0 if u else r.hold>=2)))
    d=z.join(pd.DataFrame(rows))
    full=[]
    for (k,h),a in d.groupby(["axis","h"]):
        q=a.sort_values("start").copy()
        month=q.start.dt.to_period("M")
        q["episode"]=(month.ne(month.shift()+3)|q.y.ne(q.y.shift())).cumsum()
        q["first_in_archive"]=~q.episode.duplicated()
        q["verified_start"]=q.y.eq(1)&q.y.shift().eq(0)&month.eq(month.shift()+3)
        q["split"]=nonoverlap(q.assign(end=q.mature+pd.Timedelta(days=1)))
        q["gap_min"]=q.y-q.upper;q["gap_max"]=q.y-q.lower
        assert (q.y-q.alternate).abs().eq(q.on_boundary).all()
        full.append(q)
    v=pd.concat(full,ignore_index=True)
    out(v,"r1555/points.csv")
    return v
def support(v):
    rows=[];tests=[];flags=[]
    for (k,h),z in v.groupby(["axis","h"]):
        s=z[z.y.eq(1)]
        aggregate=s.groupby("episode").agg(n=("y","size"),begin=("target","first"),last=("target","last"),
            low=("gap_min","sum"),high=("gap_max","sum"),observed_start=("verified_start","sum"))
        rows.append(aggregate.reset_index().assign(axis=k,h=h))
        top=aggregate.low.nlargest(2).index
        masks=[("all",z.y.notna()),("exclude_two",~z.episode.isin(top)),("clean",~z.year.between(2020,2022)),("separate",z.split)]
        masks+=[("omit_"+str(episode),z.episode.ne(episode)) for episode in aggregate.index]
        masks+=[("year_"+str(year),z.year.ne(year)) for year in z.year.unique()]
        for label,mask in masks:
            a=z[mask]
            tests.append(dict(axis=k,h=h,sample=label,n=len(a),positive=a.y.sum(),periods=a.loc[a.y.eq(1),"episode"].nunique(),
                   observed=a.y.mean(),minimum=a.gap_min.mean(),maximum=a.gap_max.mean()))
        flags.append(dict(axis=k,h=h,n=len(z),equal=z.on_boundary.sum(),original=z.y.mean(),alternative=z.alternate.mean(),
                    minimum=z.gap_min.mean(),maximum=z.gap_max.mean(),alt_low=(z.alternate-z.weak_high).mean(),alt_high=(z.alternate-z.weak_low).mean()))
    out(pd.concat(rows,ignore_index=True),"r1555/episodes.csv")
    out(pd.DataFrame(tests),"r1556/removals.csv")
    out(pd.DataFrame(flags),"r1557/boundaries.csv")
def compare(v):
    a=v[v.h==1].merge(v[v.h==2],on=["axis","target","start","y"],suffixes=("_late","_early"),validate="one_to_one")
    assert (a.origin_early<a.origin_late).all() and (a.origin_late<a.start).all()
    pairs=[]
    for k,g in a.groupby("axis"):
        for label,cutoff in [("majority",.5),("frequency",None)]:
            q=g.copy()
            if cutoff is None:q=q.dropna(subset=["base_late","base_early"])
            for field in ["lower","upper"]:
                near=q[field+"_late"]>=(cutoff if cutoff else q.base_late)
                far=q[field+"_early"]>=(cutoff if cutoff else q.base_early)
                yes=q.y.eq(1)
                both=far&near
                early=far&yes;late=near&yes
                pairs.append(dict(axis=k,condition=label,bound=field,n=len(q),events=yes.sum(),
                     early=early.sum(),late=late.sum(),both=(both&yes).sum(),added=(yes&near&~far).sum(),
                     lost=(yes&far&~near).sum(),never=(yes&~far&~near).sum(),early_false=(far&~yes).sum(),
                     late_false=(near&~yes).sum(),early_days=(q.start-q.origin_early)[early].dt.days.median() if early.any() else np.nan,
                     late_days=(q.start-q.origin_late)[late].dt.days.median() if late.any() else np.nan))
    out(pd.DataFrame(pairs),"r1558/comparison.csv")
    summary=[]
    for (k,h),g in v.groupby(["axis","h"]):
        for name,a in [("all",g),("starts",g[g.verified_start]),("not_active",g[g.active==0]),("already_active",g[g.active==1])]:
            for rule in ["half","base"]:
                q=a if rule=="half" else a.dropna(subset=["base"])
                thresh=.5 if rule=="half" else q.base
                maybe=q.upper.ge(thresh);sure=q.lower.ge(thresh)
                yes=q.y.eq(1)
                summary.append(dict(axis=k,h=h,sample=name,benchmark=rule,n=len(q),events=yes.sum(),sure=(yes&sure).sum(),
                     possible=(yes&maybe).sum(),missed=(yes&~maybe).sum(),false_min=(~yes&sure).sum(),false_max=(~yes&maybe).sum()))
    d=pd.DataFrame(summary)
    out(d,"r1559/summary.csv")
    out(d[d["sample"].isin(["all","starts"])],"r1560/starts.csv")
if __name__=="__main__":
    z=extract();support(z);compare(z)
