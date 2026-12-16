"""CREDIT-POLICY-GAP 1.0. Price information omitted from stale macro controls."""
from project1193 import pd,np,controls,coeff,out
from turn422 import ridge
extra=["level","known"]
def setup():
    x=pd.read_csv("r1190/inputs.csv")
    y=pd.read_csv("r1191/outcomes.csv").query("target=='M' and h==6")
    panel=x.merge(y,on="origin").dropna().copy()
    panel.origin=pd.PeriodIndex(panel.origin,freq="M")
    panel.mature=pd.PeriodIndex(panel.mature,freq="M")
    actions=pd.read_csv("r690/actions.csv",parse_dates=["date"])
    monthly=pd.read_csv("r691/monthly.csv").set_index("month")
    monthly.index=pd.PeriodIndex(monthly.index,freq="M")
    actions["month"]=actions.date.dt.to_period("M")
    complete=pd.Period("2026-08")
    target=actions.groupby("month").midpoint.last().reindex(monthly.index).ffill()
    assert (target.loc[:complete]==monthly.target.loc[:complete]).all()
    panel["start_spread"]=panel.spread-panel.C
    for name,h in [("level",0),("end_level",-2),("earlier",-5),("new_level",6)]:
        panel[name]=target.loc[:complete].reindex(panel.origin+h).values
    panel["known"]=panel.level-panel.end_level
    panel["future"]=panel.new_level-panel.level
    panel["decision_mature"]=panel.origin+7
    panel["direction"]=0
    panel["event"]=None
    for i,r in panel.iterrows():
        moves=actions[(actions.month>r.origin)&(actions.month<=r.origin+6)]
        if moves.empty:continue
        panel.at[i,"event"]=str(moves.date.iloc[0].date())
        panel.at[i,"direction"]=moves.dir.iloc[0]
    assert len(panel)==314 and panel.shared.sum()==300 and panel.future.notna().all()
    out(panel,"r1198/panel.csv")
    return panel.sort_values("origin")
def static(v):
    d=v[v.shared].copy()
    s,c=controls("C","M")
    rest=[col for col in c if col!="spread"]
    trials={"none":[],"S":s,"K":c,"omit":rest,"initial":rest+["start_spread"],"known":c+extra,"start_known":rest+["start_spread"]+extra}
    rows=[];details=[]
    for target in ["known","future","y"]:
        w=d.copy();w["y"]=d[target]
        for label,design in trials.items():
            if target=="known" and "known" in design:continue
            info=coeff(w,design,"C",6)
            rows.append(dict(target=target,design=label,**info))
        X=np.column_stack([np.ones(len(w)),w[c+["C"]].values])
        b=np.linalg.lstsq(X,w.y.values,rcond=None)[0]
        scale=w.C.std(ddof=0)
        marginal=w.y.cov(w.C,ddof=0)/scale
        terms=b[1:-1]*np.array([w[q].cov(w.C,ddof=0) for q in c])/scale
        assert abs(marginal-terms.sum()-b[-1]*scale)<1e-8
        for name,r in zip(c,terms):
            details.append(dict(target=target,control=name,component=r,unadjusted=marginal,adjusted=b[-1]*scale))
        alt=[a for a in rows if a["target"]==target and a["design"]=="initial"][0]
        assert abs(alt["effect"]-(b[-1]+b[c.index("spread")+1])*scale)<1e-8
    out(pd.DataFrame(details),"r1199/conditioning.csv")
    out(pd.DataFrame(rows),"r1200/contrasts.csv")
def dynamic(d):
    s,c=controls("C","M")
    initial=pd.read_csv("r1197/independent.csv").set_index("origin")
    records=[]
    for target,lag in [("y",8),("future",8),("future",7)]:
        y=d[target].to_numpy()
        due=d.origin.array.asi8+lag
        dates=d.origin.array.asi8
        n=np.searchsorted(due,dates,side="left")
        at=np.where(d.origin.astype(str).isin(initial.index))[0]
        assert len(at)==246 and n[at].min()>=60
        for update in [False,True]:
            for name,base in [("S",s),("K",c)]:
                X=d[base+(extra if update else [])+["C"]].to_numpy()
                for i in at:
                    j=n[i];r=d.iloc[i];assert due[j-1]<dates[i]
                    baseline=ridge(X[:j,:-1],y[:j],X[i,:-1])
                    plus=ridge(X[:j],y[:j],X[i])
                    if target=="y" and not update:
                        prev=initial.loc[str(r.origin)]
                        key="S" if name=="S" else "C"
                        assert max(abs(prev[key]-baseline),abs(prev[key+"x"]-plus))<1e-8
                    records.append(dict(target=target,lag=lag,updated=update,model=name,origin=r.origin,
                         last=d.origin.iloc[j-1]+lag,n_train=j,actual=y[i],baseline=baseline,plus=plus,U=y[:j].mean(),zero=0.,
                         hold=r.hold if target=="y" else np.nan,
                         first=r.direction,event=r.event,prior_move=r.known))
    f=pd.DataFrame(records)
    # The policy-level extension must come from the exact previous six months even for an absent macro vintage.
    m=pd.read_csv("r691/monthly.csv").set_index("month").target
    q=f.target=="future"
    f.loc[q,"hold"]=[m[str(t)]-m[str(t-6)] for t in f.loc[q,"origin"]]
    assert f.hold.notna().all()
    out(f,"r1201/paths.csv")
    results=[]
    for k,g in f.groupby(["target","lag","updated","model"]):
        info=dict(zip(["target","lag","updated","model"],k))
        for case,v in [("all",g),("pause",g[g["first"]==0]),("raise",g[g["first"]>0]),("cut",g[g["first"]<0]),
            ("already",g[g.prior_move!=0]),("flat",g[g.prior_move==0]),
            ("clean",g[(g.origin.dt.year>2021)|((g.origin+8).dt.year<2020)])]:
            e=v[["baseline","plus","U","hold","zero"]].sub(v.actual,axis=0)
            a=e.abs().mean();b=e.pow(2).mean()
            results.append(dict(**info,case=case,n=len(v),events=v.event.nunique(),gain=1-b.plus/b.baseline,
                 mae=1-a.plus/a.baseline,**b.to_dict()))
    a=pd.DataFrame(results)
    out(a,"r1202/groups.csv");out(a[a.case=="all"],"r1203/overall.csv")
    print(len(f))
if __name__=="__main__":
    data=setup();static(data);dynamic(data)
