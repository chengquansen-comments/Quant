"""HICP-BEFORE-FLASH 1.0. No hindsight use of the previous month's still-unreleased final."""
from before1725 import np,pd,Path,out,read,hashlib,forecast_cols,day,keys
from predict956 import nonoverlap
def score(g):
    g=g.sort_values("origin").reset_index(drop=True)
    sep=nonoverlap(g.assign(end=g.mature+day))
    i,j=np.where(g.mature.values[:,None]<g.origin.values[None,:])
    least=min(g.change.gt(0).sum(),g.change.lt(0).sum())
    ok=len(g)>=100 and g.year.nunique()>=8 and sep.sum()>=40 and least>=25
    result=dict(n=len(g),months=g.target.nunique(),independent=sep.sum(),least=least,support=ok)
    for power,label in [(2,"mse"),(1,"mae")]:
        loss=g[forecast_cols].sub(g.truth,axis=0).abs()**power
        mean=loss.mean()
        result.update({label+"_"+k:v for k,v in mean.items()})
        for k in ["S","C"]:
            delta=(loss[k]-loss[k+"x"]).to_numpy()
            idx=np.argmax(delta[i]+delta[j])
            def gain(mask):return delta[mask].sum()/loss.loc[mask,k].sum()
            stats=dict(full=gain(g.year.notna()),trim=gain(~np.isin(np.arange(len(g)),[i[idx],j[idx]])),sep=gain(sep),
                   omit=min(gain(g.year!=t) for t in g.year.unique()),covid=gain(~g.year.between(2020,2021)),
                   energy=gain(~g.year.between(2022,2023)))
            ok &= mean[k+"x"]<mean.iloc[:3].min() and (power==1 or stats["full"]>=.01) and min(stats.values())>0
            result.update({label+"_"+k+"_"+name:t for name,t in stats.items()})
    return dict(**result,pass_screen=bool(ok))
def run():
    for n in range(1726,1730):Path("r"+str(n)).mkdir(exist_ok=True)
    lock=read("r1725/lock.json")
    assert lock["sha256_lf"]==hashlib.sha256(Path("r1725/frozen.csv").read_text(encoding="utf-8-sig").encode()).hexdigest()
    a=pd.read_csv("r1724/history.csv.gz",parse_dates=["origin","release","mature","last","economic_start"])
    assert a.target.max()=="2026-11" and (a["last"]<a.origin).all() and (a.origin<a.mature).all()
    rows=[]
    for k,g in a.groupby(keys):rows.append(dict(zip(keys,k),**score(g)))
    z=pd.DataFrame(rows)
    out(z,"r1726/models.csv")
    s=a[a.groupby("target").cut.transform("size")==8].copy()
    s["lead"]=(s.mature-s.origin).dt.days
    rows=[]
    for k,g in s.groupby(keys):
        metrics=dict(zip(keys,k),n=len(g),fast=g.pending.sum(),median=g.lead.median(),minimum=g.lead.min(),maximum=g.lead.max(),
                     known_oil=(g.origin-pd.to_datetime(g.oil_day)).dt.days.median())
        for name in forecast_cols:
            e=g[name]-g.truth
            metrics["mae_"+name]=e.abs().mean()
            metrics["mse_"+name]=(e*e).mean()
        rows.append(metrics)
    out(pd.DataFrame(rows),"r1727/common.csv")
    p=pd.read_csv("r1642/main.csv").rename(columns={"period":"target"})
    # The three-month comparison level was already known. The previous-month warning may not be.
    f=pd.read_csv("r1639/all.csv").set_index("period")
    alerts=[]
    for r in a[a.target.isin(p.target)].itertuples():
        t=pd.Period(r.target,freq="M")
        prev=f.loc[str(t-1)]
        assert pd.Timestamp(f.loc[str(t-3),"FIN_day"])<=r.origin
        row=p[p.target==r.target].iloc[0]
        usable=pd.Timestamp(prev.FIN_day)<=r.origin
        for k in ["zero","Sx","C","Cx"]:
            fc=r.latest+getattr(r,k)
            flag=int(row.warning==1 and (fc-f.loc[str(t-3),"FIN"])*row.prior<-1.e-9) if usable else np.nan
            alerts.append(dict(target=r.target,cut=r.cut,wait=r.wait,model=k,eligible=usable,matched_direction=(fc-r.latest)*r.truth>0,
                 nonzero=abs(r.truth)>1e-9,alert=flag,actual=row.quick if usable else np.nan))
    u=pd.DataFrame(alerts)
    u["tp"]=u.alert.eq(1)&u.actual.eq(1)
    u["fp"]=u.alert.eq(1)&u.actual.eq(0)
    u["fn"]=u.alert.eq(0)&u.actual.eq(1)
    out(u.groupby(keys+["model"]).agg(n=("target","size"),nonzero=("nonzero","sum"),same=("matched_direction","sum"),
        eligible=("eligible","sum"),alerts=("alert","sum"),hits=("tp","sum"),false=("fp","sum"),misses=("fn","sum")).reset_index(),"r1728/directions.csv")
    scores=[]
    for cut,g in z.groupby("cut"):
        assert len(g)==2
        r=g[g.wait==0].iloc[0]
        scores.append(dict(id=f"HICP-PRE-FLASH-{cut}",asset="HICP",cut=cut,n=r.n,independent=r.independent,skill=r.mse_C_full,
            simple=r.mse_S_full,pass_screen=g.pass_screen.all(),outcome="BLOCKED" if not g.support.all() else "EXPLORATORY" if g.pass_screen.all() else "REJECTED"))
    out(pd.DataFrame(scores),"r1729/scores.csv")
    print(z[["cut","wait","n","independent","mse_S_full","mse_C_full","mae_S_full","mae_C_full","mse_C_trim","mse_Cx","mse_zero","pass_screen"]].round(4).to_string(index=False))
if __name__=="__main__":run()
