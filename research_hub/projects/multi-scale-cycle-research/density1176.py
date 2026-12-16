"""Conditional distribution, two-sided scoring, and overlap-aware diagnostics."""
from density1173 import pd,np,out
from predict956 import nonoverlap
def run():
    a=pd.read_csv("r1171/paths.csv.gz",parse_dates=["origin","start","end","mature"])
    reports=[];counts=[];alerts=[]
    for (k,reg,h),g in a.groupby(["asset","regime","h"]):
        tables={m:v.sort_values("origin").reset_index(drop=True) for m,v in g.groupby("model")}
        u=tables["U"]
        for model,b in tables.items():
            assert (u.origin==b.origin).all()
            for direction in ["lower","upper"]:
                hit=b[direction]==1;call=b["alert_"+direction]==1
                alerts.append(dict(asset=k,h=h,regime=reg,model=model,tail=direction,n=len(b),alert=call.sum(),events=hit.sum(),
                    tp=sum(call&hit),fn=sum(~call&hit),fp=sum(call&~hit),tn=sum(~call&~hit),prob=b["p_"+direction].mean(),rate=hit.mean()))
        t=u.start.to_numpy(dtype="datetime64[ns]");end=u.end.to_numpy(dtype="datetime64[ns]")
        i,j=np.where(end[:,None]<t[None,:])
        sep=nonoverlap(u.assign(origin=u.start))
        initial=u.origin.dt.year;final=u.mature.dt.year
        for side,terms in [("full",["crps"]),("lower",["lower_brier","lower_loss"]),("upper",["upper_brier","upper_loss"])]:
            focus=u if side=="full" else u[u[side]==1]
            independent=nonoverlap(focus.assign(origin=focus.start)).sum()
            ready=len(u)>=60 and initial.nunique()>=8 and sum(sep)>=20
            if side!="full":ready=ready and len(focus)>=15 and independent>=10
            ok=True;gain_values=[];core=[]
            for term in terms:
                for name in ["S","C"]:
                    augmented=tables[name+"x"][term].values
                    for ref in [name,"U","R"+name+"x","R"+name]:
                        prior=tables[ref][term].values
                        change=prior-augmented
                        def gain(mask):
                            den=prior[mask].sum()
                            return change[mask].sum()/den if den>1e-14 else np.nan
                        q=np.argmax(change[i]+change[j])
                        mask=~np.isin(np.arange(len(prior)),[i[q],j[q]])
                        each=dict(gain=change.sum()/prior.sum(),drop=gain(mask),separate=gain(sep),
                                  clean=gain((initial>2021)|(final<2020)),omit=min(gain((initial>yr)|(final<yr)) for yr in range(initial.min(),final.max()+1)))
                        ok &= all(x>0 for x in each.values()) and (ref!=name or each["gain"]>=.01)
                        if ref==name:gain_values.append(each["gain"])
                        if term==terms[0] and ref==name and name=="C":core.append(each["gain"])
                        reports.append(dict(asset=k,h=h,regime=reg,part=side,metric=term,model=name+"x",ref=ref,**each))
            counts.append(dict(asset=k,h=h,regime=reg,part=side,n=len(u),independent=sum(sep),events=len(focus),
                       distinct=independent,core=core[0],minimum=min(gain_values),eligible=ready,stable=ok))
    out(pd.DataFrame(reports),"r1174/sensitivity.csv")
    c=pd.DataFrame(counts)
    out(c,"r1174/support.csv")
    items=[]
    for (k,h,part),g in c.groupby(["asset","h","part"]):
        assert len(g)==2
        support=g.eligible.all()
        ok=support and g.stable.all()
        items.append(dict(id=f"EMP-DISTR-{k}-{h}-{part}",asset=k,h=h,part=part,n=g.n.min(),events=g.events.min(),
                    distinct=g.distinct.min(),skill=g.core.min(),minimum=g.minimum.min(),pass_screen=ok,
                    outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED"))
    s=pd.DataFrame(items)
    out(s,"r1175/scores.csv");out(pd.DataFrame(alerts),"r1176/alerts.csv")
    print(s.groupby(["part","outcome"]).size(),s[s.pass_screen])
if __name__=="__main__":run()
