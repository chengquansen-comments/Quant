"""EA-FLASH-INNOVATION 1.0. Hold market state fixed; distinguish model error and the raw headline change."""
from flash1797 import pd,np,Path,out,keys,cache,store,hashlib
from predict956 import nonoverlap
def fit(g):
    a=g.sort_values("origin")
    assert a.mature.is_monotonic_increasing and a.origin.is_unique
    n=np.searchsorted(a.mature.values,a["first"].values,side="left")
    use=np.flatnonzero(n>=24)
    if not len(use):return []
    outcomes=["change","risk"] if a.h.iloc[0]>=5 else ["change"]
    p=a[["r21","v21","expected","r5","v5","r63","v63","arrival","previous","days","error","raw"]].to_numpy(float)
    cols=[[0,1,2],list(range(10)),[0,1,2,10],list(range(11)),[0,1],[0,1,11],list(range(10))+[11]]
    y=a[outcomes].to_numpy()
    assert np.isfinite(p).all() and np.isfinite(y).all()
    v=a.iloc[use][keys+["month","day","first","origin","mature","end","expected","raw","error"]].copy()
    v["last"]=a.mature.iloc[n[use]-1].array;v["n_train"]=n[use]
    assert (v["last"]<v["first"]).all()
    preds=[]
    for i in use:
        j=n[i];m=p[:j].mean(axis=0);sd=p[:j].std(axis=0);sd[sd<1e-12]=1
        z=(p[:j]-m)/sd;t=(p[i]-m)/sd
        gram=z.T@z+4*np.eye(len(m))
        mu=y[:j].mean(axis=0);rhs=z.T@(y[:j]-mu)
        estimates=[mu+t[c]@np.linalg.solve(gram[np.ix_(c,c)],rhs[c]) for c in cols]
        preds.append([y[i],mu,np.array([0.,p[i,1]])[:len(mu)]]+estimates)
    forecasts=np.array(preds)
    items=[]
    for j,k in enumerate(outcomes):
        h=v.copy();h["measure"]=k
        h[["truth","U","hold","S","C","Sx","Cx","price","raw_change","equivalent"]]=forecasts[:,:,j]
        items.append(h)
    return items
def judge(g):
    a=g.sort_values("first").reset_index(drop=True)
    sep=nonoverlap(a.assign(origin=a["first"],end=a.mature+pd.Timedelta(seconds=1)))
    i,j=np.where(a.mature.values[:,None]<a["first"].values[None,:])
    least=min(a.error.gt(0).sum(),a.error.lt(0).sum())
    year=a.day.dt.year.to_numpy();end=a.mature.dt.year.to_numpy()
    ok=len(a)>=60 and len(set(year))>=5 and least>=15 and sep.sum()>=20
    info=dict(n=len(a),years=len(set(year)),independent=sep.sum(),shared=a.shared.sum(),least=least,support=ok)
    names=["S","C","Sx","Cx","hold","U","price","raw_change","equivalent"]
    d=np.abs(a[names].to_numpy()-a.truth.to_numpy()[:,None])
    for power,label in [(2,"mse"),(1,"mae")]:
        loss=d**power;mean=loss.mean(axis=0)
        info.update({label+"_"+k:t for k,t in zip(names,mean)})
        for col in range(2):
            diff=loss[:,col]-loss[:,col+2]
            def gain(mask):
                den=loss[mask,col].sum()
                return diff[mask].sum()/den if den>0 else np.nan
            trim=np.nan
            if len(i):
                best=np.argmax(diff[i]+diff[j])
                trim=gain(~np.isin(np.arange(len(a)),[i[best],j[best]]))
            values=dict(full=gain(year>0),trim=trim,sep=gain(sep),common=gain(a.shared.to_numpy()),
               single=min(gain((end<yr)|(year>yr)) for yr in range(year.min(),end.max()+1)),
               pandemic=gain((end<2020)|(year>2021)),energy=gain((end<2022)|(year>2023)))
            info.update({label+"_"+names[col]+"_"+k:t for k,t in values.items()})
            ok &= mean[col+2]<min(mean[4:6]) and (power==1 or values["full"]>=.01) and all(q>0 for q in values.values())
    return dict(**info,pass_screen=bool(ok))
def run():
    for n in range(1798,1802):Path("r"+str(n)).mkdir(exist_ok=True)
    a=pd.read_csv(cache/"labels.csv.gz")
    a.day=pd.to_datetime(a.day)
    for k in ["first","origin","end","mature"]:a[k]=pd.to_datetime(a[k],format="mixed",utc=True)
    z=pd.concat([x for _,g in a.groupby(keys) for x in fit(g)],ignore_index=True)
    z["shared"]=z.groupby(["version","asset","regime","delay","measure","month"]).h.transform("size").eq(np.where(z.measure=="risk",5,6))
    store(z,cache/"forecasts.csv.gz")
    out(pd.DataFrame([dict(file=k,n=len(v),sha256=hashlib.sha256((cache/k).read_bytes()).hexdigest())
        for k,v in [("labels.csv.gz",a),("forecasts.csv.gz",z)]]),"r1798/check.csv")
    fields=keys+["measure"]
    d=pd.DataFrame([dict(zip(fields,k),**judge(g)) for k,g in z.groupby(fields)])
    out(d,"r1799/metrics.csv")
    v=d.query("delay==0").copy()
    v["flat"]=1-v.mse_Cx/v.mse_hold;v["history"]=1-v.mse_Cx/v.mse_U
    v["repricing"]=1-v.mse_Cx/v.mse_equivalent
    out(v[fields+["n","independent","least","mse_S_full","mse_C_full","mse_C_trim","mae_C_full","flat","history","repricing"]],"r1800/terms.csv")
    rows=[]
    for (k,r,t,h),g in d.groupby(["asset","regime","measure","h"]):
        assert len(g)==4
        b=g.query("delay==0 & version=='late'").iloc[0]
        rows.append(dict(id=f"EA-INNOV-{k}-{r}-{t}-{h}",asset=k,regime=r,measure=t,h=h,n=b.n,independent=b.independent,skill=b.mse_C_full,
           simple=b.mse_S_full,passed=g.pass_screen.sum(),pass_screen=g.pass_screen.all(),
           outcome="BLOCKED" if not g.support.all() else "EXPLORATORY" if g.pass_screen.all() else "REJECTED"))
    s=pd.DataFrame(rows)
    out(s,"r1801/scores.csv")
    print(s.outcome.value_counts(),s.passed.sum(),len(z))
    print(v.query("support and mse_C_full>=.01 and mse_S_full>=.01 and mae_C_full>0 and mae_S_full>0")[["version","asset","measure","h","mse_C_full","mse_S_full","flat","history","repricing"]].round(3).head(10).to_string(index=False))
if __name__=="__main__":run()
