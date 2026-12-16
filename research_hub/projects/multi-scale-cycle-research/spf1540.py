"""ECB-SPF-FIXINGS 1.0. Robustness includes matched sample and forecast-year omissions."""
from spf1537 import pd,np,out,nonoverlap,keys,main
from effects959 import variables
def assess(v):
    y=v.origin.dt.year;end=v.mature.dt.year
    minimum=min(min(v[k].gt(0).sum(),v[k].lt(0).sum()) for k in ["side","second"])
    good=len(v)>=60 and y.nunique()>=10 and v.separate.sum()>=20 and minimum>=12
    i,j=np.where(v.end.values[:,None]<=v.origin.values[None,:])
    report=dict(n=len(v),years=y.nunique(),least=minimum,independent=v.separate.sum(),start=v.origin.min(),last=v.origin.max())
    score=True
    for power in [2,1]:
        loss=v[variables].sub(v.truth,axis=0).abs().pow(power);avg=loss.mean()
        suffix="" if power==2 else "_abs"
        report.update({key+suffix:a for key,a in avg.items()})
        for b in ["S","C"]:
            diff=(loss[b]-loss[b+"x"]).to_numpy()
            def gain(mask):
                den=loss.loc[mask,b].sum()
                return diff[mask].sum()/den if den else np.nan
            pick=np.argmax(diff[i]+diff[j])
            stats=dict(gain=gain(y.notna()),trim=gain(~np.isin(np.arange(len(v)),[i[pick],j[pick]])),split=gain(v.separate),
               covid=gain((y>2021)|(end<2020)),energy=gain((y>2023)|(end<2022)),
               target_year=min(gain(v.year!=t) for t in v.year.unique()),
               omit=min(gain((y>t)|(end<t)) for t in range(y.min(),end.max()+1)),shared=gain(v.shared))
            score &= (power==1 or stats["gain"]>=.01) and min(stats.values())>0 and avg[b+"x"]<min(avg.U,avg.hold)
            report.update({b+"_"+key+suffix:a for key,a in stats.items()})
    return dict(**report,support=good,pass_screen=bool(good and score))
def run():
    a=pd.read_csv("r1537/paths.csv.gz",parse_dates=["origin","end","mature"])
    a["shared"]=a.groupby(["asset","clock","version","delay","measure","period"]).h.transform("size").eq(np.where(a.measure=="vol",5,6))
    rows=[];arrival=[]
    columns=keys+["measure","version"]
    for name,g in a.groupby(columns):
        rows.append(dict(zip(columns,name),shared=g.shared.sum(),**assess(g.sort_values("origin"))))
    d=pd.DataFrame(rows)
    out(d,"r1538/metrics.csv")
    v=pd.read_csv("r1535/arrival.csv")
    for k,g in v.groupby("asset"):
        for f in ["fixed_RGDP","within_RGDP","fixed_HICP","within_HICP"]:
            r=g[[f,"waiting_move","arrival"]].rank().corr()[f]
            arrival.append(dict(asset=k,source=f,n=len(g),while_unpublished=r.waiting_move,around_release=r.arrival))
    out(pd.DataFrame(arrival),"r1539/reaction.csv")
    scores=[]
    for (k,t,h),g in d.groupby(["asset","measure","h"]):
        assert len(g)==8
        v=g[(g.version=="within")&(g.clock=="slow")&g.delay.eq(0)].iloc[0]
        other=g[(g.version=="fixed")&(g.clock=="slow")&g.delay.eq(0)].iloc[0]
        enough=g.support.all();ok=g.pass_screen.all()
        scores.append(dict(id=f"SPF-FX-{k}-{t}-{h}",asset=k,h=h,measure=t,n=v.n,independent=v.independent,skill=v.C_gain,simple=v.S_gain,
           fixed=other.C_gain,shared=v.C_shared,passed=g.pass_screen.sum(),pass_screen=ok,
           outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED"))
    s=pd.DataFrame(scores)
    out(s,"r1540/scores.csv")
    print(s.outcome.value_counts(),s.passed.sum(),s.groupby(["asset","measure"]).skill.median())
if __name__=="__main__":run()
