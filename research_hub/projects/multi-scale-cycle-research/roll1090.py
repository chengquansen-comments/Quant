"""Core and headline CPI: growth rate roll-off and revision accounting."""
from clock1066 import PHASE,history,pd,np,out
def events(x,label):
    z=[]
    for e in x.itertuples():
        u=pd.Period(e.unit);v=u+1
        a=label[v];b=label[v-1]
        def acc(series,t):return series[t]-2*series[t-3]+series[t-6]
        ready=a.loc[u-6:u].notna().all() and e.source=="released"
        change=a[u]-a[u-1]
        leaving=-2*(a[u-3]-a[u-4])+a[u-6]-a[u-7]
        prev=acc(b,u-1)
        rev=acc(a,u-1)-prev
        value=acc(a,u) if ready else np.nan
        if not (a.loc[u-7:u].notna().all() and b.loc[u-7:u-1].notna().all() and ready):change=leaving=prev=rev=np.nan
        if np.isfinite(change+leaving+rev+prev):
            assert abs(prev+change+leaving+rev-value)<1e-9
        z.append(dict(axis="P",day=e.day,unit=e.unit,begin=e.begin,finish=e.finish,valid=ready,source=e.source,
                  value=value,change=change,leaving=leaving,revision=rev,old=prev))
    s=PHASE(pd.DataFrame(z),2)
    s["active"]=True
    return s
def run():
    h=pd.read_csv("r1073/states.csv",parse_dates=["day","begin","finish"]).query("axis=='P' and credit==2")
    h=h.sort_values("day")
    a=events(h,history("pcpi"));b=events(h,history("pcpix"))
    assert (a.turn.to_numpy()==h.turn.to_numpy()).all()
    assert (a.phase.to_numpy()==h.phase.to_numpy()).all()
    level=a.merge(b,on=["unit","day"],suffixes=("","_core"),validate="one_to_one")
    out(level,"r1089/paired.csv")
    cohort=pd.read_csv("r1085/primary.csv",parse_dates=["origin"])
    d=level.merge(cohort[["origin","y","n","target_date"]],left_on="day",right_on="origin",how="left",validate="one_to_one")
    z=d[d.turn].dropna(subset=["change","leaving","old","revision"]).copy()
    for k in ["change","leaving","revision"]:
        z["without_"+k]=np.sign(z.value-z[k])==z.phase
    z["same_core"]=z.turn_core&(z.phase_core==z.phase)
    z["core_agrees"]=z.phase_core==z.phase
    out(z[["day","unit","phase","value","change","leaving","revision","old","without_change","without_leaving","without_revision",
           "same_core","core_agrees","y","n","target_date"]],"r1089/roll.csv")
    report=[]
    for scope,t in [("all",z),("eligible",z[z.y.notna()]),("matched",z[z.n>=3])]:
        for k in ["without_change","without_leaving","without_revision","same_core","core_agrees"]:
            for flag,g in t.groupby(k):
                s=g.dropna(subset=["y"])
                report.append(dict(scope=scope,flag=k,value=flag,n=len(g),scored=len(s),hits=s.y.sum(),distinct=s.target_date.nunique()))
    out(pd.DataFrame(report),"r1090/parts.csv")
    print(len(z),a.turn.sum(),b.turn.sum(),z.same_core.sum(),z.without_change.sum(),z.without_leaving.sum())
if __name__=="__main__":run()
