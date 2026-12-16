"""CREDIT-SIGN-ASYMMETRY 1.0. Version reliability only, not later credit tightening."""
from turn422 import pd,np,out,ridge
from predict956 import nonoverlap
from math import erf,sqrt
from reprice1293 import store
def load():
    v=pd.read_csv("r1352/fixed.csv",parse_dates=["origin","later"]).query("axis=='credit' & common & lag in [4,13,26]")
    g=pd.read_csv("r1375/warnings.csv",parse_dates=["origin"])
    q=pd.read_csv("r1346/precision.csv",parse_dates=["day"]).query("axis=='credit'").rename(columns={"day":"origin"})
    x=pd.read_csv("r1334/inputs.csv",parse_dates=["version"]).rename(columns={"version":"origin"})
    z=v.merge(q[["origin","w","grid"]],on=["origin","w"],validate="many_to_one").merge(
         x[["origin","credit","credit1","credit4","credit13","risk","risk4","risk13"]],on="origin",validate="many_to_one")
    z=z.merge(g[["origin","w","initial","sign"]],on=["origin","w"],how="left",validate="many_to_one")
    z["warn"]=z.sign.notna()
    z["magnitude"]=z["first"].abs()
    z["kept"]=(z["first"]*z.restated)>0
    z["y"]=z.restated.gt(0).astype(int)
    return z
def describe(a):
    rows=[];parts=[]
    for (w,l),g in a.groupby(["w","lag"]):
        x=g[g.warn]
        for name,d in [("all",x),("initial",x[x.initial.eq(True)]),("clean",x[(x.origin.dt.year>2021)|(x.later.dt.year<2020)])]:
            for sign,z in d.groupby("sign"):
                rows.append(dict(w=w,lag=l,sample=name,sign=sign,n=len(z),years=z.origin.dt.year.nunique(),kept=z.kept.sum(),
                     zero=z.restated.eq(0).sum(),small=z.magnitude.le(z.grid+1e-10).sum(),median=z.magnitude.median(),
                     level=z.credit.median(),revision=z.revision.mean(),middle=z.revision.median(),actual=z.kept.mean()))
            p=d[d.sign==1];m=d[d.sign==-1]
            obs=p.kept.mean()-m.kept.mean()
            for label,pool in [("full",g),("warnings",d)]:
                r=pool.revision.to_numpy()
                def keep(items,sgn):
                    return (items.magnitude.to_numpy()[:,None]+sgn*r>1e-10).mean()
                pp=keep(p,1);pm=keep(p,-1);mp=keep(m,1);mm=keep(m,-1)
                magnitude=.5*((pp-mp)+(pm-mm))
                skew=.5*((pp-pm)+(mp-mm))
                assert abs(pp-mm-magnitude-skew)<1e-10
                parts.append(dict(w=w,lag=l,sample=name,pool=label,n=len(d),reference=len(r),pp=pp,pm=pm,mp=mp,mm=mm,
                          observed=obs,composition=magnitude,distribution=skew,residual=obs-magnitude-skew))
    out(pd.DataFrame(rows),"r1380/groups.csv")
    out(pd.DataFrame(parts),"r1381/components.csv")
