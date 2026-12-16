"""ECB-ENERGY-HICP 1.0. Compute EUR barrel changes within forecaster, using only dated survey releases."""
from market1576 import pd,np,out,Path,root,files,hashlib,read,zipfile
from eurofx1510 import ridge,nonoverlap,store
def exposure():
    p=root/files[1]
    assert hashlib.sha256(p.read_bytes()).hexdigest()==read("r1522/sources.json")[files[1]]["sha256"]
    with zipfile.ZipFile(p) as z:d=pd.read_csv(z.open("6_Assumptions.csv"))
    ids={"ASSU_USDEUR":"fx","ASSU_OILUSD":"oil"}
    x=d[d.fct_topic.isin(ids)&d.forecaster_id.str.isnumeric()&d.target_period_type.isin(["Q_QUARTER_0_AHEAD","Q_QUARTER_3_AHEAD"])].copy()
    x["name"]=x.fct_topic.map(ids)+x.target_period_type.str[10]
    f=x.pivot(index=["ref_round","forecaster_id"],columns="name",values="value").dropna()
    assert f.min().min()>0
    t=pd.DataFrame({k:100*np.log(f[k+"3"]/f[k+"0"]) for k in ids.values()})
    t["eur"]=t.oil-t.fx
    def group(g):
        v=g.eur
        rest=(v.sum()-v)/(len(v)-1)
        return dict(n=len(g),oil=g.oil.mean(),fx=g.fx.mean(),paired=v.mean(),median=v.median(),
                    min_loo=rest.min(),max_loo=rest.max(),positive=(v>0).sum(),negative=(v<0).sum())
    z=pd.DataFrame([dict(period=q,**group(g)) for q,g in t.groupby(level=0)])
    a=pd.read_csv("r1576/market.csv").pivot(index="period",columns=["symbol","h"],values="value")
    u=100*np.log(a["OIL"][3]/a["OIL"][0])-100*np.log(a["USD"][3]/a["USD"][0])
    z["aggregate"]=z.period.map(u)
    z["flip"]=z.paired*z["aggregate"]<0
    z["sensitive"]=z.min_loo*z.max_loo<0
    assert len(z)==100 and z.notna().all().all()
    out(z,"r1584/prices.csv")
    return z
def panel(z):
    a=pd.read_csv("r1542/measurements.csv",parse_dates=["origin","mature"])
    all_values=pd.read_csv("r1541/targets.csv").pivot(index=["period","h"],columns="axis",values="value").reset_index()
    a=a.merge(all_values,on=["period","h"],validate="many_to_one").merge(z,on="period",validate="many_to_one")
    a["other"]=np.where(a.axis.eq("HICP"),a.RGDP,a.HICP)
    assert a.other.notna().all()
    bls=pd.read_csv("r1517/calendar.csv",parse_dates=["decision"]).dropna(subset=["decision"])
    bls=bls[["period","decision"]].merge(pd.read_csv("r1499/information.csv")[["period","demandB3","supplyB3"]],on="period").rename(columns={"period":"credit","decision":"announced"})
    policy=pd.read_csv("r1500/policy.csv",parse_dates=["decision"])
    res=[]
    for k,same in [("public",True),("prior",False)]:
        v=pd.merge_asof(a.sort_values("origin"),bls.sort_values("announced"),left_on="origin",right_on="announced",allow_exact_matches=same).dropna(subset=["credit"]).copy()
        assert v.origin.max()<=policy.decision.max()
        v["clock"]=k
        times=v.origin-pd.Timedelta(days=int(not same))
        v["rate"]=[policy.loc[policy.decision<=t,"rate"].iloc[-1] for t in times]
        v["change"]=[policy.loc[(policy.decision<=t)&(policy.decision>t-pd.Timedelta(days=365)),"net"].sum() for t in times]
        v["age"]=(v.origin-v.announced).dt.days
        v["error"]=v.y-v.value
        res.append(v)
    d=pd.concat(res,ignore_index=True)
    out(d[["period","origin","clock","credit","announced","age","demandB3","supplyB3","rate","change"]].drop_duplicates(),"r1585/calendar.csv")
    return d
