"""LEAD-CLOCK-COMMON 1.0. Window support and upper/lower counts for right-censoring."""
from lead1357 import pd,np,out,horizons,macro
from lead1360 import group
def run():
    a=pd.concat([pd.read_csv(f"r{i}/pairs.csv.gz",parse_dates=["origin","through","low","target_day"]) for i in [1356,1357]],ignore_index=True)
    d=a[a.source_turn].copy()
    w=pd.read_csv("r1355/states.csv",parse_dates=["day","low"])
    x=macro()
    outcols=[];bins=[];details=[];bounds=[]
    for (span,source,target),g in d.groupby(group[:-1]):
        base=dict(span=span,source=source,target=target)
        shared=set.intersection(*[set(g[g.status.eq("complete")&g.h.eq(h)].origin) for h in horizons])
        final=g[(g.h==365)&g.origin.isin(shared)]
        assert len(final)==len(shared)
        report=final[final.early]
        reference=w[w.span==span] if target=="B" else x[x.axis==target]
        terminal=reference.day.max()
        confirmations=reference[reference.turn].sort_values("day")
        total=[0,0];prior=0
        for h in horizons:
            r=g[(g.h==h)&g.origin.isin(shared)]
            accepted=r[r.early]
            relevant=report[report.announcement_days.le(h)]
            assert set(relevant.origin)==set(accepted.origin)
            outcols.append(dict(**base,h=h,n=len(r),reported=r.observed.sum(),early=len(accepted),
                           unique=accepted.target_day.nunique(),unique_announced=r.target_day.nunique()))
            by_announcement=report[report.announcement_days.between(prior+1,h)]
            by_low=report[report.economic_days.between(prior+1,h)]
            bins.append(dict(**base,n=len(r),start=prior+1,end=h,announcement=len(by_announcement),economic=len(by_low),
                 distinct_report=by_announcement.target_day.nunique(),distinct_economic=by_low.target_day.nunique()))
            total[0]+=len(by_announcement);total[1]+=len(by_low)
            prior=h
            a0=g[g.h.eq(h)&g.status.eq("complete")]
            a1=g[g.h.eq(h)&g.status.eq("censored")]
            observed=unresolved=0
            for rec in a1.itertuples():
                ev=confirmations[(confirmations.day>rec.origin)&(confirmations.day<=rec.through)]
                low=ev.low.min() if not ev.empty else pd.NaT
                when=ev.day.iloc[0] if not ev.empty else pd.NaT
                if not ev.empty:low=ev.low.iloc[0]
                hit=not ev.empty and low>rec.origin
                unresolved+=int(ev.empty);observed+=int(hit)
                details.append(dict(**base,h=h,origin=rec.origin,through=rec.through,terminal=terminal,confirmed=when,
                      first_period=low,definite=int(hit),unknown=int(ev.empty)))
            lower=a0.early.sum()+observed
            bounds.append(dict(**base,h=h,complete=len(a0),original=a0.early.sum(),censored=len(a1),definite=observed,unknown=unresolved,
                         n=len(a0)+len(a1),lower=lower,upper=lower+unresolved))
        assert total==[len(report),len(report)]
    out(pd.DataFrame(outcols),"r1362/common.csv")
    out(pd.DataFrame(bins),"r1363/bins.csv")
    out(pd.DataFrame(bounds),"r1364/bounds.csv")
    out(pd.DataFrame(details),"r1365/censored.csv")
if __name__=="__main__":run()
