from validate295 import assets,pd,np,Path,put,read,prices,HALF,schedule,ridge,assess
from placebo298 import sip,source,mark
from minute173 import lock,local
from meeting292 import parse,archive
def targets(k):
    d=prices["SOXX"].loc["2020":].index.difference(HALF)
    if k=="SOXS":
        u,info=source()
        assert info["manifest"]==read("r66/checks.json")["manifest"]
        x=u.set_index(["day","slot"]).reindex(pd.MultiIndex.from_product([d,range(26)]))[["o","h","l","c"]].values.reshape(len(d),26,4)
        step=1
    else:
        v=pd.read_csv(local/(k+".csv"),index_col=0,parse_dates=[0])
        lock(v,"r174/"+k+".json")
        pages=pd.read_csv("r173/pages.csv")
        chunks=[]
        for row in pages[pages.symbol.eq(k)].itertuples():
            t=parse(archive(k,row.month),row.sha).tz_convert("America/New_York").tz_localize(None)
            chunks.append(t.between_time("09:30","15:59"))
        a=pd.concat(chunks)
        t=(d+pd.Timedelta(minutes=570)).values[:,None]+np.arange(390)*np.timedelta64(1,"m")
        x=a[~a.index.duplicated(keep=False)].reindex(pd.DatetimeIndex(t.flatten())).values.reshape(len(d),390,4)
        x[v.rv.reindex(d).isna().values]=np.nan
        step=15
    ok=np.isfinite(x).all(axis=(1,2))&(x>0).all(axis=(1,2))
    out=pd.DataFrame(index=d)
    for tag,i,j in [("am",3,10),("mid",10,17),("whole",0,26)]:
        w=x[:,step*i:step*j]
        z=np.log(w[:,:,1].max(1)/w[:,:,2].min(1))
        out[tag]=np.log(np.where(ok&(z>0),z,np.nan))
    return out
def predict(a,k,calendar):
    f=pd.DataFrame(dict(y=a[k],scheduled=a.index.isin(calendar).astype(float)),index=a.index)
    for key in [k,"whole"]:
        for n,h in [(1,1),(5,4),(21,15)]:
            f[key+str(n)]=a[key].shift().rolling(n,min_periods=h).mean()
    f["qend"]=(a.index.month%3==0).astype(float)
    controls=["qend"]
    for name,v in [("weekday",a.index.dayofweek),("week",np.minimum(3,(a.index.day-1)//7))]:
        d=pd.get_dummies(v,prefix=name,dtype=float)
        d.index=a.index
        controls.extend(d.columns)
        f=f.join(d)
    f=f.dropna()
    out=[]
    for q,g in f.groupby(f.index.to_period("Q")):
        tr=f[f.index<q.start_time]
        if len(tr)<500:continue
        z=g[["y","scheduled"]].copy()
        z["U"]=tr.y.mean()
        z["W"]=tr.groupby(tr.index.dayofweek).y.mean().reindex(g.index.dayofweek).values
        z["A"]=g.scheduled.map(tr.groupby("scheduled").y.mean())
        for name,inputs in [("S",[k]),("C",[k,"whole"])]:
            cols=[key+str(n) for key in inputs for n in (1,5,21)]+controls
            z[name]=ridge(tr,g,cols)
            z[name+"x"]=ridge(tr,g,cols+["scheduled"])
        out.append(z)
    return pd.concat(out)
if __name__=="__main__":
    Path("r301").mkdir(exist_ok=True)
    results={}
    cal=schedule()
    for k in assets:
        a=targets(k)
        for key in ("am","mid"):
            z=predict(a,key,cal)
            z.to_csv(f".local/r301-{k}-{key}.csv",index_label="day")
            b=assess(z)
            b["freeze"]="6c57876e20a62a3d09ef4920008277a703eba749"
            for name,u in b["tests"].items():
                u["adjusted"]=min(1.,48*u["raw"])
                fail=name.replace("_","-")
                if u["adjusted"]>.05 and fail not in b["failure"]:b["failure"].append(fail)
            if b["failure"] and b["status"]!="BLOCKED":b["status"]="REJECTED"
            results[k+"-"+key]=b
            print(k,key,b["status"],b["n"],b["meetings"],*[round(b["tests"]["C_"+str(l)]["skill"],4) for l in (28,3)],b["failure"])
    put("r301/results.json",results)
