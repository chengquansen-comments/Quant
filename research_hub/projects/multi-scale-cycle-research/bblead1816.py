"""US-BEIGE-GROWTH 1.0. A three-month outcome ending next month includes two non-future months."""
from macro1055 import pd,np,out,Path,history
from lead1357 import macro,store
from predict956 import nonoverlap
from turn422 import ridge
day=pd.Timedelta(days=1)
def build():
    v=history("ipt")
    d=pd.read_csv("r1808/information.csv",parse_dates=["origin"])
    a=macro();g=a[a.axis=="I"].set_index("unit")
    state={k:z[z.valid&z.initialized].sort_values("day") for k,z in a.groupby("axis")}
    rows=[];decomp=[];states=[]
    for r in d.itertuples():
        t=r.origin;q=t.to_period("M")
        inputs={}
        for k,x in state.items():
            cap=q.start_time-day if k in ["I","P"] else t
            z=x[x.day<=cap]
            if not len(z):continue
            step=z.iloc[-1]
            if not a[(a.axis==k)&(a.day>step.day)&(a.day<=cap)].empty:continue
            inputs.update({k:step.value,k+"_phase":step.phase,k+"_day":step.day,k+"_wait":(t-step.day).days})
        meta=dict(origin=t,code=r.code,mode=r.mode,signal=r.balance_activity,**inputs)
        states.append(meta)
        if "I" not in inputs or pd.isna(r.balance_activity):continue
        for k,h,length in [("now",0,1),("ending",1,3)]+[("future",j,j) for j in (1,3,6,12)]:
            u=q+h
            if str(u) not in g.index or u+1 not in v.columns:continue
            record=g.loc[str(u)]
            if not record.valid or record.day<=t:continue
            checks=g.reindex(pd.period_range(q,u,freq="M").astype(str))
            if not checks.valid.eq(True).all():continue
            y=v[u+1].reindex(pd.period_range(u-length,u,freq="M"))
            if y.isna().any():continue
            truth=y.iloc[-1]-y.iloc[0]
            start=(u-length+1).start_time
            if k=="future":assert start>t
            if k=="ending":
                assert abs(record.value-truth)<1.e-7
                decomp.append(dict(**meta,prior=y.iloc[1]-y.iloc[0],current=y.iloc[2]-y.iloc[1],
                    future=y.iloc[3]-y.iloc[2],trailing=truth,current_and_prior=y.iloc[2]-y.iloc[0]))
            rows.append(dict(**meta,kind=k,h=h,start=start,month=str(u),issued=record.day,mature=(u+2).start_time,
                truth=truth,carry=inputs["I"]*length/3,zero=0.))
    z=pd.DataFrame(decomp)
    out(z[["origin","mode","signal","prior","current","future","trailing","current_and_prior"]],"r1811/parts.csv")
    out(z.groupby("mode").apply(lambda g:g[["signal","prior","current","future","trailing","current_and_prior"]].rank().corr().signal,include_groups=False).reset_index(),"r1811/rho.csv")
    out(pd.DataFrame(states),"r1812/prior.csv")
    x=pd.DataFrame(rows)
    store(x,"r1813/targets.csv.gz")
    return x
def estimate(g):
    a=g.dropna(subset=list("IPMC")).sort_values("origin")
    assert a.mature.is_monotonic_increasing
    n=np.searchsorted(a.mature.values,a.origin.values,side="left")
    ix=np.flatnonzero(n>=36)
    y=a.truth.to_numpy()
    v=a.iloc[ix].copy()
    v["latest"]=a.mature.iloc[n[ix]-1].array;v["n_train"]=n[ix]
    assert (v.latest<v.origin).all()
    v["U"]=[y[:n[i]].mean() for i in ix]
    s=["I","I_phase","I_wait"]
    c=s+["P","M","M_phase","C","C_wait"]
    for k,f in [("S",s),("C_model",c),("Sx",s+["signal"]),("Cx",c+["signal"])]:
        x=a[f].to_numpy(float)
        assert np.isfinite(x).all()
        v[k]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix]
    return v
def assess(g):
    g=g.reset_index(drop=True)
    sep=nonoverlap(g.assign(end=g.mature+day))
    y=g.origin.dt.year;end=g.mature.dt.year
    least=min(g.signal.gt(0).sum(),g.signal.lt(0).sum())
    enough=len(g)>=80 and sep.sum()>=20 and y.nunique()>=10 and least>=12
    info=dict(n=len(g),first=g.origin.min(),last=g.origin.max(),least=least,independent=sep.sum(),support=enough)
    i,j=np.where(g.mature.values[:,None]<g.origin.values[None,:])
    ok=enough
    for p,label in [(1,"mae"),(2,"mse")]:
        loss=g[["zero","U","carry","S","C_model","Sx","Cx"]].sub(g.truth,axis=0).abs()**p
        avg=loss.mean()
        info.update({label+"_"+k:v for k,v in avg.items()})
        for k,b in [("S","S"),("C","C_model")]:
            delta=(loss[b]-loss[k+"x"]).to_numpy()
            peak=np.argmax(delta[i]+delta[j])
            def gain(mask):return delta[mask].sum()/loss.loc[mask,b].sum()
            checks=dict(full=gain(y.notna()),sep=gain(sep),trim=gain(~np.isin(np.arange(len(g)),[i[peak],j[peak]])),
                    delete=min(gain((end<t)|(y>t)) for t in y.unique()),late=gain(y>=2017),
                    recession=gain((end<2008)|(y>2009)),covid=gain((end<2020)|(y>2021)))
            info.update({label+"_"+k+"_"+u:w for u,w in checks.items()})
            ok &= (p==1 or checks["full"]>=.01) and min(checks.values())>0 and avg[k+"x"]<avg.iloc[:3].min()
    return dict(**info,pass_screen=bool(ok))
def run():
    for n in range(1811,1817):Path("r"+str(n)).mkdir(exist_ok=True)
    x=build();keys=["kind","h","mode"]
    a=pd.concat([estimate(g) for _,g in x.groupby(keys)],ignore_index=True)
    store(a,"r1814/forecasts.csv.gz")
    d=pd.DataFrame([dict(zip(keys,k),**assess(g)) for k,g in a.groupby(keys)])
    d["best"]=1-d.mse_Cx/d[["mse_zero","mse_U","mse_carry"]].min(axis=1)
    out(d,"r1815/metrics.csv")
    rows=[]
    for h,v in d[d.kind=="future"].groupby("h"):
        r=v[v["mode"]=="national"].iloc[0]
        rows.append(dict(id="BEIGE-IP-"+str(h),asset="INDPRO",h=h,n=r.n,independent=r.independent,skill=r.mse_C_full,
            simple=r.mse_S_full,best=r.best,pass_screen=v.pass_screen.all(),outcome="BLOCKED" if not v.support.all() else "EXPLORATORY" if v.pass_screen.all() else "REJECTED"))
    out(pd.DataFrame(rows),"r1816/scores.csv")
    print(d[["kind","h","mode","n","least","independent","mse_S_full","mse_C_full","mae_C_full","best","pass_screen"]].round(3).to_string(index=False))
if __name__=="__main__":run()
