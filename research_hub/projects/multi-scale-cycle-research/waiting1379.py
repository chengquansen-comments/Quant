"""CREDIT-WAIT 1.0. Waiting filters are evaluated on identical first-warning dates."""
from turn422 import pd,np,out
rules=["immediate","restatement","next_reading","joint"]
def sample():
    states=pd.read_csv("r1355/states.csv",parse_dates=["day","end","first"]).sort_values(["span","day"])
    states["episode"]=states.day.where(states.turn|(states.initialized&states.groupby("span").initialized.shift().eq(False)))
    states["episode"]=states.groupby("span").episode.ffill()
    states["actual_confirmation"]=states.groupby("span").turn.shift(-1)
    d=states[states.warning].copy().rename(columns={"day":"origin","span":"w"})
    d["initial"]=~d.duplicated(["w","episode"])
    assert d.episode.notna().all() and d.sign.eq(-d.phase).all()
    v=pd.read_csv("r1352/fixed.csv",parse_dates=["origin","later","end","last"]).query("axis=='credit'")
    base=v[v.lag==1].rename(columns={"later":"decision","restated":"reestimate","now":"upcoming","last":"new_end"})
    q=d.merge(base[["w","origin","end","decision","reestimate","upcoming","new_end"]],on=["w","origin","end"],validate="one_to_one")
    assert len(q)==len(d)
    q["days"]=(q.decision-q.origin).dt.days
    contiguous=(q.new_end-q.end).dt.days.eq(7)
    q["regular"]=contiguous&~q.gap
    q["immediate"]=True
    q["restatement"]=q.sign.mul(q.reestimate)>0
    q["next_reading"]=contiguous&q.sign.mul(q.upcoming).gt(0)
    q["joint"]=q.restatement&q.next_reading
    assert q.actual_confirmation.eq(q.next_reading).all() and q.days.gt(0).all()
    return q,v
def results(q,v):
    y=v[v.lag.isin([4,13,26])][["w","origin","lag","later","status","restated","clear_both"]]
    a=q.drop(columns=["status"] if "status" in q else []).merge(y,on=["w","origin"],validate="one_to_many")
    a["truth"]=a.sign.mul(a.restated).gt(0).where(a.status=="ok")
    out(a,"r1376/outcomes.csv")
    rows=[]
    for (w,l),g in a[a.status=="ok"].groupby(["w","lag"]):
        assert (g.decision<g.later).all()
        for subset,s in [("all",g),("regular",g[g.regular]),("initial",g[g.initial]),("clear",g[g.clear_both.eq(True)]),
                     ("positive",g[g.sign>0]),("negative",g[g.sign<0]),
                     ("clean",g[(g.origin.dt.year>2021)|(g.later.dt.year<2020)])]:
            truth=s.truth.astype(bool)
            for rule in rules:
                keep=s[rule]
                tp=(keep&truth).sum();fp=(keep&~truth).sum();fn=(~keep&truth).sum();tn=(~keep&~truth).sum()
                rows.append(dict(w=w,lag=l,subset=subset,rule=rule,n=len(s),retained=truth.sum(),kept=keep.sum(),
                    hits=tp,false=fp,missed=fn,excluded=tn,precision=tp/(tp+fp) if tp+fp else None,
                    recall=tp/(tp+fn) if tp+fn else None,break_even=tn/fn if fn else None,
                    typical=0 if rule=="immediate" else s.days.median()))
    z=pd.DataFrame(rows)
    out(z,"r1377/scores_by_rule.csv")
    print(z.query("lag==26 & subset=='all'").round(4).to_string(index=False))
def macro(q):
    a=pd.read_csv("r1356/pairs.csv.gz",parse_dates=["origin","low","target_day"]).query("h==180 & status=='complete' & warning").rename(columns={"span":"w"})
    x=a.merge(q[["origin","w","decision","initial","days"]+rules],on=["origin","w"],validate="many_to_one")
    assert len(a)==len(x)
    parts=[];records=[]
    for rule in rules:
        called=x[x[rule]].copy()
        called["rule"]=rule
        called["alert"]=called.origin if rule=="immediate" else called.decision
        called["after_lead"]=(called.low-called.alert).dt.days
        called["ahead"]=called.after_lead.gt(0)
        assert (called.ahead<=called.early).all()
        parts.append(called[["w","target","rule","origin","alert","low","target_day","economic_days","after_lead","early","ahead"]])
        for (w,target),g in x.groupby(["w","target"]):
            h=called[(called.w==w)&(called.target==target)]
            timely=h[h.ahead]
            records.append(dict(w=w,target=target,rule=rule,n=len(g),alerts=len(h),original=g.early.sum(),
                 after=len(timely),distinct=timely.target_day.nunique(),removed=g.early.sum()-h.early.sum(),late=h.early.sum()-h.ahead.sum(),
                 remaining=timely.after_lead.median() if len(timely) else None))
    out(pd.concat(parts,ignore_index=True),"r1378/matched.csv")
    out(pd.DataFrame(records),"r1379/leads.csv")
def run():
    q,v=sample()
    out(q,"r1375/warnings.csv")
    results(q,v);macro(q)
if __name__=="__main__":run()
