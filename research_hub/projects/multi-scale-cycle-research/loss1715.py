"""EA-LOSS-ORIGIN 1.0. Exact loss accounting without ex-post parameter optimization."""
from turn422 import pd,np,Path,out
import hashlib
key=["family","source","target","h"]
def stream():
    for family,file in [("macro","r1672/forecasts.csv.gz"),("loans","r1691/forecasts.csv.gz"),("money","r1703/predictions.csv.gz")]:
        a=pd.read_csv(file).rename(columns={"day":"origin","U":"mean"})
        if "delay" in a:a=a[a.delay==0]
        for k in ["origin","mature"]:a[k]=pd.to_datetime(a[k])
        history="latest" if "latest" in a else "last"
        assert (pd.to_datetime(a[history])<a.origin).all()
        specs=[("news","","x")] if family!="money" else [("prior","raw",""),("fresh","","x"),("restated","","r"),("conditional","r","rx")]
        for name,base,new in specs:
            z=a[["origin","mature","truth","carry","mean","zero","target","h"]].copy()
            z["source"]=a.source if family!="money" else name
            z["family"]=family
            for k in ("S","C"):
                z[k]=a[k+base];z[k+"x"]=a[k+new]
            for cols,g in z.groupby(key):
                yield dict(zip(key,cols)),g.sort_values("origin").reset_index(drop=True)
def describe(g,model,ref):
    y=g.truth.to_numpy();a=g[model].to_numpy();b=g[ref].to_numpy()
    e=y-b;q=a-b
    align=2*e*q;size=q*q
    gain=e*e-(y-a)**2
    assert np.allclose(gain,align-size,rtol=1e-8,atol=1.e-10)
    i,j=np.where(g.mature.values[:,None]<g.origin.values[None,:])
    u=np.argmax(gain[i]+gain[j])
    keep=~np.isin(np.arange(len(g)),[i[u],j[u]])
    start=g.origin.dt.year.to_numpy();end=g.mature.dt.year.to_numpy()
    mid=len(g)//2
    active=np.abs(q*e)>1e-12
    w=1/g.groupby("mature").truth.transform("size").to_numpy()
    half=((a+b)/2-y)**2
    def ratio(mask):
        den=(e[mask]**2).sum()
        return gain[mask].sum()/den if den>0 else np.nan
    den=(e**2).mean()
    assert den>0
    m=align.mean();cost=size.mean()
    assert np.isclose((e*e-half).mean(),.5*m-.25*cost)
    return dict(model=model,ref=ref,n=len(g),labels=g.mature.nunique(),base=den,cross=m,penalty=cost,
          sign_n=active.sum(),direction=(q[active]*e[active]>0).mean(),full=gain.mean()/den,
          half=1-half.mean()/den,half_trim=1-half[keep].mean()/(e[keep]**2).mean(),trim=ratio(keep),
          equal=np.dot(gain,w)/np.dot(e*e,w),first=ratio(np.arange(len(g))<mid),second=ratio(np.arange(len(g))>=mid),
          covid=ratio((start>2021)|(end<2020)),energy=ratio((start>2023)|(end<2022)),
          mae=1-np.mean(np.abs(a-y))/np.abs(e).mean(),
          category="nonpositive" if m<=0 else "overshoot" if m<=cost else "improves")
def run():
    for n in range(1709,1716):Path("r"+str(n)).mkdir(exist_ok=True)
    registry=[];nested=[];controls=[];fixed=[];output=[];mapped={}
    for meta,g in stream():
        assert g.origin.is_unique and g.mature.is_monotonic_increasing
        cols=["origin","mature","truth","Cx","mean","carry","zero"]
        sig=hashlib.sha256(g[cols].to_csv(index=False,lineterminator="\n",float_format="%.12g").encode()).hexdigest()
        unique=sig not in mapped
        if unique:mapped[sig]=meta
        else:assert meta["family"]=="loans" and meta["target"]==mapped[sig]["target"] and meta["h"]==mapped[sig]["h"]
        registry.append(dict(**meta,unique=unique,digest=sig,n=len(g)))
        for b in ["C","S"]:
            nested.append(dict(**meta,**describe(g,b+"x",b)))
        for k in ["S","C","Sx","Cx"]:
            if k=="Cx" and not unique:continue
            q=describe(g,k,"zero")
            fixed.append(dict(**meta,**q))
        if not unique:continue
        v={b:describe(g,"Cx",b) for b in ["zero","mean","carry"]}
        for q in v.values():controls.append(dict(**meta,**q))
        output.append(dict(**meta,dominant=min(v,key=lambda k:v[k]["base"]),wins=all(q["full"]>0 for q in v.values()),
             both=all(min(q["full"],q["mae"])>0 for q in v.values()),zero=v["zero"]["full"],
             half=v["zero"]["half"],carry=v["carry"]["full"],mean=v["mean"]["full"]))
    r=pd.DataFrame(registry)
    assert len(r)==153 and r.unique.sum()==121
    out(r,"r1709/groups.csv")
    d=pd.DataFrame(nested);out(d,"r1710/nested.csv")
    c=pd.DataFrame(controls);out(c,"r1711/benchmarks.csv")
    t=pd.DataFrame(fixed);out(t,"r1712/half.csv")
    z=d[d.model=="Cx"].merge(r[key+["unique"]],on=key).merge(t[t.model=="Cx"][["family","target","h","source","full"]].rename(columns={"full":"vs_zero"}),on=key,how="left")
    z.loc[~z.unique,"vs_zero"]=z.groupby(["family","target","h"]).vs_zero.transform("max")
    assert z.vs_zero.notna().all()
    out(z,"r1713/links.csv")
    u=pd.DataFrame(output)
    out(u,"r1714/simple.csv")
    rows=[]
    for scope,f in [("nested",d[d.model=="Cx"]),("zero",c[c.ref=="zero"])]:
        for name,v in f.groupby("family"):
            gain=v.full>0
            rows.append(dict(scope=scope,family=name,n=len(v),nonpositive=v.cross.le(0).sum(),overshoot=v.category.eq("overshoot").sum(),
               improves=gain.sum(),trim=(gain&(v.trim>0)).sum(),both_halves=(gain&(v["first"]>0)&(v.second>0)).sum(),
               half=v.half.gt(0).sum(),equal=gain.ne(v.equal.gt(0)).sum()))
    a=pd.DataFrame(rows)
    out(a,"r1715/findings.csv")
    print(a.to_string(index=False))
    print(pd.crosstab(z.full>0,z.vs_zero>0))
    print(u.groupby("family")[["wins","both"]].sum(),u.dominant.value_counts())
if __name__=="__main__":run()
