"""Publications and revisions, each with its own day and reference month."""
from get1825 import pd,Path,hashlib,root,parse_qs,urlparse,out,codes,re
from lead1357 import macro,store
import numpy as np
def snapshots():
    f=Path("r1825/sources.csv")
    jobs=pd.read_csv(f if f.exists() else root/"manifest.csv")
    assert jobs.status.eq("ok").all()
    rows=[]
    for v in jobs.itertuples():
        src=root/v.file
        assert hashlib.sha256(src.read_bytes()).hexdigest()==v.sha256
        if v.file.endswith(".html"):continue
        q=parse_qs(urlparse(v.url).query)
        days=q["vintage_date"][0].split(",")
        assert int(v.n)==len(days) and days[0]==v.start and days[-1]==v.end
        d=pd.read_csv(src,index_col=0,parse_dates=[0])
        d.index=d.index.to_period("M")
        assert list(d)==[v.series+"_"+s.replace("-","") for s in days] and d.index.is_unique
        for k,t in zip(d,days):
            s=d[k].dropna()
            if s.empty:
                rows.append(dict(series=v.series,day=t,unit=None));continue
            u=s.index.max()
            assert u.end_time<pd.Timestamp(t) and (s>0).all()
            rows.append(dict(series=v.series,day=t,unit=str(u),**{f"v{i}":s.get(u-i,np.nan) for i in range(13)}))
    x=pd.DataFrame(rows)
    for key,k in codes.items():
        file=root/(k+".html")
        days=re.findall(r'<option value="(\d{4}-\d\d-\d\d)">',file.read_text(encoding="utf8"))
        assert x[x.series.eq(k)].day.tolist()==[s for s in days if "2000-01-01"<=s<="2026-12-15"]
    x["axis"]=x.series.map({v:k for k,v in codes.items()})
    x["day"]=pd.to_datetime(x.day)
    x["first"]=~x.duplicated(["axis","unit"])&x.unit.notna()
    assert not x.duplicated(["axis","day"]).any()
    if not f.exists():out(jobs,f)
    out(x,"r1825/vintages.csv")
    return x
def compare(x):
    a=macro()
    y=a[a.axis.isin(codes)&a.day.ge("2000-01-01")][["axis","unit","day","source","valid","value"]].rename(columns={"day":"calendar"})
    r=x[x["first"]].merge(y,on=["axis","unit"],how="outer",validate="one_to_one")
    r["daily"]=np.log(r.v0/r.v3)*100
    p=r.axis=="P"
    r.loc[p,"daily"]-=np.log(r.loc[p,"v3"]/r.loc[p,"v6"])*100
    r["gap"]=r.daily-r.value
    r["same"]=r.day.eq(r.calendar)
    r["dated"]=r.same&r.valid.eq(True)
    r["support"]=r.dated&r.daily.notna()
    r["days"]=(r.day-r.calendar).dt.days
    from macro1055 import history
    for k,name,width,tol in [("I","ipt",4,.0500001),("P","pcpi",7,.0000001)]:
        d=history(name)
        for j,z in r[r.axis.eq(k)&r.support].iterrows():
            u=pd.Period(z.unit)
            gaps=[abs(np.exp(d.at[u-i,u+1]/100)-z["v"+str(i)]) for i in range(width)]
            assert np.isfinite(gaps).all() and max(gaps)<=tol
            r.at[j,"level_gap"]=max(gaps)
    out(r,"r1826/dates.csv")
    print(x.groupby("axis").agg(n=("day","size"),reports=("first","sum"),null=("unit",lambda g:g.isna().sum())))
    print(r.groupby("axis")[["same","dated","support"]].sum())
    print(r[~r.same][["axis","unit","calendar","day"]].head(20).to_string(index=False))
    print(r[r.support].groupby("axis").gap.agg(["min","max"]))
if __name__=="__main__":compare(snapshots())
