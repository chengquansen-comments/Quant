"""CREDIT RELEASE INTERACTION. Evaluate each calendar, including unavailable basket regimes."""
from conditions1369 import pd,np,out,etf,coins,h1,h2,events,base
from predict956 import nonoverlap
from effects959 import indices,variables
keys=base+["measure"]
def group_minimum(v):
    n=[((v.phase==p)&(v.side==s)).sum() for p in [-1,1] for s in [-1,1]]
    episodes=[v[v.phase==p].episode.nunique() for p in [-1,1]]
    return dict(min_cell=min(n),min_episodes=min(episodes))
def gains(v):
    if v is None or v.empty:return dict(n=0,S_gain=np.nan,C_gain=np.nan)
    loss=(v[variables].sub(v.truth,axis=0)**2).mean()
    return dict(n=len(v),S_gain=1-loss.Sx/loss.S,C_gain=1-loss.Cx/loss.C)
def run():
    jobs=[];checks=[];sensitivity=[];shared=[];gaps=[];summary=[]
    for name in ["return","risk"]:
        x=pd.read_csv(f"r1369/{name}.csv.gz")
        for col in ["origin","end","mature","last"]:x[col]=pd.to_datetime(x[col],utc=True,format="mixed")
        assert (x["last"]<x.origin).all()
        packets={k:z.sort_values("origin") for k,z in x.groupby(base+["scenario"])}
        for event in events:
            for asset in etf+coins:
                terms=(h1 if asset in etf else h2)[int(name=="risk"):]
                for regime in (["two","three"] if asset in ["ALT","BTC_ALT"] else ["all"]):
                    series=(event,asset,regime)
                    common=set.intersection(*(set(packets[series+(h,"main")].period) if series+(h,"main") in packets else set() for h in terms))
                    for h in terms:
                        info=dict(zip(keys,series+(h,name)))
                        label=series+(h,)
                        main=packets.get(label+("main",))
                        if main is None:
                            gaps.append(dict(**info,why="no_complete_prediction"));continue
                        delay=packets.get(label+("late",))
                        r=indices(main,delay)
                        support=group_minimum(main)
                        enough=r["outcome"]!="BLOCKED" and support["min_cell"]>=8 and support["min_episodes"]>=5
                        jobs.append(dict(**info,**support,**r))
                        ok=r["pass_screen"] and enough
                        for key in ["late","lag","exact"]:
                            v=packets.get(label+(key,))
                            v=v[v.period.isin(main.period)] if v is not None else None
                            q=gains(v)
                            checks.append(dict(**info,scenario=key,**q))
                            ok &= q["S_gain"]>0 and q["C_gain"]>0
                        a=main[main.period.isin(common)]
                        b=gains(a)
                        shared.append(dict(**info,**b,independent=nonoverlap(a).sum()))
                        ok &= b["S_gain"]>0 and b["C_gain"]>0
                        worst={}
                        for episode in main.episode.unique():
                            v=main[main.episode!=episode];f=gains(v)
                            sensitivity.append(dict(**info,episode=episode,removed=len(main)-len(v),**f))
                            for k in ["S_gain","C_gain"]:
                                worst[k]=min(worst.get(k,1.),f[k]) if f["n"] else np.nan
                                ok &= f[k]>0
                        summary.append(dict(id=f"RELEASE-CONDITION-{event}-{asset}-{regime}-{h}-{name}",**info,n=r["n"],independent=r["independent"],
                           **support,skill=r["C_gain"],simple=r["S_gain"],shared_n=b["n"],common=b["C_gain"],worst=worst["C_gain"],
                           pass_screen=ok,outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED"))
    out(pd.DataFrame(jobs),"r1370/metrics.csv")
    out(pd.DataFrame(checks),"r1370/timing.csv")
    out(pd.DataFrame(shared),"r1371/shared.csv")
    out(pd.DataFrame(gaps),"r1372/missing.csv")
    out(pd.DataFrame(sensitivity),"r1373/episodes.csv")
    d=pd.DataFrame(summary)
    assert len(gaps)+len(d)==308
    out(d,"r1373/scores.csv")
    out(d.groupby(["event","measure","outcome"]).agg(n=("h","size"),median=("skill","median"),positive=("skill",lambda a:a.gt(0).sum())).reset_index(),"r1372/coverage.csv")
    print(len(d),len(gaps),d.outcome.value_counts())
if __name__=="__main__":run()
