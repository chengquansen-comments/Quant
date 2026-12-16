"""GDP-NOW-EXTRAPOLATION 1.0. Independent code self-check, not agent confirmation."""
from assets425 import data
from turn422 import pd,np,out,Path,hashlib
from update import put
def rebuild():
    versions={}
    jobs=pd.read_csv("r1387/registry.csv")
    for row in jobs[jobs.series=="GDPNOW"].itertuples():
        f=Path(".local/atl1386")/row.file
        assert hashlib.sha256(f.read_bytes()).hexdigest()==row.sha256
        x=pd.read_csv(f,index_col=0)
        for k,v in x.items():
            s=v.dropna()
            target=pd.Period(s.index[-1],freq="Q")
            date=pd.to_datetime(k[-8:],format="%Y%m%d")
            assert date not in versions
            versions[date]=(target,s.iloc[-1])
    first=pd.read_csv("r1388/first.csv",index_col="quarter",parse_dates=["edition"]).edition
    levels=data()["BTCUSDT"]*100
    prev={};rows=[]
    def session(d):return d.tz_localize("UTC")+pd.Timedelta(days=1)-pd.Timedelta(milliseconds=1)
    for day,(target,value) in sorted(versions.items()):
        ref=prev.get(target);prev[target]=(day,value,round(value-ref[1],4) if ref else None)
        if not ref or day>=first.get(str(target),pd.Timestamp("2026-12-16")):continue
        d=day+pd.Timedelta(days=1)
        start=d-pd.Timedelta(days=3)
        assert (start+pd.Timedelta(days=3)).tz_localize("UTC")<session(d)
        assert (start+pd.Timedelta(days=4)).tz_localize("UTC")>session(d)
        end=d+pd.Timedelta(days=90)
        history=levels.reindex(pd.date_range(end=start,periods=64))
        forward=levels.reindex(pd.date_range(d,end))
        if not history.notna().all() or not forward.notna().all():continue
        info=dict(day=str(day.date()),quarter=str(target),origin=session(d),end=session(end),mature=(end+pd.Timedelta(days=3)).tz_localize("UTC"),
            prior=ref[1],interval=(day-ref[0]).days,distance=(target.end_time.normalize()-day).days,prior_update=ref[2] or 0.,
            first_update=int(ref[2] is None),change=round(value-ref[1],4),y=forward.iloc[-1]-forward.iloc[0])
        for count in [2,5,21,63]:
            z=history.tail(count+1)
            info["r"+str(count)]=z.iloc[-1]-z.iloc[0]
            info["v"+str(count)]=np.log(np.sqrt(z.diff().pow(2).mean()))
        rows.append(info)
    return pd.DataFrame(rows)
def run():
    x=rebuild()
    s="prior interval distance r21 v21".split()
    c=s+"r5 r63 v5 v63 r2 prior_update first_update".split()
    records=[];parts=[]
    for _,r in x.iterrows():
        train=x[x.mature<r.origin]
        if len(train)<104:continue
        y=train.y.to_numpy()
        k=dict(day=r.day,quarter=r.quarter,y=r.y,mature=r.mature,origin=r.origin,end=r.end,last=train.mature.max(),n_train=len(train),U=y.mean())
        for label,cols in [("S",s),("C",c),("Sx",s+["change"]),("Cx",c+["change"])]:
            m=train[cols].to_numpy(float)
            mu=m.mean(axis=0);sd=m.std(axis=0);sd[sd<1e-12]=1
            z=(m-mu)/sd
            A=np.vstack([z,2*np.eye(len(cols))]);b=np.r_[y-y.mean(),np.zeros(len(cols))]
            beta=np.linalg.lstsq(A,b,rcond=None)[0]
            point=r[cols].to_numpy(float)
            stand=(point-mu)/sd
            k[label]=y.mean()+stand@beta
            if label=="Cx":
                for j,key in enumerate(cols):
                    parts.append(dict(day=r.day,quarter=r.quarter,key=key,value=point[j],lower=m[:,j].min(),upper=m[:,j].max(),
                       outside=point[j]<m[:,j].min() or point[j]>m[:,j].max(),z=stand[j],beta=beta[j],effect=stand[j]*beta[j]))
        records.append(k)
    a=pd.DataFrame(records)
    p=pd.read_csv(".local/gdpAssets/target-all.csv.gz").query("asset=='BTCUSDT' & h==90 & clock=='slow' & delay==0")
    assert a.day.tolist()==p.day.tolist()
    p=p.reset_index(drop=True)
    for k in ["mature","origin","end","last"]:assert a[k].eq(pd.to_datetime(p[k],utc=True,format="mixed")).all()
    assert a.n_train.eq(p.n_train).all()
    cols=["U","S","C","Sx","Cx","y"]
    gap=(a[cols]-p[cols]).abs().max()
    assert gap.max()<1e-6,gap
    out(a,"r1406/verified.csv")
    f=pd.DataFrame(parts)
    result=f.groupby("day").effect.sum().reindex(a.day).to_numpy()+a.U
    assert (result-a.Cx).abs().max()<1e-8
    error=a[cols[:-1]].sub(a.y,axis=0)**2
    peak=a.loc[error.Cx.idxmax()]
    out(f[f.day==peak.day],"r1407/peak.csv")
    out(f.groupby(["quarter","key"]).agg(n=("day","size"),outside=("outside","sum"),
          extreme=("z",lambda z:z.abs().max()),max_contribution=("effect",lambda z:z.abs().max())).reset_index(),"r1407/ranges.csv")
    by=error.groupby(a.quarter).sum();by["n"]=a.groupby("quarter").size()
    by["share"]=by.Cx/by.Cx.sum()
    by["delta"]=by.C-by.Cx
    out(by.reset_index(),"r1408/quarters.csv")
    put("r1408/reconciliation.json",dict(n=len(a),max_difference=gap.to_dict(),day=peak.day,quarter=peak.quarter,
         truth=peak.y,prediction=peak.Cx,intercept=peak.U,share=by.at[peak.quarter,"share"]))
    print(peak.day,len(a),gap.max(),by.at[peak.quarter,"share"])
if __name__=="__main__":run()
