"""EA-MONEY-CREDIT 1.1. Target future economic months from actual delivery; no cross-definition imputation."""
from money1687 import changes,states,leads,summary,pd,np,Path,out,tokens
from eurofx1510 import ridge,nonoverlap,store
day=pd.Timedelta(days=1)
axes=list(tokens)
def base():
    d=changes(pd.concat([pd.read_csv(f"r{n}/values.csv",parse_dates=["day"]) for n in (1688,1682)],ignore_index=True))
    assert len(d)==500 and d[["current","prior"]].notna().all().all()
    assert d.groupby("period").day.nunique().eq(1).all()
    d["days"]=(d.day-pd.PeriodIndex(d.period,freq="M").end_time.normalize()).dt.days
    assert d.days.gt(0).all()
    policy=pd.read_csv("r1500/policy.csv",parse_dates=["decision"])
    d["policy"]=d.day.map(lambda t:policy.net[(policy.decision>t-93*day)&(policy.decision<=t)].sum() if t<=policy.decision.max() else np.nan)
    out(d[["period","day","days","axis","current","prior","old","restated","current_change","apparent","policy"]],"r1689/panel.csv")
    z=pd.concat([states(g,"current_change") for _,g in d.groupby("axis")],ignore_index=True)
    out(z,"r1690/states.csv")
    m=leads(z)
    out(summary(m),"r1690/leads.csv")
    v=d.pivot(index=["period","day"],columns="axis",values=["current","current_change"])
    v.columns=[tag+"_"+k for tag,k in v]
    return v.reset_index().set_index("period")
def features(k):return ["current_"+k,"current_change_"+k]
def forecast(d,t,h):
    a=d.copy().reset_index()
    a["month"]=(pd.PeriodIndex(a.day,freq="M")+h).astype(str)
    a["mature"]=a.month.map(d.day)
    a["truth"]=a.month.map(d["current_"+t])-a["current_"+t]
    a=a.dropna(subset=["mature"])
    assert a.day.is_unique and a.mature.is_monotonic_increasing and (a.day<pd.PeriodIndex(a.month,freq="M").start_time).all()
    n=np.searchsorted(a.mature.values,a.day.values,side="left")
    ix=np.flatnonzero(n>=24)
    y=a.truth.to_numpy()
    z=a.iloc[ix][["period","day","month","mature","truth"]].copy()
    z["target"]=t;z["h"]=h;z["n_train"]=n[ix];z["last"]=a.mature.iloc[n[ix]-1].array
    assert (z["last"]<z.day).all()
    z["zero"]=0.
    z["carry"]=a.iloc[ix]["current_change_"+t]
    z["U"]=[y[:n[i]].mean() for i in ix]
    def model(cols):
        x=a[cols].to_numpy(float)
        return [ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix]
    z["S"]=model(features(t))
    z["Cx"]=model(sum((features(k) for k in axes),[]))
    for s in axes:
        if t==s:continue
        v=z.copy()
        v["source"]=s
        v["news"]=a.iloc[ix]["current_change_"+s]
        v["Sx"]=model(features(t)+features(s))
        v["C"]=model(sum((features(k) for k in axes if k!=s),[]))
        yield v
def compare(g):
    g=g.sort_values("day").reset_index(drop=True)
    sep=nonoverlap(g.assign(origin=g.day,end=g.mature+day))
    y=g.day.dt.year;end=g.mature.dt.year
    least=min(g.news.gt(0).sum(),g.news.lt(0).sum())
    ok=len(g)>=60 and y.nunique()>=5 and sep.sum()>=20 and least>=12
    info=dict(n=len(g),labels=g.month.nunique(),independent=sep.sum(),years=y.nunique(),least=least,support=ok)
    i,j=np.where(g.mature.values[:,None]<g.day.values[None,:])
    for power,label in [(1,"mae"),(2,"mse")]:
        loss=g[["U","zero","carry","S","C","Sx","Cx"]].sub(g.truth,axis=0).abs()**power
        mean=loss.mean()
        pooled=loss.groupby(g.month).mean().mean()
        info.update({label+"_"+k:v for k,v in mean.items()})
        for k in ["S","C"]:
            delta=(loss[k]-loss[k+"x"]).to_numpy()
            peak=np.argmax(delta[i]+delta[j])
            def skill(mask):
                den=loss.loc[mask,k].sum()
                return delta[mask].sum()/den if den else np.nan
            vals=dict(full=skill(y.notna()),equal=1-pooled[k+"x"]/pooled[k],sep=skill(sep),
               trim=skill(~np.isin(np.arange(len(g)),[i[peak],j[peak]])),year=min(skill((y>t)|(end<t)) for t in range(y.min(),end.max()+1)),
               covid=skill((y>2021)|(end<2020)),energy=skill((y>2023)|(end<2022)))
            ok &= mean[k+"x"]<mean.iloc[:3].min() and (power==1 or vals["full"]>=.01) and all(v>0 for v in vals.values())
            info.update({label+"_"+k+"_"+key:q for key,q in vals.items()})
    return dict(**info,pass_screen=bool(ok))
def run():
    for n in range(1689,1694):Path("r"+str(n)).mkdir(exist_ok=True)
    x=base()
    a=pd.concat([v for k in axes for h in (1,3,6,12) for v in forecast(x,k,h)],ignore_index=True)
    store(a,"r1691/forecasts.csv.gz")
    assert a.groupby(["day","target","h"]).Cx.nunique().eq(1).all()
    cols=["source","target","h"]
    d=pd.DataFrame([dict(zip(cols,key),**compare(g)) for key,g in a.groupby(cols)])
    d["best"]=1-d.mse_Cx/d[["mse_U","mse_zero","mse_carry"]].min(axis=1)
    out(d,"r1692/metrics.csv")
    v=d.rename(columns={"target":"asset","mse_C_full":"skill","mse_S_full":"simple"}).copy()
    v["id"]="EA-QUANTITY-"+v.source+"-"+v.asset+"-"+v.h.astype(str)
    v["outcome"]=np.select([~v.support,v.pass_screen],["BLOCKED","EXPLORATORY"],default="REJECTED")
    out(v[["id","asset","source","h","n","labels","independent","skill","simple","best","pass_screen","outcome"]],"r1693/scores.csv")
    print(v.outcome.value_counts(),len(a))
    print(v.nlargest(6,"skill")[["source","asset","h","n","independent","skill","simple","best","mae_C_full","mse_C_trim"]].round(4).to_string(index=False))
if __name__=="__main__":run()