fields=["U","zero","unchanged","vote","S","C","Sx","Cx"]
def expand(a,label):
    a=a.sort_values("origin")
    assert a.origin.is_unique and a.mature.is_monotonic_increasing
    n=np.searchsorted(a.mature.values,a.origin.values,side="left")
    ix=np.flatnonzero(n>=24)
    z=a.iloc[ix][["period","year","origin","mature","axis","h","clock","value","hold","error","median_vote","oil","fx","paired","aggregate"]].copy()
    z["version"]=label;z["n_train"]=n[ix];z["last"]=a.mature.iloc[n[ix]-1].array
    assert (z["last"]<z.origin).all()
    z["zero"]=0.;z["unchanged"]=z.hold-z.value;z["vote"]=z.median_vote-z.value
    s=["value","hold"]
    c=s+["other","supplyB3","demandB3","rate","change"]
    y=a.error.to_numpy()
    z["U"]=[y[:n[i]].mean() for i in ix]
    for k,cols in [("S",s),("C",c),("Sx",s+[label]),("Cx",c+[label])]:
        x=a[cols].to_numpy(float)
        assert np.isfinite(x).all()
        z[k]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix]
    return z
def compare(g):
    g=g.reset_index(drop=True)
    sep=nonoverlap(g.assign(end=g.mature+pd.Timedelta(days=1)))
    side=g[g.version.iloc[0]]
    least=min(side.gt(0).sum(),side.lt(0).sum())
    ok=len(g)>=60 and g.year.nunique()>=10 and sep.sum()>=20 and least>=12
    i,j=np.where(g.mature.values[:,None]<g.origin.values[None,:])
    result=dict(n=len(g),least=least,independent=sep.sum(),years=g.year.nunique(),support=ok)
    for p in [1,2]:
        loss=g[fields].sub(g.error,axis=0).abs().pow(p)
        suffix="_mae" if p==1 else ""
        result.update({k+suffix:v for k,v in loss.mean().items()})
        for b in ["S","C"]:
            delta=(loss[b]-loss[b+"x"]).to_numpy()
            top=np.argmax(delta[i]+delta[j])
            def gain(mask):return delta[mask].sum()/loss.loc[mask,b].sum()
            stats=dict(full=gain(g.year.notna()),split=gain(sep),trim=gain(~np.isin(np.arange(len(g)),[i[top],j[top]])),
                year=min(gain(g.year!=t) for t in g.year.unique()),pandemic=gain(~g.year.between(2020,2021)),energy=gain(~g.year.between(2022,2023)))
            ok &= min(stats.values())>0 and (p==1 or stats["full"]>=.01) and loss[b+"x"].mean()<loss[fields[:4]].mean().min()
            result.update({b+"_"+k+suffix:v for k,v in stats.items()})
    return dict(**result,pass_screen=bool(ok))
def run():
    for n in range(1584,1590):Path("r"+str(n)).mkdir(exist_ok=True)
    d=panel(exposure())
    keys=["axis","h","clock"]
    v=pd.concat([expand(g,k) for _,g in d.groupby(keys) for k in ["paired","aggregate"]],ignore_index=True)
    store(v,"r1586/paths.csv.gz")
    key=keys+["version"]
    a=pd.DataFrame([dict(zip(key,k),**compare(g)) for k,g in v.groupby(key)])
    out(a,"r1587/models.csv")
    x=v.query("clock=='public' & version=='paired'").copy()
    common=x.groupby("period").h.transform("size")==4
    ranks=[]
    for label,g in [("full",x),("common",x[common])]:
        for (axis,h),r in g.groupby(["axis","h"]):
            z=r[["oil","fx","paired","error"]].rank().corr()
            ranks.append(dict(sample=label,axis=axis,h=h,n=len(r),**z.error.iloc[:3].to_dict()))
    out(pd.DataFrame(ranks),"r1588/rank.csv")
    scores=[]
    for (k,h),g in a.groupby(["axis","h"]):
        assert len(g)==4
        r=g.query("clock=='public' & version=='paired'").iloc[0]
        scores.append(dict(id=f"EUR-OIL-{k}-{h}",asset=k,h=h,n=r.n,independent=r.independent,skill=r.C_full,
            simple=r.S_full,vs_survey=1-r.Cx/r.zero,pass_screen=g.pass_screen.all(),
            outcome="BLOCKED" if not g.support.all() else "EXPLORATORY" if g.pass_screen.all() else "REJECTED"))
    s=pd.DataFrame(scores);out(s,"r1589/scores.csv")
    print(s.to_string(index=False))
if __name__=="__main__":run()
