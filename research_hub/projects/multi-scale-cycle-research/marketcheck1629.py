"""BRENT-POST 1.0. Check both baselines, price clocks, independent deletions and horizon-common vintages."""
from marketfit1626 import groups,pd,np,out,Path,cache
from predict956 import nonoverlap
def evaluate(g):
    z=g.sort_values("release").reset_index(drop=True)
    sep=nonoverlap(z.assign(origin=z.release,end=z.mature))
    years=z.release.dt.year;end=z.mature.dt.year
    sign=np.sign(z.impulse)
    least=min((sign>0).sum(),(sign<0).sum())
    runs=min(((sign==s)&(sign.shift()!=s)).sum() for s in [1,-1])
    support=len(z)>=80 and years.nunique()>=5 and sep.sum()>=20 and least>=20 and runs>=8 and z.shared.any()
    info=dict(n=len(z),least=least,min_runs=runs,independent=sep.sum(),years=years.nunique(),shared=z.shared.sum(),support=support)
    v=["S","C","Sx","Cx","hold","U"]
    losses=z[v].sub(z.truth,axis=0).abs().to_numpy()
    ok=True
    i,j=np.where(z.mature.values[:,None]<z.release.values[None,:])
    for p,name in [(2,"mse"),(1,"mae")]:
        loss=losses**p
        means=loss.mean(axis=0)
        info.update({name+"_"+lab:value for lab,value in zip(v,means)})
        for col in (0,1):
            diff=loss[:,col]-loss[:,col+2]
            def gain(mask):
                den=loss[mask,col].sum()
                return diff[mask].sum()/den if den>1.e-15 else np.nan
            trim=np.nan
            if len(i):
                pick=np.argmax(diff[i]+diff[j])
                trim=gain(~np.isin(np.arange(len(z)),[i[pick],j[pick]]))
            yr=years.to_numpy();last=end.to_numpy()
            vals=dict(full=gain(np.ones(len(z),bool)),trim=trim,shared=gain(z.shared.to_numpy()),split=gain(sep),
                      clean=gain((last<2020)|(yr>2021)),omit=min(gain((last<t)|(yr>t)) for t in np.unique(yr)))
            ok &= (p==1 or vals["full"]>=.01) and all(val>0 for val in vals.values()) and means[col+2]<min(means[4:])
            info.update({name+"_"+v[col]+"_"+k:q for k,q in vals.items()})
    return dict(**info,pass_screen=bool(ok and support),positive=bool(ok))
def run():
    for n in range(1627,1630):Path("r"+str(n)).mkdir(exist_ok=True)
    z=pd.read_csv(cache/"forecasts.csv.gz")
    for k in ["release","origin","end","mature"]:z[k]=pd.to_datetime(z[k],utc=True,format="mixed")
    fields=groups+["measure"]
    d=pd.DataFrame([dict(zip(fields,k),**evaluate(g)) for k,g in z.groupby(fields)])
    out(d,"r1627/metrics.csv")
    main=d.query("age==0 & delay==0").copy()
    main["flat"]=1-main.mse_Cx/main.mse_hold
    main["mean"]=1-main.mse_Cx/main.mse_U
    out(main[["asset","regime","h","measure","n","independent","mse_S_full","mse_C_full","mae_C_full","flat","mean","mse_C_split","mse_C_shared"]],"r1628/primary.csv")
    scores=[]
    for (k,reg,h,t),g in d.groupby(["asset","regime","h","measure"]):
        r=g.query("age==0 & delay==0").iloc[0]
        support=g.support.all() and len(g)==4
        passed=support and g.pass_screen.all()
        scores.append(dict(id=f"BRENT-X-{k}-{reg}-{h}-{t}",asset=k,regime=reg,h=h,measure=t,n=r.n,independent=r.independent,
            skill=r.mse_C_full,simple=r.mse_S_full,passes=g.pass_screen.sum(),pass_screen=passed,
            outcome="BLOCKED" if not support else "EXPLORATORY" if passed else "REJECTED"))
    s=pd.DataFrame(scores)
    out(s,"r1629/scores.csv")
    print(s.outcome.value_counts(),s.passes.sum(),len(d))
    print(main.nlargest(5,"mse_C_full")[["asset","h","measure","n","independent","mse_C_full","flat","mean"]].round(4).to_string(index=False))
if __name__=="__main__":run()
