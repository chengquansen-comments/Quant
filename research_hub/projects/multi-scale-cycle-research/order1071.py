"""FOUR-RELEASE-CLOCK 1.0. Announcement lead is not economic lead."""
from clock1066 import pd,np,out,axes
from itertools import permutations
horizons=[30,90,180,365]
def rows():
    a=pd.read_csv("r1066/states.csv",parse_dates=["day","low","high","first"])
    results=[]
    for credit,x in a.groupby("credit"):
        for source,target in permutations(axes,2):
            events=x[(x.axis==source)&x.active&x.valid&x.initialized]
            d=x[x.axis==target].sort_values("day")
            timeline=pd.DatetimeIndex(d.day)
            status=d.initialized.to_numpy()
            for e in events.itertuples():
                pos=timeline.searchsorted(e.day,side="right")-1
                state=bool(pos>=0 and status[pos])
                prior=d.phase.iloc[pos] if state else None
                same=bool(pos>=0 and timeline[pos]==e.day and d.turn.iloc[pos])
                after=d.iloc[pos+1:]
                gap=after[~after.valid].day.min()
                trace=after[after.turn]
                first=trace.iloc[0] if len(trace) else None
                date=first.day if first is not None else pd.NaT
                if pd.notna(gap) and (pd.isna(date) or gap<=date):date=pd.NaT
                if not state:date=pd.NaT
                found=pd.notna(date)
                relevant=after[after.day<=date] if found else after[after.day<gap] if pd.notna(gap) else after
                warnings=relevant[(relevant.sign*relevant.prior<0)&~relevant.turn]
                first_warning=warnings.day.min()
                relation="none"
                if found:
                    relation="early" if e.day<first.low else "inside" if e.day<=first.high else "late"
                base=dict(credit=credit,source=source,target=target,origin=e.day,source_turn=e.turn,side=e.phase,
                     target_initialized=state,target_phase=prior,same_day=same,first_warning=first_warning,
                     next_confirmation=date,reported_lead=(date-e.day).days if found else None,
                     first_report=first["first"] if found else None,first_low=first.low if found else None,
                     first_high=first.high if found else None,relation=relation,next_side=first.phase if found else None)
                for h in horizons:
                    end=e.day+pd.Timedelta(days=h)
                    why="complete"
                    if not state:why="uninitialized"
                    elif pd.notna(gap) and gap<=end:why="gap"
                    elif end>timeline[-1]:why="right_censored"
                    hit=found and date<=end
                    results.append(dict(**base,h=h,end=end,status=why,observed=hit,early=bool(hit and relation=="early"),
                              target_event=date if hit else pd.NaT,earlier_warning=bool(hit and pd.notna(first_warning) and first_warning<first["first"])))
    d=pd.DataFrame(results)
    assert (d.early<=d.observed).all() and (d[d.observed].next_confirmation>d[d.observed].origin).all()
    return d
def stats(a):
    z=a.sort_values("origin")
    last=pd.Timestamp("1900-01-01");select=[]
    for r in z.itertuples():
        if r.origin>=last:select.append(r.Index);last=r.end
    s=z.loc[select]
    hit=z[z.observed]
    return dict(n=len(z),same=sum(z.same_day),reports=len(hit),early=sum(z.early),inside=sum(hit.relation=="inside"),
        late=sum(hit.relation=="late"),distinct=hit.target_event.nunique(),distinct_early=z[z.early].target_event.nunique(),
        up=sum(hit.next_side==1),down=sum(hit.next_side==-1),separate=len(s),separate_reports=sum(s.observed),separate_early=sum(s.early),
        median_if_seen=hit.reported_lead.median() if len(hit) else None)
def run():
    d=rows()
    turns=d[d.source_turn]
    out(turns,"r1067/origins.csv")
    g=["credit","source","target","h"]
    out(turns.groupby(g+["status"]).size().rename("n").reset_index(),"r1067/coverage.csv")
    main=[];rates=[];clean=[];directions=[]
    for key,v in d.groupby(g):
        w=v[v.status=="complete"]
        meta=dict(zip(g,key))
        q=w[w.source_turn]
        main.append(dict(**meta,**stats(q),total=v.source_turn.sum(),censored=v.source_turn.sum()-len(q)))
        for side in [-1,1]:
            directions.append(dict(**meta,side=side,**stats(q[q.side==side])))
        for name,x in [("turn",q),("other",w[~w.source_turn])]:
            rates.append(dict(**meta,condition=name,**stats(x)))
            clean.append(dict(**meta,condition=name,**stats(x[(x.origin.dt.year>2021)|(x.end.dt.year<2020)])))
    out(pd.DataFrame(main),"r1068/lead.csv")
    out(pd.DataFrame(directions),"r1068/directions.csv")
    out(pd.DataFrame(rates),"r1069/reference.csv")
    out(pd.DataFrame(clean),"r1070/clean.csv")
    out(turns[turns.status!="complete"],"r1070/censored.csv")
    seen=turns[turns.observed&turns.status.eq("complete")]
    out(seen.groupby(g+["target_event"]).agg(n=("origin","size"),genuine=("early","sum"),initial=("origin","min"),last=("origin","max")).reset_index(),"r1071/repeated.csv")
    print(len(d),len(turns),turns.status.value_counts())
if __name__=="__main__":run()
