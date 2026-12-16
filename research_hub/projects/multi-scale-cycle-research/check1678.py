"""EA-NEWS-ASSETS 1.0. Retain each source and schedule even when histories are too sparse."""
from post1675 import pd,np,out,keys,Path,cache
from predict956 import nonoverlap
def score(g):
    g=g.sort_values("release").reset_index(drop=True)
    sep=nonoverlap(g.assign(origin=g.release,end=g.mature+pd.Timedelta(seconds=1)))
    a=g.release.dt.year.to_numpy();b=g.mature.dt.year.to_numpy()
    sign=np.sign(g.news.round(9))
    least=min((sign>0).sum(),(sign<0).sum())
    runs=min(((sign==s)&(sign.shift()!=s)).sum() for s in (1,-1))
    ok=len(g)>=60 and len(set(a))>=5 and sep.sum()>=20 and least>=12 and runs>=6 and g.shared.any()
    info=dict(n=len(g),years=len(set(a)),independent=sep.sum(),least=least,runs=runs,shared=g.shared.sum(),support=ok)
    i,j=np.where(g.mature.values[:,None]<g.release.values[None,:])
    names=["S","C","Sx","Cx","U","hold"]
    error=np.abs(g[names].to_numpy()-g.truth.to_numpy()[:,None])
    for p,label in [(2,"mse"),(1,"mae")]:
        loss=error**p
        mean=loss.mean(axis=0)
        info.update({label+"_"+name:v for name,v in zip(names,mean)})
        for k in (0,1):
            diff=loss[:,k]-loss[:,k+2]
            def gain(mask):
                den=loss[mask,k].sum()
                return diff[mask].sum()/den if den>1.e-15 else np.nan
            trim=np.nan
            if len(i):
                pick=np.argmax(diff[i]+diff[j])
                trim=gain(~np.isin(np.arange(len(g)),[i[pick],j[pick]]))
            vals=dict(full=gain(np.ones(len(g),bool)),trim=trim,split=gain(sep),shared=gain(g.shared.to_numpy()),
                annual=min(gain((a>y)|(b<y)) for y in range(a.min(),b.max()+1)),
                pandemic=gain((b<2020)|(a>2021)),energy=gain((b<2022)|(a>2023)))
            ok &= mean[k+2]<min(mean[4:]) and (p==1 or vals["full"]>=.01) and all(t>0 for t in vals.values())
            info.update({label+"_"+names[k]+"_"+name:v for name,v in vals.items()})
    return dict(**info,pass_screen=bool(ok))
def run():
    for n in range(1676,1679):Path("r"+str(n)).mkdir(exist_ok=True)
    a=pd.read_csv(cache/"predictions.csv.gz")
    for k in ["origin","end","mature","release"]:a[k]=pd.to_datetime(a[k],utc=True,format="mixed")
    cols=keys+["measure"]
    d=pd.DataFrame([dict(zip(cols,k),**score(g)) for k,g in a.groupby(cols)])
    out(d,"r1676/metrics.csv")
    ref=d.query("schedule=='first'").copy()
    ref["flat"]=1-ref.mse_Cx/ref.mse_hold
    ref["average"]=1-ref.mse_Cx/ref.mse_U
    out(ref[cols+["n","independent","shared","least","runs","mse_C_full","mse_C_shared","mae_C_full","mse_S_full","flat","average"]],"r1677/primary.csv")
    missing=[]
    for s in "IPMC":
        for k in a.asset.unique():
            horizons=[1,7,30,90,180,365] if k.startswith(("BTC","ETH","ALT")) else [1,5,21,63,126,252]
            for u in (["two","three"] if k in ("ALT","BTC_ALT") else ["all"]):
                v=ref[(ref.asset==k)&(ref.regime==u)&(ref.source==s)]
                for h in horizons:
                    if h not in set(v.h):missing.append(dict(source=s,asset=k,regime=u,h=h))
    out(pd.DataFrame(missing),"r1677/no_forecast.csv")
    rows=[]
    for (s,k,t,h,r),g in d.groupby(["source","asset","measure","h","regime"]):
        assert len(g)==3
        v=g[g.schedule=="first"].iloc[0]
        rows.append(dict(id=f"EA-ASSET-{s}-{k}-{r}-{t}-{h}",asset=k,source=s,regime=r,measure=t,h=h,n=v.n,independent=v.independent,
                       skill=v.mse_C_full,simple=v.mse_S_full,passes=g.pass_screen.sum(),pass_screen=g.pass_screen.all(),
                       outcome="BLOCKED" if not g.support.all() else "EXPLORATORY" if g.pass_screen.all() else "REJECTED"))
    x=pd.DataFrame(rows)
    out(x,"r1678/scores.csv")
    print(x.groupby(["source","outcome"]).size(),x.passes.sum(),len(missing))
    print(ref[ref.support].nlargest(5,"mse_C_full")[["asset","source","measure","h","n","independent","mse_S_full","mse_C_full","mae_C_full","flat","average"]].round(4).to_string(index=False))
if __name__=="__main__":run()
