"""EA-BANK-PRICES 1.0. Observed bank rates, revised panels and effective versus announced policy rates."""
from head1750 import pd,np,out,Path,axes
def turns(values):
    phase=prev=0;events=[]
    for val in values:
        s=0 if pd.isna(val) else int(np.sign(val))
        old=phase
        if s==prev and s:phase=s
        events.append(phase if old*phase<0 else 0)
        prev=s
    return np.array(events)
def panel():
    d=pd.read_csv("r1750/rates.csv",parse_dates=["day"])
    a=d.merge(pd.read_csv("r1749/latest.csv"),on=["period","axis"],validate="one_to_one")
    a=a.sort_values(["axis","period"]).reset_index(drop=True)
    a["restated_bp"]=((a.snapshot-a.rate)*100).round(5)
    a["corrected"]=a.rate
    a.loc[(a.axis=="firm_term")&a.period.eq("2019-03"),"corrected"]=.15
    a["amended_day"]=a.day
    a.loc[a.rate.ne(a.corrected),"amended_day"]=pd.Timestamp("2019-05-14")
    assert (a.rate!=a.corrected).sum()==1
    for key in ["rate","snapshot","corrected"]:
        change=(a.groupby("axis")[key].diff()*100).round(5)
        a[key+"_bp"]=change
        a[key+"_turn"]=change.groupby(a.axis).transform(turns)
    a["reported_gap"]=a.reported-a.rate_bp
    a["opposite"]=a.rate_bp*a.snapshot_bp<0
    a["flip"]=a.rate_bp.notna()&(np.sign(a.rate_bp)!=np.sign(a.snapshot_bp))
    a["different_turn"]=a.rate_turn!=a.snapshot_turn
    out(a,"r1751/revisions.csv")
    s=a.groupby("axis").agg(n=("period","size"),different=("restated_bp",lambda v:v.ne(0).sum()),max_bp=("restated_bp",lambda v:v.abs().max()),
       direction=("flip","sum"),reverse=("opposite","sum"),first_turn=("rate_turn",lambda v:v.ne(0).sum()),
       new_turn=("snapshot_turn",lambda v:v.ne(0).sum()),turn_changes=("different_turn","sum"),explicit=("reported","count"),
       versus_prior=("reported_gap",lambda v:v.abs().gt(0).sum()))
    out(s.reset_index(),"r1751/summary.csv")
    return a
def policy(a):
    p=pd.read_csv("r1500/policy.csv",parse_dates=["decision"])
    m=pd.read_csv("r1217/map.csv",parse_dates=["effective","decision"]).set_index("effective").level
    from policy1752 import evidence
    final=latest=pd.Timestamp(evidence())
    full=final.to_period("M")-1
    rates=m.reindex(pd.date_range("2018-06-01",full.end_time.normalize()),method="ffill")
    mean=rates.groupby(rates.index.to_period("M")).mean()
    end=rates.groupby(rates.index.to_period("M")).last()
    b=a.copy()
    q=pd.PeriodIndex(a.period,freq="M")
    b["month_mean"]=q.map(mean)
    b["month_end"]=q.map(end)
    b["announced"]=[p[p.decision<=t].rate.iloc[-1] if t<=latest else np.nan for t in b.day]
    b["between"]=(b.announced-b.month_end).abs().gt(1e-9)&b.announced.notna()
    out(b,"r1752/policy.csv")
    turns=p[p.turn].copy()
    turns.attrs["coverage"]=latest
    return b,turns
def intervals(b,p):
    starts=p[(p.decision>=b.day.min())&(p.decision<=b.day.max())].copy()
    results=[];cohorts=[]
    for r in starts.itertuples():
        next_move=p[p.decision>r.decision].decision.min()
        anchor=r.decision.to_period("M")
        for k,g in b.groupby("axis"):
            a=g[g.period>str(anchor)].copy()
            sign=r.direction*np.sign(a.rate_bp)
            start=sign>0;pair=(sign>0)&sign.shift().gt(0)
            early=a.loc[start,"period"].min() if start.any() else None
            double=a.loc[pair,"period"].min() if pair.any() else None
            def label(hit):return a.loc[hit,"day"].min() if hit.any() else pd.NaT
            first,second=label(start),label(pair)
            before=g[g.day<=r.decision].iloc[-1]
            results.append(dict(decision=r.decision,direction=r.direction,axis=k,last_public=before.period,first_month=early,
                first_day=first,pair_month=double,pair_day=second,
                first_lag=(first-r.decision).days,pair_lag=(second-r.decision).days,
                first_before=pd.notna(first) and (pd.isna(next_move) or first<next_move),
                pair_before=pd.notna(second) and (pd.isna(next_move) or second<next_move),next_turn=next_move))
            for h in [1,3,6,12]:
                q=str(anchor+h)
                valid=g[g.period==q]
                status="complete"
                if not len(valid):status="not_released"
                elif pd.notna(next_move) and valid.day.iloc[0]>=next_move:status="new_turn"
                elif valid.day.iloc[0]>p.attrs["coverage"]:status="policy_coverage"
                cohorts.append(dict(axis=k,decision=r.decision,direction=r.direction,h=h,target=q,status=status,
                   released=valid.day.iloc[0] if len(valid) else pd.NaT,first=bool(early and early<=q) if status=="complete" else None,
                   two=bool(double and double<=q) if status=="complete" else None,
                   from_public=100*(valid.rate.iloc[0]-before.rate) if status=="complete" else None,
                   from_event_month=100*(valid.rate.iloc[0]-g.loc[g.period==str(anchor),"rate"].iloc[0]) if status=="complete" else None))
    out(pd.DataFrame(results),"r1753/initial.csv")
    out(pd.DataFrame(cohorts),"r1754/horizons.csv")
def run():
    for n in range(1751,1755):Path("r"+str(n)).mkdir(exist_ok=True)
    b,p=policy(panel())
    intervals(b,p)
if __name__=="__main__":run()
