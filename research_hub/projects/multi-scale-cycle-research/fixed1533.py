"""ECB-SAME-TARGET-LEAD. Keep the forecast year fixed. No individual-level data persisted."""
from ecb1523 import get,pd,np,out
from turn422 import ridge
from predict956 import nonoverlap
from fx1216 import rates
from reprice1293 import store
topics=["HICP","RGDP"]
def build():
    micro,_,dates=get()
    panel={(q,k,y):a.set_index("id").value for (q,k,y),a in micro.groupby(["period","axis","year"])}
    clock=pd.read_csv("r1523/timing.csv",parse_dates=["start_date","end_date","publication_date","joint","resolved"]).set_index("period")
    info=pd.read_csv("r1499/information.csv").set_index("period")
    rev=pd.read_csv("r1524/revisions.csv").query("tenor==1").set_index(["period","axis"])
    policy=pd.read_csv("r1500/policy.csv",parse_dates=["decision"])
    inputs=[];rows=[];skip=[]
    for name,r in clock.iterrows():
        t=pd.Period(name,freq="Q")
        year=t.year+1
        if name not in info.index:continue
        if pd.isna(r.joint) or r.joint>policy.decision.max():
            skip.append(dict(period=name,reason="no_verified_date" if pd.isna(r.joint) else "policy_coverage"));continue
        p=policy[policy.decision<=r.joint]
        change=p[p.decision>r.joint-pd.Timedelta(days=93)].net.sum()
        known=info.loc[name]
        item=dict(period=name,origin=r.joint,year=year,season=t.quarter,distance=8-t.quarter,
            supply=known.supplyB3,demand=known.demandB3,sf=known.supplyF3,df=known.demandF3,
            previous_s=known.supply_last,previous_d=known.demand_last,rate=p.rate.iloc[-1],move=change)
        for k in topics:
            v=rev.loc[(name,k)]
            assert v.year==year
            item[k]=v["new"];item[k+"_fixed"]=v.fixed;item[k+"_within"]=v.within
        inputs.append(item)
        for h in [1,2,4]:
            future=str(t+h)
            if future not in clock.index:
                skip.append(dict(period=name,h=h,reason="not_published"));continue
            finish=clock.loc[future]
            if finish.start_date<=r.joint or pd.isna(finish.publication_date):
                skip.append(dict(period=name,h=h,reason="not_entire_round"));continue
            for k in topics:
                a=panel[name,k,year];b=panel.get((future,k,year))
                if b is None:
                    skip.append(dict(period=name,h=h,reason="no_target",axis=k));continue
                assert abs(a.mean()-item[k])<1.e-9
                both=pd.concat([a.rename("a"),b.rename("b")],axis=1,join="inner")
                assert len(both)>5
                rows.append(dict(period=name,year=year,axis=k,h=h,forecast_round=future,start=finish.start_date,mature=finish.publication_date,
                       people=len(both),all_change=b.mean()-a.mean(),within_change=(both.b-both.a).mean(),
                       lead=(finish.start_date-r.joint).days,days=(finish.publication_date-r.joint).days))
    a=pd.DataFrame(inputs);y=pd.DataFrame(rows)
    out(a,"r1528/inputs.csv")
    out(y,"r1528/labels.csv")
    out(pd.DataFrame(skip),"r1528/missing.csv")
    z=y.merge(a,on=["period","year"],validate="many_to_one")
    out(z.groupby(["axis","h"]).agg(n=("origin","size"),people=("people","min"),lead=("lead","median"),shortest=("lead","min"),
        days=("days","median"),first=("origin","min"),last=("origin","max")).reset_index(),"r1529/coverage.csv")
    return z
