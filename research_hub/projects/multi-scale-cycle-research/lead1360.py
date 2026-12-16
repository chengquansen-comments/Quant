"""WEEKLY-TO-MACRO 1.0. Distinct endpoint support and ordinary-report comparisons."""
from lead1357 import pd,np,out
from predict956 import nonoverlap
group=["span","source","target","h"]
def inputs():
    d=pd.concat([pd.read_csv(f"r{k}/pairs.csv.gz",parse_dates=["origin","through","target_day","low","high"]) for k in [1356,1357]],ignore_index=True)
    return d[d.status=="complete"].sort_values("origin")
def measure(a):
    v=a[a.early].drop_duplicates("target_day")
    separated=nonoverlap(a.assign(end=a.through+pd.Timedelta(days=1)))
    early=a[a.early]
    similar=early.side.eq(early.target_side)
    return dict(n=len(a),independent=separated.sum(),reported=a.observed.sum(),early=a.early.sum(),separate_hits=a.early[separated].sum(),
          unique_announcements=a.target_day.nunique(),unique_early=len(v),up=(v.target_side>0).sum(),down=(v.target_side<0).sum(),
          same=similar.sum(),opposite=(~similar).sum(),report_med=a.announcement_days.median(),actual_med=early.economic_days.median() if len(early) else np.nan)
def run():
    d=inputs();rows=[];pairs=[];leads=[]
    for k,v in d.groupby(group):
        base=dict(zip(group,k))
        ordinary=v[~(v.source_turn|v.warning)]
        for name,mask in [("warning",v.warning),("turn",v.source_turn),("ordinary",~(v.source_turn|v.warning))]:
            a=v[mask]
            if not len(a):continue
            rows.append(dict(**base,kind=name,**measure(a)))
            if name=="ordinary":continue
            leads.append(a[a.observed].assign(kind=name))
            if k[1]!="B":continue
            for q in a.itertuples():
                dist=(ordinary.origin-q.origin).abs().dt.days
                controls=ordinary[(ordinary.prior==q.prior)&(ordinary.watch==q.watch)&(ordinary.current_month==q.current_month)
                   &dist.ge(28)&ordinary.origin.ge(q.origin-pd.DateOffset(years=3))&ordinary.origin.le(q.origin+pd.DateOffset(years=3))]
                chosen=controls.assign(distance=dist.loc[controls.index]).sort_values(["distance","origin"]).head(4)
                info=dict(**base,kind=name,origin=q.origin,early=q.early,announced=q.observed,side=q.side,
                          target_day=q.target_day,target_side=q.target_side,possible=len(controls),selected=len(chosen))
                if len(chosen):
                    for j,c in enumerate(chosen.itertuples()):
                        pairs.append(dict(**info,rank=j+1,ordinary=c.origin,control_early=int(c.early),
                               control_reported=int(c.observed),distance=c.distance,ordinary_target=c.target_day))
                else:pairs.append(dict(**info,rank=0))
    out(pd.DataFrame(rows),"r1358/support.csv")
    out(pd.concat(leads,ignore_index=True),"r1358/leads.csv")
    z=pd.DataFrame(pairs)
    out(z,"r1359/matches.csv")
    summaries=[]
    for k,a in z.groupby(group+["kind"]):
        v=a[a.selected>=2]
        if not len(v):continue
        g=v.groupby("origin").agg(y=("early","first"),report=("announced","first"),control=("control_early","mean"),
            simple=("control_reported","mean"),target_day=("target_day","first"),side=("target_side","first"))
        events=g[g.y].drop_duplicates("target_day")
        plus=events.side.gt(0).sum();minus=events.side.lt(0).sum()
        enough=len(events)>=20 and min(plus,minus)>=8
        summaries.append(dict(zip(group+["kind"],k),available=a.origin.nunique(),n=len(g),controls=len(v),unique_controls=v.ordinary.nunique(),
            most_used=v.ordinary.value_counts().max(),hits=g.y.sum(),actual=g.y.mean(),ordinary=g.control.mean(),
            extra=g.y.mean()-g.control.mean(),announced=g.report.mean(),ordinary_announced=g.simple.mean(),
            distinct=len(events),up=plus,down=minus,support=enough))
    s=pd.DataFrame(summaries)
    out(s,"r1360/contrast.csv")
    print(s.groupby(["span","kind"]).support.sum())
if __name__=="__main__":run()