def predict(a,w):
    g=a.sort_values("origin")
    assert g.later.is_monotonic_increasing
    n=np.searchsorted(g.later.values,g.origin.values,side="left")
    ix=np.flatnonzero(n>=104)
    z=g.iloc[ix][["w","origin","later","first","warn","sign","initial","restated","revision","kept","y"]].copy()
    z["n_train"]=n[ix]
    z["last"]=g.later.iloc[n[ix]-1].values
    assert (z["last"]<z.origin).all()
    z["separate"]=nonoverlap(z.assign(end=z.later+pd.Timedelta(days=1)))
    z["half"]=.5;z["A"]=z["first"].gt(0).astype(int)
    y=g.y.to_numpy();r=g.revision.to_numpy();known=g["first"].to_numpy()
    z["H"]=[y[:n[i]].mean() for i in ix]
    z["E"]=[(known[i]+r[:n[i]]>1.e-10).mean() for i in ix]
    z["negative"]=[(known[i]+r[:n[i]]<-1.e-10).mean() for i in ix]
    z["recent"]=[(known[i]+r[n[i]-104:n[i]]>1.e-10).mean() for i in ix]
    z["G"]=[.5*(1+erf((known[i]+r[:n[i]].mean())/(r[:n[i]].std()*sqrt(2)))) for i in ix]
    s=["first","credit"];c=s+["credit"+str(17-w),"credit1","risk"+str(w),"risk","grid"]
    for key,cols in [("S",s),("C",c)]:
        x=g[cols].to_numpy()
        z[key]=[np.clip(ridge(x[:n[i]],y[:n[i]],x[i]),0,1) for i in ix]
    return z
def evaluate(z):
    fields=["A","H","half","G","S","C","recent"]
    loss=z[fields+["E"]].sub(z.y,axis=0).pow(2)
    o=z.origin.dt.year;m=z.later.dt.year
    enough=len(z)>=156 and z.separate.sum()>=20 and o.nunique()>=6 and min(z.y.sum(),len(z)-z.y.sum())>=25
    i,j=np.where(z.later.values[:,None]<z.origin.values[None,:])
    for k in fields:
        x=(loss[k]-loss.E).to_numpy()
        t=np.argmax(x[i]+x[j])
        mask=~np.isin(np.arange(len(z)),[i[t],j[t]])
        def gain(b):
            den=loss.loc[b,k].sum()
            return x[b].sum()/den if den else np.nan
        checks=dict(gain=gain(o.notna()),trim=gain(mask),omit=min(gain((o>u)|(m<u)) for u in range(o.min(),m.max()+1)),
              clean=gain((o>2021)|(m<2020)),recent=gain(o>=2022),independent_gain=gain(z.separate))
        ok=all(u>0 for u in checks.values()) and (k not in ["S","C","G"] or checks["gain"]>=.01)
        yield dict(ref=k,n=len(z),independent=z.separate.sum(),events=z.y.sum(),start=z.origin.min(),last=z.origin.max(),
             E=loss.E.mean(),base=loss[k].mean(),**checks,support=enough,win=ok)
def run():
    a=load();describe(a)
    metrics=[];paths=[]
    for w,g in a[a.lag==26].groupby("w"):
        for sample,d in [("all",g),("since2018",g[g.origin.dt.year>=2018])]:
            v=predict(d,w)
            paths.append(v.assign(sample=sample))
            metrics.extend(dict(w=w,sample=sample,**r) for r in evaluate(v))
    p=pd.concat(paths,ignore_index=True)
    store(p,"r1382/paths.csv.gz")
    s=pd.DataFrame(metrics)
    out(s,"r1383/metrics.csv")
    d=p[p.warn].copy()
    d["probability"]=np.where(d.sign.gt(0),d.E,d.negative)
    d["error"]=(d.probability-d.kept.astype(float))**2
    out(d,"r1384/warnings.csv")
    out(d.groupby(["w","sample","sign"]).agg(n=("kept","size"),observed=("kept","mean"),estimated=("probability","mean"),
          brier=("error","mean"),retained=("kept","sum")).reset_index(),"r1384/groups.csv")
    rows=[]
    for w,v in s.groupby("w"):
        q=v[(v["sample"]=="all")&(v.ref=="C")].iloc[0]
        ok=v.support.all() and v.win.all()
        rows.append(dict(id=f"CREDIT-SIGN-{w}",asset="NFCICREDIT",w=w,n=q.n,skill=q.gain,independent=q.independent,
               smallest=v.independent.min(),passes=v.win.sum(),pass_screen=ok,
               outcome="BLOCKED" if not v.support.all() else "EXPLORATORY" if ok else "REJECTED"))
    out(pd.DataFrame(rows),"r1385/scores.csv")
if __name__=="__main__":run()
