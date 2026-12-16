"""EA-YIELD-CLOCK 1.0. Eurostat / ECB release clocks and fitted sovereign rate responses, in bp."""
from get1735 import pd,Path,hashlib,root,series,source,about
from news1667 import np,day,features,out,store
from windows953 import main
from update import read,put
cache=Path(".local/forecasts1738")
groups=["source","curve","wait","delay","h"]
axes=["short","long","slope","gap"]
def data():
    info={"definition":dict(url=about,sha256=hashlib.sha256((root/"definition.html").read_bytes()).hexdigest())}
    v={};rows=[]
    for code,part in [("A","G_N_A"),("B","G_N_C")]:
        for tenor in [1,2,5,10]:
            k=series(tenor,part)
            f=root/(k+".csv")
            info[k]=dict(url=source(k),sha256=hashlib.sha256(f.read_bytes()).hexdigest())
            d=pd.read_csv(f,parse_dates=["TIME_PERIOD"])
            d=d.sort_values("TIME_PERIOD").set_index("TIME_PERIOD")
            assert d.index.is_unique and len(d)==5695 and d.KEY.eq("YC."+k).all()
            assert d.UNIT.eq("PCPA").all() and d.UNIT_MULT.eq(0).all() and d.OBS_STATUS.eq("A").all()
            assert d.OBS_VALUE.notna().all() and d.BREAKS.isna().all()
            name=code+str(tenor)
            v[name]=100*d.OBS_VALUE
            rows.append(dict(id=name,key=k,n=len(d),start=d.index.min(),end=d.index.max(),min_bp=v[name].min(),
               max_bp=v[name].max(),max_day_move=v[name].diff().abs().max(),title=d.TITLE.iloc[0]))
    a=pd.DataFrame(v)
    assert a.notna().all().all()
    dst=Path("r1735/sources.json")
    if dst.exists():assert read(dst)==info
    else:put(dst,info)
    out(pd.DataFrame(rows),"r1735/coverage.csv")
    a["short"]=a.A2;a["long"]=a.A10;a["slope"]=a.A10-a.A2;a["gap"]=a.B10-a.A10
    a["shape"]=a.A5-a.A1;a["risk2"]=a.B2-a.A2
    out(a[axes].diff().abs().idxmax().to_frame("day").rename_axis("curve").reset_index(),"r1735/extremes.csv")
    return a
def windows():
    p=data()
    dates=p.index
    ann=pd.concat([pd.read_csv(f,parse_dates=["origin"]) for f in ["r1701/inputs.csv","r1672/information.csv"]],ignore_index=True)
    ann=ann[ann.delay.eq(0)].rename(columns={"origin":"publication"})
    ann["stamp"]=dates.searchsorted(ann.publication,side="right")
    ann=ann.sort_values("publication").drop_duplicates(["source","stamp"],keep="last")
    starts=[];labels=[]
    for axis in axes:
        x=p[axis].to_numpy();v=np.r_[0.,np.cumsum(np.diff(x)**2)]
        def vol(i,j):
            value=(v[j]-v[i])/(j-i)
            assert value>0
            return np.log(np.sqrt(value))
        for r in ann.to_dict("records"):
            i=r["stamp"];t=r["publication"]
            j=dates.searchsorted(t,side="left")-1
            assert dates[j]<t<dates[i]
            starts.append(dict(source=r["source"],curve=axis,publication=t,before=dates[j],after=dates[i],
                   contemporaneous=x[i]-x[j],news=r["news"],second=r["current_change_M1"] if r["source"]=="Q" else np.nan))
            for wait in (3,7):
                c=dates.searchsorted(t-day*wait,side="right")-1
                meta=dict(r,curve=axis,wait=wait,control=dates[c],level=x[c],A1=p.A1.iloc[c],shape=p["shape"].iloc[c],risk2=p.risk2.iloc[c])
                for n in (5,21,63):
                    meta["r"+str(n)]=x[c]-x[c-n]
                    meta["v"+str(n)]=vol(c-n,c)
                for delay in (0,1):
                    base=i+delay
                    for prev,h in zip([0]+main[:-1],main):
                        end=base+h
                        if end>=len(x) or dates[end]+day*7>=pd.Timestamp("2026-12-16"):continue
                        labels.append(dict(meta,delay=delay,h=h,origin=dates[base],end=dates[end],mature=dates[end]+day*7,
                             change=x[end]-x[base],segment=x[end]-x[base+prev],risk=vol(base,end) if h>=5 else np.nan))
    store(pd.DataFrame(starts),"r1736/arrival.csv.gz")
    z=pd.DataFrame(labels)
    assert (z.control<z.publication).all() and (z.publication<z.origin).all()
    chunks=z.groupby(groups[:-1]+["publication"])
    assert np.allclose(chunks.segment.sum(),chunks.change.last())
    out(z.groupby(groups).agg(n=("publication","size"),first=("publication","min"),last=("publication","max")).reset_index(),"r1737/support.csv")
    return z
