"""POLICY-LOSS-ACCOUNTING. Keep every probability and forecast unchanged; decompose by realized events."""
from turn422 import pd,np,out
from predict956 import nonoverlap
def decompose():
    a=pd.read_csv("r1479/main.csv")
    movements=pd.read_csv("r690/actions.csv",parse_dates=["date"]).sort_values("date")
    known=pd.read_csv("r1204/policy.csv").query("regime=='fast'").set_index("origin")
    assert pd.read_csv("r1099/financial.csv").query("day=='2026-10-28' & k=='M'").delta.iat[0]==0
    rows=[];events=[]
    for t,h in a[["origin","h"]].drop_duplicates().itertuples(index=False):
        m=pd.Period(t);end=m+h;assert end<=pd.Period("2026-09")
        prior=movements[movements.date<=m.end_time].iloc[-1]
        later=movements[movements.date<=end.end_time].iloc[-1]
        k=known.loc[t]
        assert abs(k.level-prior.midpoint)<1e-9 and k.previous==prior.dir
        moves=movements[(movements.date>m.end_time)&(movements.date<=end.end_time)]
        delta=later.midpoint-prior.midpoint
        assert abs(delta-moves.delta.sum())<1e-9
        for e in moves.itertuples():
            events.append(dict(origin=t,h=h,day=e.date,delta=e.delta,unscheduled=e.unscheduled))
        rows.append(dict(origin=t,h=h,through=str(end),prior=prior.midpoint,side=int(k.previous),recent=int(k.acted),episode=int(k.episode),
               announced=delta,actions=len(moves),reversed=moves.dir.ne(prior.dir).any(),first=moves.date.min(),
               latest=moves.date.max(),status="none" if not len(moves) else "opposite" if moves.dir.ne(prior.dir).any() else "same"))
    d=a.merge(pd.DataFrame(rows),on=["origin","h"],validate="many_to_one")
    d["wedge"]=d.y-d.announced
    links=pd.DataFrame(events)
    out(links,"r1480/events.csv")
    out(d,"r1480/changes.csv")
    return d,links
def run():
    d,links=decompose()
    rows=[];delete=[];concentration=[]
    key=["sample","form","h"]
    for name,g in d.groupby(key):
        v=g.sort_values("origin").reset_index(drop=True)
        v["zero"]=0.
        periods=pd.PeriodIndex(v.origin,freq="M")
        disjoint=nonoverlap(v.assign(origin=(periods+1).to_timestamp(),end=(periods+name[2]).to_timestamp(how="end")))
        loss=v[["S","Sx","C","Cx","U","hold","zero"]].sub(v.y,axis=0).abs()
        masks={"all":v.index==v.index,"disjoint":disjoint,"new_decision":v.actions.gt(0),"unchanged":v.actions.eq(0),
             "continued":v.status.eq("same"),"opposite":v.status.eq("opposite"),"recent":v.recent==1,"not_recent":v.recent==0}
        for k,m in list(masks.items()):
            if k not in ["disjoint","all"]:masks["split_"+k]=np.asarray(m)&disjoint
        for flag,mask in masks.items():
            u=v[mask]
            if not len(u):continue
            e=loss[mask]
            info=dict(zip(key,name),group=flag,n=len(u),moved=u.actions.gt(0).sum(),typical=u.y.abs().median(),wedge=u.wedge.abs().median(),
                 dates=links[(links.h==name[2])&links.origin.isin(u.origin)].day.nunique())
            for p,label in [(2,"square"),(1,"absolute")]:
                w=e.pow(p)
                rows.append(dict(**info,loss=label,**w.mean().to_dict(),S_diff=(w.S-w.Sx).sum(),C_diff=(w.C-w.Cx).sum(),flat_diff=(w.zero-w.Cx).sum()))
        for b in ["C","S","zero"]:
            model="Cx" if b=="zero" else b+"x"
            for p,l in [(1,"absolute"),(2,"square")]:
                gain=loss[b]**p-loss[model]**p
                den=loss[b]**p
                def omit(mask):return gain[~mask].sum()/den[~mask].sum() if den[~mask].sum() else np.nan
                common=dict(zip(key,name),ref=b,model=model,loss=l)
                for episode in v.episode.unique():
                    mask=v.episode.eq(episode)
                    delete.append(dict(**common,kind="known_phase",unit=str(episode),removed=mask.sum(),
                           contribution=gain[mask].sum(),remaining=omit(mask)))
                z=links[(links.h==name[2])&links.origin.isin(v.origin)]
                affected=[]
                for day,part in z.groupby("day"):
                    mask=v.origin.isin(part.origin)
                    delete.append(dict(**common,kind="action",unit=str(day.date()),removed=mask.sum(),
                           contribution=gain[mask].sum(),remaining=omit(mask)))
                    affected.append((gain[mask].sum(),str(day.date()),mask))
                top=max(affected,key=lambda x:x[0])
                concentration.append(dict(**common,n=len(v),actions=len(affected),total=gain.sum(),positive=(gain>0).sum(),
                    negative=(gain<0).sum(),ratio=gain.sum()/den.sum(),largest=top[1],contribution=top[0],remaining=omit(top[2])))
    rep=pd.DataFrame(rows)
    out(rep,"r1481/losses.csv")
    out(pd.DataFrame(delete),"r1482/removals.csv")
    out(pd.DataFrame(concentration),"r1483/influence.csv")
    out(rep[(rep.form=="real")&rep.group.isin(["all","unchanged","new_decision","recent","not_recent"])],"r1484/summary.csv")
if __name__=="__main__":run()
