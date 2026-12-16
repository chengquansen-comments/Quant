"""ECB survey-to-policy direct horizon comparisons."""
from europolicy1501 import pd,np,out,nonoverlap,ridge
def forecast(g):
    s=["rate","change93","change365","side","age","supplyB3","demandB3"]
    c=s+["EURUSD","EURGBP","supply_last","demand_last"]
    add=["supplyF3","demandF3"]
    v=g.dropna(subset=c+add+["y","hold"]).sort_values("origin")
    assert v.mature.is_monotonic_increasing and v.origin.is_unique
    n=np.searchsorted(v.mature.values,v.origin.values,side="left")
    ix=np.flatnonzero(n>=24)
    a=v.iloc[ix][["origin","period","clock","h","begin","mature","y","hold","moves","first","episode"]+add].copy()
    a["n_train"]=n[ix];a["last"]=v.mature.iloc[n[ix]-1].array
    assert (a["last"]<a.origin).all()
    a["separate"]=nonoverlap(a.assign(end=a.mature+pd.Timedelta(days=1)))
    a["zero"]=0.
    y=v.y.to_numpy()
    a["U"]=[y[:n[i]].mean() for i in ix]
    for key,cols in [("S",s),("C",c),("Sx",s+add),("Cx",c+add)]:
        x=v[cols].to_numpy(float)
        a[key]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix]
    return a
def assess(v):
    o=v.origin.dt.year;e=v.mature.dt.year
    i,j=np.where(v.mature.values[:,None]<v.origin.values[None,:])
    least=min(min(v[k].gt(0).sum(),v[k].lt(0).sum()) for k in ["supplyF3","demandF3"])
    ok=len(v)>=60 and o.nunique()>=10 and v.separate.sum()>=20 and least>=12
    info=dict(n=len(v),independent=v.separate.sum(),years=o.nunique(),least=least,actions=v.moves.gt(0).sum(),distinct=v["first"].nunique())
    better=True
    for p in [2,1]:
        err=v[["U","zero","hold","S","C","Sx","Cx"]].sub(v.y,axis=0).abs().pow(p)
        avg=err.mean();suffix="" if p==2 else "_abs"
        info.update({k+suffix:val for k,val in avg.items()})
        for key in ["S","C"]:
            delta=(err[key]-err[key+"x"]).to_numpy()
            def compare(mask):
                den=err.loc[mask,key].sum()
                return delta[mask].sum()/den if den else np.nan
            ix=np.argmax(delta[i]+delta[j])
            mask=~np.isin(np.arange(len(v)),[i[ix],j[ix]])
            stats=dict(gain=compare(o.notna()),drop=compare(mask),split=compare(v.separate),debt=compare((o>2012)|(e<2010)),
               shock=compare((o>2021)|(e<2020)),year=min(compare((o>t)|(e<t)) for t in range(o.min(),e.max()+1)))
            better &= (p==1 or stats["gain"]>=.01) and all(z>0 for z in stats.values()) and avg[key+"x"]<min(avg.U,avg["zero"],avg.hold)
            info.update({key+"_"+s+suffix:val for s,val in stats.items()})
    return dict(**info,support=ok,pass_screen=bool(ok and better))
def run():
    a=pd.read_csv("r1499/information.csv")
    x=pd.read_csv("r1500/windows.csv",parse_dates=["origin","mature","begin"]).merge(a,on="period",validate="many_to_one")
    rows=[];paths=[]
    for (clock,h),v in x.groupby(["clock","h"]):
        z=forecast(v);paths.append(z)
        rows.append(dict(clock=clock,h=h,**assess(z)))
    combined=pd.concat(paths,ignore_index=True)
    out(combined,"r1502/paths.csv")
    m=pd.DataFrame(rows)
    out(m,"r1503/results.csv")
    compare=[];scores=[]
    for h,v in m.groupby("h"):
        core=v[v.clock.eq("conservative")].iloc[0]
        other=v[v.clock.eq("known")].iloc[0]
        ok=v.pass_screen.all()
        scores.append(dict(id=f"ECB-SURVEY-POLICY-{h}",asset="DFR",h=h,n=core.n,independent=core.independent,skill=core.C_gain,
               simple=core.S_gain,dated_n=other.n,dated=other.C_gain,pass_screen=ok,
               outcome="BLOCKED" if not v.support.all() else "EXPLORATORY" if ok else "REJECTED"))
        p=combined[combined.h==h]
        q=p[p.clock=="known"].merge(p[p.clock=="conservative"],on="period",validate="one_to_one",suffixes=("_day","_late"))
        for identity in ["day","late"]:
            truth=q["y_"+identity]
            base=(truth-q["C_"+identity])**2;extended=(truth-q["Cx_"+identity])**2
            compare.append(dict(h=h,clock=identity,n=len(q),different=(q.y_day-q.y_late).abs().gt(1e-9).sum(),
                     same_window=q.begin_day.eq(q.begin_late).sum(),C_gain=1-extended.sum()/base.sum() if base.sum()>0 else None))
    out(pd.DataFrame(scores),"r1504/scores.csv");out(pd.DataFrame(compare),"r1504/matched.csv")
if __name__=="__main__":run()
