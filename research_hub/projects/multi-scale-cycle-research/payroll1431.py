"""Separate the latest observations from the common week, then enforce each payroll maturity cutoff."""
from payroll1429 import pd,np,out,stages
from turn422 import ridge
from reprice1293 import store
def align():
    q=pd.read_csv("r1428/origins.csv",parse_dates=["release","origin","cutoff","reference","payroll","threshold_known"])
    x=pd.read_csv("r1424/panel.csv",parse_dates=["day","end","ICSA_date","ICSA_last","CCSA_date","CCSA_last"])
    v=pd.merge_asof(q.sort_values("cutoff"),x.sort_values("day"),left_on="cutoff",right_on="day")
    for k in ["ICSA","CCSA"]:
        v[k+"_age"]=(v.cutoff-v[k+"_last"]).dt.days
    v["admissible"]=v.valid.eq(True)&v.ICSA_age.le(14)&v.CCSA_age.le(21)
    v["ref_days"]=(v.reference-v.CCSA_last).dt.days
    used=["period","stage","delay","origin","cutoff","reference","ref_days","day","ICSA_date","ICSA_last","ICSA_age","CCSA_date","CCSA_last","CCSA_age","end","admissible"]
    out(v[used],"r1430/timing.csv")
    f=v[v.admissible].copy()
    assert (f[["payroll","threshold_known","ICSA_date","CCSA_date"]].le(f.cutoff,axis=0)).all().all()
    paths=[]
    for label in ["common","current"]:
        d=f.copy()
        for name in ["ICSA","CCSA"]:
            for key in ["near","quarter"]:d[name+key]=d[name+"_"+label+"_"+key]
        paths.append(d.assign(clock=label))
    a=pd.concat(paths,ignore_index=True)
    rows=[]
    for name,g in a.groupby(["stage","clock","delay"]):
        for field in ["ICSAnear","CCSAnear","ICSAquarter","CCSAquarter"]:
            for side in [-1,0,1]:
                i=np.sign(g[field])==side
                rows.append(dict(zip(["stage","clock","delay"],name),field=field,side=side,n=i.sum(),
                    years=g.loc[i,"origin"].dt.year.nunique(),earlier_than_reference=(g.loc[i,"ref_days"]>0).sum()))
    out(pd.DataFrame(rows),"r1430/support.csv")
    return a
def fit(a):
    v=a.sort_values("origin")
    assert v.release.is_monotonic_increasing and v.period.is_unique
    s=["latest","center","threshold"]
    c=s+["I","P","M","C","slope","dispersion"]
    initial=["ICSAnear","ICSAquarter"]
    more=["CCSAnear","CCSAquarter"]
    n=np.searchsorted(v.release.values,v.cutoff.values,side="left")
    ix=np.flatnonzero(n>=60)
    z=v.iloc[ix][["period","release","stage","origin","cutoff","delay","clock","ref_days","y","decline","ICSAnear","CCSAnear","CCSAquarter","day","end"]].copy()
    z["last"]=v.release.iloc[n[ix]-1].array;z["n_train"]=n[ix]
    assert (z["last"]<z.cutoff).all() and (z.origin<z.release).all()
    y=v.y.to_numpy()
    z["H"]=[y[:n[i]].mean() for i in ix];z["half"]=.5
    for name,base in [("S",s),("C",c)]:
        for key,extra in [("0",[]),("",initial),("x",initial+more)]:
            x=v[base+extra].to_numpy(dtype=float)
            assert np.isfinite(x).all()
            z[name+key]=[np.clip(ridge(x[:n[i]],y[:n[i]],x[i]),0,1) for i in ix]
    return z
def run():
    a=align()
    paths=[]
    for label,g in a.groupby(["stage","clock","delay"]):
        clean=g[(g.origin.dt.year>2021)|(g.release.dt.year<2020)]
        for sample,d in [("all",g),("clean",clean)]:paths.append(fit(d).assign(sample=sample))
    p=pd.concat(paths,ignore_index=True)
    p["shared"]=p.groupby(["sample","period"]).period.transform("size").eq(20)
    store(p,"r1431/paths.csv.gz")
    print(p.groupby(["sample","stage"]).shared.agg(["size","sum"]))
if __name__=="__main__":run()
