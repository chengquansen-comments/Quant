"""PAYROLL-WEEKLY-CLOCK 1.0. Common origins are a diagnostic, never an admission filter for training."""
from payroll1429 import pd,np,out,stages
names=["S0","C0","S","C","Sx","Cx","H","half"]
def score(g):
    y=g.y
    o=g.origin.dt.year;last=g.release.dt.year
    loss=g[names].sub(y,axis=0).pow(2);mean=loss.mean()
    pos=g.CCSAnear.gt(0).sum();neg=g.CCSAnear.lt(0).sum()
    enough=len(g)>=60 and o.nunique()>=8 and min(y.sum(),len(y)-y.sum())>=15 and min(pos,neg)>=10
    result=dict(n=len(g),years=o.nunique(),events=y.sum(),negative=g.decline.sum(),up=pos,down=neg,
                  ref_median=g.ref_days.median(),reference_after=g.ref_days.gt(0).sum(),**mean.to_dict())
    acceptable=True
    for key in ["S","C"]:
        delta=loss[key]-loss[key+"x"]
        def gain(mask):
            den=loss.loc[mask,key].sum()
            return delta[mask].sum()/den if den else np.nan
        checks=dict(gain=gain(o.notna()),trim=gain(~g.index.isin(delta.nlargest(2).index)),
                 clean=gain((o>2021)|(last<2020)),recent=gain(o>=2022),
                 omit=min(gain((o>t)|(last<t)) for t in range(o.min(),last.max()+1)))
        acceptable &= checks["gain"]>=.01 and all(v>0 for v in checks.values()) and mean[key+"x"]<mean[["S0","C0","H","half"]].min()
        result.update({key+"_"+k:v for k,v in checks.items()})
        result[key+"_initial"]=1-mean[key]/mean[key+"0"]
    for key in names:
        p=g[key].ge(.5)
        result[key+"_hit"]=y[p].sum();result[key+"_miss"]=y[~p].sum();result[key+"_false"]=(1-y[p]).sum()
    return dict(**result,support=enough,pass_screen=bool(enough and acceptable))
def run():
    a=pd.read_csv("r1431/paths.csv.gz",parse_dates=["origin","release","cutoff","last"])
    rows=[];same=[];proposal=[]
    for key,g in a.groupby(["stage","clock","sample","delay"]):
        for mode,d in [("available",g),("common",g[g.shared])]:
            rows.append(dict(zip(["stage","clock","sample","delay"],key),comparison=mode,**score(d)))
    m=pd.DataFrame(rows)
    out(m[m["sample"]=="all"],"r1432/metrics.csv")
    out(m[m["sample"]=="clean"],"r1433/retrain.csv")
    for stage,g in m.groupby("stage"):
        assert len(g)==16
        v=g[(g["sample"]=="all")&(g.clock=="current")&g.delay.eq(0)&g.comparison.eq("available")].iloc[0]
        enough=g.support.all();good=g.pass_screen.all()
        proposal.append(dict(id="CCSA-PAYROLL-"+stage,asset="PAYEMS",stage_date=stage,n=v.n,events=v.events,minimum=g.n.min(),
            skill=v.C_gain,simple=v.S_gain,successes=g.pass_screen.sum(),pass_screen=good,
            outcome="BLOCKED" if not enough else "EXPLORATORY" if good else "REJECTED"))
    out(pd.DataFrame(proposal),"r1434/scores.csv")
    for name,g in a[a.shared].groupby(["clock","sample","delay"]):
        for model in names:
            p=g.pivot(index="period",columns="stage",values=model)[stages]
            y=g.groupby("period").y.first().reindex(p.index)
            assert p.notna().all().all() and g.groupby("period").y.nunique().max()==1
            loss=p.sub(y,axis=0).pow(2)
            for current,prior in zip(stages,["prior_month"]+stages[:-1]):
                correct=p[current].ge(.5).eq(y)
                before=p[prior].ge(.5).eq(y)
                same.append(dict(zip(["clock","sample","delay"],name),model=model,stage=current,previous=prior,n=len(p),
                    brier=loss[current].mean(),total_gain=1-loss[current].sum()/loss.prior_month.sum(),step=1-loss[current].sum()/loss[prior].sum(),
                    correct=correct.sum(),fixed=(correct&~before).sum(),lost=(~correct&before).sum()))
    out(pd.DataFrame(same),"r1435/steps.csv")
    print(m.groupby(["sample","comparison"]).pass_screen.sum())
if __name__=="__main__":run()
