"""FOUR-RELEASE-LONG 1.0. First reports and previous-state controls."""
from order1071 import pd,np,out,axes,permutations,horizons,stats
border=pd.Timestamp("2017-01-01")
fields=["credit","source","target","h"]
def build():
    state=pd.read_csv("r1073/states.csv",parse_dates=["day","low","high","first","since"])
    rows=[]
    for c,x in state.groupby("credit"):
        for s,t in permutations(axes,2):
            sources=x[(x.axis==s)&x.active&x.initialized]
            series=x[x.axis==t].sort_values("day").reset_index(drop=True)
            day=pd.DatetimeIndex(series.day)
            gaps=pd.DatetimeIndex(series[~series.valid].day)
            turns=series[series.turn].set_index("day")
            for e in sources.itertuples():
                p=day.searchsorted(e.day,side="right")-1
                if p<0 or not series.initialized.iloc[p]:continue
                age=(e.day-series.since.iloc[p]).days
                assert age>=0
                j=turns.index.searchsorted(e.day,side="right")
                candidate=turns.index[j] if j<len(turns) else pd.NaT
                for h in horizons:
                    end=e.day+pd.Timedelta(days=h)
                    status="complete" if end<=day[-1] else "censored"
                    if gaps.searchsorted(end,side="right")>gaps.searchsorted(e.day,side="right"):status="gap"
                    report=bool(pd.notna(candidate) and candidate<=end and status=="complete")
                    match="none";side=None;low=None
                    if report:
                        v=turns.loc[candidate];side=v.phase;low=v.low
                        match="early" if e.day<v.low else "inside" if e.day<=v.high else "late"
                    rows.append(dict(credit=c,source=s,target=t,h=h,origin=e.day,end=end,age=age,status=status,side=e.phase,
                           source_turn=e.turn,target_phase=series.phase.iloc[p],same_day=bool(e.day in turns.index),
                           observed=report,early=match=="early",relation=match,next_side=side,target_event=candidate if report else pd.NaT,
                           reported_lead=(candidate-e.day).days if report else None,first_low=low,
                           era="early" if end<border else "recent" if e.day>=border else "straddle"))
    return pd.DataFrame(rows)
def match(g,meta):
    # Match by reported phase age, then recency. Restrict the pool to the closest five before removing overlaps.
    d=g[~g.source_turn].sort_values("origin")
    cases=[]
    for v in g[g.source_turn].itertuples():
        pool=d[(d.end+pd.Timedelta(days=31)<v.origin)&(d.side==v.side)&(d.target_phase==v.target_phase)]
        pool=pool.assign(distance=(pool.age-v.age).abs()).sort_values(["distance","origin"],ascending=[True,False]).head(5)
        selected=[]
        for w in pool.itertuples():
            if all(w.origin>=q.end or w.end<=q.origin for q in selected):selected.append(w)
        info=dict(**meta,origin=v.origin,era=v.era,phase=v.side,state=v.target_phase,age=v.age,
            n=len(selected),observed=v.observed,early=v.early,target_event=v.target_event,
            controls="|".join(w.origin.strftime("%Y-%m-%d") for w in selected))
        if len(selected)>=3:
            assert all(r.end+pd.Timedelta(days=31)<v.origin for r in selected)
            info.update(report_base=np.mean([r.observed for r in selected]),early_base=np.mean([r.early for r in selected]))
        cases.append(info)
    return cases
def run():
    z=build()
    out(z[z.source_turn],"r1075/transitions.csv")
    a=z[z.status=="complete"].copy()
    summary=[];pairs=[];matched=[]
    for keys,g in a.groupby(fields):
        meta=dict(zip(fields,keys))
        for era,sub in [("all",g),("early",g[g.era=="early"]),("recent",g[g.era=="recent"])]:
            for cond,v in [("turn",sub[sub.source_turn]),("other",sub[~sub.source_turn])]:
                summary.append(dict(**meta,era=era,condition=cond,**stats(v)))
        pairs.extend(match(g,meta))
    y=pd.DataFrame(summary)
    out(y,"r1075/coverage.csv")
    out(y[(y.condition=="turn")&(y.era=="all")],"r1076/support.csv")
    f=pd.DataFrame(pairs)
    out(f,"r1077/pairs.csv")
    for keys,g in f.groupby(fields):
        for era,b in [("all",g),("early",g[g.era=="early"]),("recent",g[g.era=="recent"])]:
            s=b[b.n>=3]
            info=dict(zip(fields,keys),era=era,available=len(b),matched=len(s),distinct=s.target_event.nunique(),
               distinct_early=s.loc[s.early,"target_event"].nunique(),positive=s.observed.sum(),early=s.early.sum(),
               report_rate=s.observed.mean(),base=s.report_base.mean(),early_rate=s.early.mean(),early_base=s.early_base.mean())
            matched.append(info)
    out(pd.DataFrame(matched),"r1078/rates.csv")
    print(len(a),len(f),sum(f.n>=3))
if __name__=="__main__":run()
