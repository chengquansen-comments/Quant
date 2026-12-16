"""REAL-POLICY-TRANSMISSION 1.0. Real and compensation coordinates span the same OLS model conditional on nominal."""
from distinct1302 import score
from turn422 import ridge,pd,np,out
from predict956 import nonoverlap
from reprice1293 import store
blocks={"real":["DFII5","DFII10"],"comp":["P5","P10"]}
price=["DGS5","DGS10"]
keys=["target","h","offset"]
def load():
    meetings=pd.read_csv("r1456/meetings.csv",parse_dates=["meeting","before","after"])
    meetings["origin"]=meetings.after.dt.strftime("%Y-%m")
    features=pd.read_csv("r1190/inputs.csv")
    panel=meetings.merge(features,on="origin",how="left",validate="one_to_one")
    cols=["meeting","before","after","origin","status","version","history","delta","current","prior93"]+price+blocks["real"]+blocks["comp"]
    out(panel[cols],"r1460/timing.csv")
    x=panel[panel.status.eq("ok")&panel.version.notna()].copy()
    y=pd.read_csv("r1191/outcomes.csv")
    b=pd.read_csv("r1298/panel.csv").query("h!=1").rename(columns={"fast":"y","fast_due":"mature"})
    b["offset"]=b.h-b.length
    y["offset"]=0
    subset=["origin","target","start","end","h","offset","mature","hold","y"]
    a=x.merge(pd.concat([y[subset],b[subset]],ignore_index=True),on="origin")
    for k in ["origin","start","end","mature"]:a[k]=pd.PeriodIndex(a[k],freq="M")
    assert a.start.dt.to_timestamp().gt(a.after).all()
    return a
def regress(g,target,sample):
    s=[target,target+"prior","delta"]+price
    c=s+[k for k in "IPMC" if k!=target]+["slope","spread","current","prior93","DGS5_prior","DGS10_prior","DGS5_follow","DGS10_follow"]
    a=g.dropna(subset=c+blocks["real"]+blocks["comp"]+["y","hold"]).sort_values("origin")
    n=np.searchsorted(a.mature.array.asi8,a.origin.array.asi8,side="left")
    assert a.mature.is_monotonic_increasing and a.origin.is_unique
    idx=np.flatnonzero(n>=48)
    if not len(idx):return []
    y=a.y.to_numpy()
    z=a.iloc[idx][keys+["origin","meeting","start","end","mature","hold","y"]].copy()
    z["last"]=a.mature.iloc[n[idx]-1].values;z["n_train"]=n[idx]
    assert (z["last"]<z.origin).all()
    z["U"]=[y[:n[i]].mean() for i in idx]
    z["separate"]=nonoverlap(z.assign(origin=z.start.dt.to_timestamp(),end=z.end.dt.to_timestamp(how="end")))
    z["sample"]=sample
    paths=[]
    for name,predictors in blocks.items():
        v=z.copy()
        v["form"]=name
        v["side"]=np.sign(a[predictors[0]].to_numpy()[idx])
        v["second"]=np.sign(a[predictors[1]].to_numpy()[idx])
        for field,k in [("S",s),("C",c),("Sx",s+predictors),("Cx",c+predictors)]:
            x=a[k].to_numpy(float)
            v[field]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in idx]
            if field.endswith("x"):
                mat=np.column_stack([np.ones(len(x)),x])
                ols=[]
                for i in idx:
                    beta,_,rank,_=np.linalg.lstsq(mat[:n[i]],y[:n[i]],rcond=None)
                    ols.append(mat[i]@beta if rank==mat.shape[1] else np.nan)
                v[field+"_ols"]=ols
        paths.append(v)
    return paths
def parity(p):
    by=keys+["sample","origin"]
    totals=[]
    for k in ["Sx","Cx"]:
        q=k+"_ols"
        r=p[p.form=="real"].merge(p[p.form=="comp"],on=by,validate="one_to_one",suffixes=("_real","_comp"))
        r["ols"]=(r[q+"_real"]-r[q+"_comp"]).abs()
        r["ridge"]=(r[k+"_real"]-r[k+"_comp"]).abs()
        a=r.groupby(keys+["sample"]).agg(n=("ridge","size"),full_rank=("ols","count"),ols_max=("ols","max"),
                 penalized_median=("ridge","median"),penalized_max=("ridge","max")).reset_index()
        totals.append(a.assign(model=k))
    v=pd.concat(totals,ignore_index=True)
    assert v.ols_max.max()<1e-7
    out(v,"r1464/coordinates.csv")
def run():
    a=load();paths=[];log=[]
    for key,v in a.groupby(keys):
        for tag,d in [("all",v),("published",v[v.history=="published"])]:
            output=regress(d,key[0],tag)
            log.append(dict(zip(keys,key),sample=tag,n_available=len(d),scored=len(output[0]) if output else 0))
            paths+=output
    out(pd.DataFrame(log),"r1461/coverage.csv")
    p=pd.concat(paths,ignore_index=True)
    store(p,"r1462/paths.csv.gz")
    parity(p)
    rows=[]
    for key,v in p.groupby(keys+["sample","form"]):
        r=score(v.sort_values("origin"))
        other=min(v.second.gt(0).sum(),v.second.lt(0).sum())
        if other<10:r.update(pass_screen=False,outcome="BLOCKED")
        rows.append(dict(zip(keys+["sample","form"],key),ten_least=other,**r))
    m=pd.DataFrame(rows)
    out(m,"r1463/metrics.csv")
    report=[]
    for (k,h,l),g in m.groupby(keys):
        v=g[(g["sample"]=="all")&(g.form=="real")].iloc[0]
        c=g[(g["sample"]=="all")&(g.form=="comp")].iloc[0]
        enough=len(g)==4 and g.outcome.ne("BLOCKED").all()
        ok=bool(enough and g.pass_screen.all())
        report.append(dict(id=f"POLICY-SPLIT-{k}-{h}-{l}",asset=k,h=h,offset=l,n=v.n,independent=v.full_span,
              skill=v.C_gain,simple=v.S_gain,alternative=c.C_gain,minimum=g.n.min(),passes=g.pass_screen.sum(),
              outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED",pass_screen=ok))
    d=pd.DataFrame(report)
    out(d,"r1465/scores.csv")
    print(m.groupby(["sample","form","outcome"]).size())
if __name__=="__main__":run()
