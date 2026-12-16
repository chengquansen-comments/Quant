"""BANK-EQUITY-QUANTITY 1.0. Both directions must respect the archival clocks."""
from banks1312 import pd,np,out,Path,axes
from distinct1302 import nonoverlap,score
from reprice1293 import store
from turn422 import ridge
keys=["source","target","h","offset"]
def fit(g,j,k,h,l):
    s=[k,k+"_prior"]
    c=s+["Market","Market_prior"]+axes+["slope","spread","money",j+"_prior"]
    a=g.copy()
    a["hold"]=a[("L" if k=="loans" else k)+str(h-l)]
    a=a.dropna(subset=c+[j,"hold","y"]).sort_values("origin")
    n=np.searchsorted(a.mature.array.asi8,a.origin.array.asi8,side="left")
    assert a.mature.is_monotonic_increasing and a.origin.is_unique
    ix=np.flatnonzero(n>=60)
    z=a.iloc[ix][["target","h","offset","clock","origin","start","end","mature","hold","y","history"]].copy()
    z["source"]=j
    z["last"]=a.mature.iloc[n[ix]-1].values
    z["n_train"]=n[ix]
    z["side"]=np.sign(a[j].to_numpy()[ix])
    assert (z["last"]<z.origin).all()
    z["separate"]=nonoverlap(z.assign(origin=z.start.dt.to_timestamp(),end=z.end.dt.to_timestamp(how="end")))
    y=a.y.to_numpy()
    z["U"]=[y[:n[i]].mean() for i in ix]
    for label,cols in [("S",s),("C",c),("Sx",s+[j]),("Cx",c+[j])]:
        X=a[cols].to_numpy()
        z[label]=[ridge(X[:n[i]],y[:n[i]],X[i]) for i in ix]
    return z
def assess(z):
    result=score(z)
    y=z.origin.dt.year;final=z.mature.dt.year
    masks=dict(crisis=(y>2009)|(final<2008),reclass=(y>2010)|(final<2010),published=z.history.eq("published"))
    for b in ["S","C"]:
        for p in [1,2]:
            base=(z[b]-z.y).abs().pow(p);new=(z[b+"x"]-z.y).abs().pow(p)
            for name,mask in masks.items():
                val=1-new[mask].sum()/base[mask].sum()
                result[b+"_"+name+str(p)]=val
                if val<=0 and result["pass_screen"]:
                    result.update(pass_screen=False,outcome="REJECTED")
    return result
def common(z):
    rows=[]
    for name,v in z.groupby(keys+["sample"]):
        assert v.clock.nunique()==4
        same=v[v.groupby("origin").clock.transform("size")==4]
        for clock,g in same.groupby("clock"):
            assert g.origin.is_unique
            loss=g[["S","C","Sx","Cx","U"]].sub(g.y,axis=0).pow(2).mean()
            rows.append(dict(zip(keys+["sample"],name),clock=clock,n=len(g),S_gain=1-loss.Sx/loss.S,C_gain=1-loss.Cx/loss.C,
                versus_mean=1-loss.Cx/loss.U,mse=loss.Cx))
    return pd.DataFrame(rows)
def run():
    a=pd.read_csv("r1311/clocks.csv")
    d=pd.read_csv("r1312/outcomes.csv")
    v=d.merge(a,on="origin")
    for col in ["origin","start","end","mature"]:v[col]=pd.PeriodIndex(v[col],freq="M")
    rows=[];paths=[]
    for (k,h,l,clock),g in v.groupby(["target","h","offset","clock"]):
        for j in (["Banks_rel","Chips_rel"] if k=="loans" else ["loans"]):
            for sample,f in [("all",g),("published",g[g.history=="published"])]:
                z=fit(f,j,k,h,l)
                z["sample"]=sample
                rows.append(dict(source=j,target=k,h=h,offset=l,clock=clock,sample=sample,**assess(z)))
                paths.append(z)
    p=pd.concat(paths,ignore_index=True)
    store(p,"r1313/paths.csv.gz")
    m=pd.DataFrame(rows)
    out(m,"r1314/metrics.csv")
    same=common(p)
    out(same,"r1315/common.csv")
    scores=[]
    for (j,k,h,l),g in m.groupby(keys):
        assert len(g)==8
        if "Chips_rel" in (j,k):continue
        r=g[(g["sample"]=="all")&(g.clock=="slow")].iloc[0]
        eligible=g.outcome.ne("BLOCKED").all()
        ok=g.pass_screen.all()
        info={c+"_C":g[(g["sample"]=="all")&(g.clock==c)].C_gain.iloc[0] for c in ["fast","aligned","both"]}
        scores.append(dict(id=f"BANK-{j}-{k}-{h}-{l}",asset=k,source=j,h=h,offset=l,n=r.n,independent=r.full_span,
              skill=r.C_gain,simple=r.S_gain,public_n=g.n.min(),**info,passes=g.pass_screen.sum(),pass_screen=ok,
              outcome="BLOCKED" if not eligible else "EXPLORATORY" if ok else "REJECTED"))
    out(pd.DataFrame(scores),"r1316/scores.csv")
    print(m.groupby(["sample","outcome"]).size(),len(p))
if __name__=="__main__":run()
