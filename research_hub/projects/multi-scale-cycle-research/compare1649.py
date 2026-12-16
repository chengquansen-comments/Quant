"""EURO-HICP-FX 1.0. Compare flash and monthly releases on common historical target months."""
from quotes1645 import pd,np,out,Path,groups,cache
from predict956 import nonoverlap
def assess(g):
    g=g.sort_values("origin").reset_index(drop=True)
    sep=nonoverlap(g.assign(end=g.mature))
    i,j=np.where(g.mature.values[:,None]<g.origin.values[None,:])
    first=g.origin.dt.year;last=g.mature.dt.year
    least=min(g.signal.gt(0).sum(),g.signal.lt(0).sum())
    ok=len(g)>=100 and first.nunique()>=10 and sep.sum()>=20 and least>=15
    info=dict(n=len(g),years=first.nunique(),independent=sep.sum(),least=least,shared=g.shared.sum(),support=ok)
    for p,label in [(1,"mae"),(2,"mse")]:
        loss=g[["S","C","Sx","Cx","U","hold"]].sub(g.truth,axis=0).abs().pow(p)
        mean=loss.mean()
        info.update({label+"_"+k:t for k,t in mean.items()})
        for b in ["S","C"]:
            v=(loss[b]-loss[b+"x"]).to_numpy()
            pick=np.argmax(v[i]+v[j])
            def gain(mask):return v[mask].sum()/loss.loc[mask,b].sum()
            stats=dict(full=gain(first.notna()),shared=gain(g.shared),split=gain(sep),trim=gain(~np.isin(np.arange(len(g)),[i[pick],j[pick]])),
                  year=min(gain((first>t)|(last<t)) for t in first.unique()),crisis=gain((first>2021)|(last<2020)),
                  energy=gain((first>2023)|(last<2022)))
            ok &= stats["full"]>=(.01 if p==2 else 0) and min(stats.values())>0 and mean[b+"x"]<min(mean.hold,mean.U)
            info.update({label+"_"+b+"_"+k:q for k,q in stats.items()})
    return dict(**info,pass_screen=bool(ok))
def run():
    for n in range(1646,1650):Path("r"+str(n)).mkdir(exist_ok=True)
    v=pd.read_csv(cache/"predictions.csv.gz",parse_dates=["origin","end","mature"])
    both=["asset","stage","delay","age","measure","period"]
    v["shared"]=v[v.h!=0].groupby(both).h.transform("size").reindex(v.index).eq(np.where(v.measure=="risk",5,6))
    v.loc[v.h.eq(0),"shared"]=True
    fields=groups+["measure"]
    d=pd.DataFrame([dict(zip(fields,k),**assess(g)) for k,g in v.groupby(fields)])
    out(d,"r1646/metrics.csv")
    z=v.query("age==0 & delay==0 & h>0").copy()
    keys=["asset","measure","h"]
    z=z[z.groupby(keys+["period"]).stage.transform("size")==2]
    rows=[]
    for k,g in z.groupby(keys):
        r=dict(zip(keys,k))
        for stage,x in g.groupby("stage"):
            loss=x[["C","Cx","S","Sx","hold","U"]].sub(x.truth,axis=0).pow(2).mean()
            r.update({stage+"_C":1-loss.Cx/loss.C,stage+"_S":1-loss.Sx/loss.S,
                      stage+"_hold":1-loss.Cx/loss.hold,stage+"_U":1-loss.Cx/loss.U})
        assert g.stage.nunique()==2
        rows.append(dict(**r,n=g.period.nunique()))
    out(pd.DataFrame(rows),"r1647/common.csv")
    intervals=pd.read_csv("r1644/interval.csv")
    out(intervals.groupby(["asset","delay","warning","quick"]).agg(n=("period","size"),length=("quotes","median"),
      inside=("interval","median"),around=("announcement","median"),abs_inside=("interval",lambda r:r.abs().median())).reset_index(),"r1648/warnings.csv")
    scores=[]
    for (asset,stage,measure,h),g in d.groupby(["asset","stage","measure","h"]):
        assert len(g)==4
        r=g.query("age==0 & delay==0").iloc[0]
        passed=g.pass_screen.all()
        scores.append(dict(id=f"EA-HICP-{asset}-{stage}-{measure}-{h}",asset=asset,stage_name=stage,measure=measure,h=h,n=r.n,
             independent=r.independent,skill=r.mse_C_full,simple=r.mse_S_full,passed=g.pass_screen.sum(),pass_screen=passed,
             outcome="BLOCKED" if not g.support.all() else "EXPLORATORY" if passed else "REJECTED"))
    a=pd.DataFrame(scores)
    out(a,"r1649/scores.csv")
    print(a.outcome.value_counts(),a.passed.sum())
    print(a.nlargest(6,"skill").to_string(index=False))
if __name__=="__main__":run()