def fit(g):
    a=g.sort_values("publication")
    assert a.origin.is_unique and a.mature.is_monotonic_increasing
    n=np.searchsorted(a.mature.values,a.publication.values,side="left")
    ix=np.flatnonzero(n>=36)
    if not len(ix):return []
    s=["level","r21","v21"]
    c=s+["r5","v5","r63","v63","A1","shape","risk2"]+sum(features.values(),[])
    extra=["news"]
    if a.source.iloc[0]=="Q":
        c+=["old_M1","old_M3","restated_M1","restated_M3"]
        extra=["current_change_M1","current_change_M3"]
    x=a[c+extra].to_numpy(float)
    fields=["change","segment"]+(["risk"] if a.h.iloc[0]>=5 else [])
    y=a[fields].to_numpy()
    assert np.isfinite(x).all() and np.isfinite(y).all()
    cols=[list(range(len(f)))+add for add in ([],list(range(len(c),len(c)+len(extra)))) for f in (s,c)]
    z=a.iloc[ix][groups+["publication","origin","end","mature","control","news","current_change_M1"]].copy()
    z["n_train"]=n[ix];z["last_label"]=a.mature.iloc[n[ix]-1].array
    assert (z.last_label<z.publication).all()
    results=[]
    for i in ix:
        count=n[i]
        mu=x[:count].mean(axis=0);sd=x[:count].std(axis=0);sd[sd<1.e-12]=1
        fit=(x[:count]-mu)/sd;current=(x[i]-mu)/sd
        mean=y[:count].mean(axis=0)
        gram=fit.T@fit+4*np.eye(x.shape[1]);rhs=fit.T@(y[:count]-mean)
        vals=[mean+current[ind]@np.linalg.solve(gram[np.ix_(ind,ind)],rhs[ind]) for ind in cols]
        results.append([y[i],mean,np.array([0.,0.,x[i,2]])[:len(fields)]]+vals)
    v=np.array(results)
    outputs=[]
    for j,k in enumerate(fields):
        b=z.copy();b["measure"]=k
        b[["truth","U","hold","S","C","Sx","Cx"]]=v[:,:,j]
        outputs.append(b)
    return outputs
def run():
    for n in range(1735,1739):Path("r"+str(n)).mkdir(exist_ok=True)
    d=windows()
    z=pd.concat([a for _,g in d.groupby(groups) for a in fit(g)],ignore_index=True)
    z["shared"]=z.groupby(groups[:-1]+["measure","publication"]).h.transform("size").eq(np.where(z.measure=="risk",5,6))
    store(z,cache/"predictions.csv.gz")
    out(pd.DataFrame([dict(file="predictions.csv.gz",n=len(z),sha256=hashlib.sha256((cache/"predictions.csv.gz").read_bytes()).hexdigest())]),"r1738/check.csv")
    print(len(z),z.groupby("source").origin.count())
if __name__=="__main__":run()