def predict(v,k,method):
    j=next(t for t in topics if t!=k)
    s=[k,k+"_fixed","distance","supply","demand"]
    c=s+[j,j+"_fixed",k+"_within",j+"_within","rate","move","previous_s","previous_d"]
    addition=["sf","df"]
    a=v.dropna(subset=c+addition).sort_values("origin")
    assert a.mature.is_monotonic_increasing and a.origin.is_unique and (a.origin<a.start).all()
    n=np.searchsorted(a.mature.values,a.origin.values,side="left")
    ix=np.flatnonzero(n>=24)
    z=a.iloc[ix][["period","year","origin","axis","h","start","mature","sf","df","days","lead"]].copy()
    z["method"]=method;z["last"]=a.mature.iloc[n[ix]-1].array;z["n_train"]=n[ix]
    assert (z["last"]<z.origin).all()
    z["separate"]=nonoverlap(z.assign(end=z.mature+pd.Timedelta(days=1)))
    y=a[method+"_change"].to_numpy()
    z["y"]=y[ix];z["hold"]=a[k+("_within" if method=="within" else "_fixed")].to_numpy()[ix]
    z["zero"]=0.;z["U"]=[y[:n[i]].mean() for i in ix]
    seasons=a.season.to_numpy()
    z["seasonal"]=[y[:n[i]][seasons[:n[i]]==seasons[i]].mean() for i in ix]
    for label,cols in [("S",s),("C",c),("Sx",s+addition),("Cx",c+addition)]:
        x=a[cols].to_numpy()
        z[label]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix]
    return z
def assess(v):
    s=v.origin.dt.year;t=v.mature.dt.year
    pos=min(min(v[k].gt(0).sum(),v[k].lt(0).sum()) for k in ["sf","df"])
    support=len(v)>=60 and v.year.nunique()>=12 and v.separate.sum()>=20 and pos>=12
    i,j=np.where(v.mature.values[:,None]<v.origin.values[None,:])
    info=dict(n=len(v),independent=v.separate.sum(),years=v.year.nunique(),least=pos,first=v.origin.min(),last=v.origin.max())
    passed=True
    for p in [1,2]:
        suffix="" if p==2 else "_abs"
        controls=["U","hold","seasonal","zero"]
        err=v[controls+["S","C","Sx","Cx"]].sub(v.y,axis=0).abs().pow(p)
        m=err.mean()
        info.update({k+suffix:a for k,a in m.items()})
        for b in ["S","C"]:
            x=(err[b]-err[b+"x"]).to_numpy()
            def gain(mask):
                den=err.loc[mask,b].sum()
                return x[mask].sum()/den if den else np.nan
            q=np.argmax(x[i]+x[j])
            checks=dict(gain=gain(s.notna()),independent=gain(v.separate),year=min(gain(v.year!=yy) for yy in v.year.unique()),
               covid=gain((s>2021)|(t<2020)),inflation=gain((s>2023)|(t<2022)),
               trim=gain(~np.isin(np.arange(len(v)),[i[q],j[q]])),common=gain(v.common))
            passed &= (p==1 or checks["gain"]>=.01) and all(a>0 for a in checks.values()) and m[b+"x"]<m[controls].min()
            info.update({b+"_"+k+suffix:z for k,z in checks.items()})
    return dict(**info,support=support,passed=bool(passed and support))
def run():
    z=build()
    paths=[]
    for (axis,h),v in z.groupby(["axis","h"]):
        paths.extend(predict(v,axis,k) for k in ["all","within"])
    x=pd.concat(paths,ignore_index=True)
    x["common"]=x.groupby(["axis","period"]).origin.transform("size").eq(6)
    store(x,"r1530/paths.csv.gz")
    rows=[]
    for (k,h,m),v in x.groupby(["axis","h","method"]):
        rows.append(dict(axis=k,h=h,method=m,shared=v.common.sum(),**assess(v)))
    a=pd.DataFrame(rows)
    out(a,"r1531/metrics.csv")
    items=[]
    for (k,h),g in a.groupby(["axis","h"]):
        v=g[g.method=="within"].iloc[0]
        allrows=g[g.method=="all"].iloc[0]
        ok=g.passed.all()
        items.append(dict(id=f"ECB-FIXED-{k}-{h}",asset=k,h=h,n=v.n,independent=v.independent,years=v.years,
                         skill=v.C_gain,simple=v.S_gain,all_people=allrows.C_gain,common=v.C_common,pass_screen=ok,
                         outcome="BLOCKED" if not g.support.all() else "EXPLORATORY" if ok else "REJECTED"))
    out(pd.DataFrame(items),"r1532/scores.csv")
    fx=rates()
    days=fx.index
    support=[]
    for q in z[["period","origin"]].drop_duplicates().itertuples():
        i=days.searchsorted(q.origin,side="right")
        for h in [1,5,21,63,126,252]:
            support.append(dict(period=q.period,origin=q.origin,h=h,first=days[i] if i<len(days) else None,
                      end=days[i+h] if i+h<len(days) else None))
    out(pd.DataFrame(support),"r1533/market.csv")
if __name__=="__main__":run()
