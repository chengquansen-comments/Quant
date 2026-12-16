"""FINANCIAL-COMPONENTS 1.0. Month-end, common weekly end, five actual real-time archives."""
from get1273 import pd,series,root,path,url,Path,hashlib
from turn422 import np,out
from itertools import product
names=["total","adjusted","credit","risk","leverage"]
def registry():
    frozen=Path("r1273/registry.csv")
    if frozen.exists():return pd.read_csv(frozen)
    a=pd.read_csv(root/"monthly.csv")
    assert len(a)==895 and not a.duplicated(["date","series"]).any()
    a=a.rename(columns={"status":"second","sha256":"earlier_digest"})
    records=[]
    for item in a.to_dict("records"):
        key=item["series"];t=item["date"]
        assert url(key,t)==item["url"]
        f=path(key,t)
        alt=root/("extended-"+f.name)
        if not f.exists() and alt.exists():
            f=alt
            item["url"]=item["url"].split("&cosd=")[0]+"&cosd="+(pd.Timestamp(t)-pd.Timedelta(days=150)).strftime("%Y-%m-%d")+"&coed="+t
        if f.exists():
            digest=hashlib.sha256(f.read_bytes()).hexdigest()
            if item["second"]=="ok":assert digest==item["earlier_digest"]
            item.update(status="ok",file=f.name,sha256=digest)
        else:item.update(status="missing",file="",sha256="")
        records.append(item)
    d=pd.DataFrame(records)
    out(d.drop(columns=["earlier_digest"]),frozen)
    return d
def snapshot(item):
    file=root/item.file
    assert hashlib.sha256(file.read_bytes()).hexdigest()==item.sha256
    v=pd.read_csv(file,index_col=0,parse_dates=True)
    assert list(v)==[item.series+"_"+item.date.replace("-","")]
    s=v.iloc[:,0].dropna()
    assert s.index.is_unique and s.index.is_monotonic_increasing and s.index.max()<=pd.Timestamp(item.date)
    assert (s.index.dayofweek==4).all()
    return s.loc[pd.Timestamp(item.date)-pd.Timedelta(days=120):]
def build():
    sources=registry()
    archive={};log=[];observed=[]
    for stamp,part in sources.groupby("date"):
        t=pd.Period(stamp[:7])
        assert stamp==str(t.end_time.date())
        info=dict(month=t,version=stamp,available=part.status.eq("ok").sum())
        if info["available"]!=5:
            log.append(dict(**info,status="missing_file"));continue
        frame=pd.concat({names[series.index(q.series)]:snapshot(q) for q in part.itertuples()},axis=1,sort=True)
        while_ready=frame.dropna()
        if while_ready.empty:
            log.append(dict(**info,status="no_common"));continue
        end=while_ready.index.max()
        info.update(end=end,age=(pd.Timestamp(stamp)-end).days)
        if info["age"]>21:
            log.append(dict(**info,status="stale"));continue
        recent=frame.reindex(pd.date_range(end=end,periods=14,freq="W-FRI"))
        if not recent.notna().all().all():
            log.append(dict(**info,status="weekly_gap"));continue
        log.append(dict(**info,status="ok"));archive[t]=(end,frame)
        v=recent.iloc[-1]
        observed.append(dict(**info,era="later" if t>=pd.Period("2018-01") else "earlier",
                  **v.to_dict(),**{f"{k}{h}":round(v[k]-recent[k].iloc[-h-1],9) for k,h in product(names,[4,13])},
                  add_error=v.total-v.credit-v.risk-v.leverage,adj_gap=v.adjusted-v.total))
    out(pd.DataFrame(log),"r1273/coverage.csv")
    d=pd.DataFrame(observed)
    out(d,"r1274/observed.csv")
    return d,archive
def revisions(archive):
    rows=[]
    for t,(end,x) in archive.items():
        if t-1 not in archive:continue
        prev,old=archive[t-1]
        if prev not in x.index:continue
        for k in names:
            change=x.at[end,k]-old.at[prev,k]
            update=x.at[end,k]-x.at[prev,k]
            correction=x.at[prev,k]-old.at[prev,k]
            if not np.isfinite(update+correction):continue
            assert abs(change-update-correction)<1e-9
            rows.append(dict(month=t,previous=prev,latest=end,k=k,span=0,weeks=(end-prev).days//7,old=old.at[prev,k],
                    restated=x.at[prev,k],revision=correction,move=update,apparent=change,opposite=update*change<-1e-14))
            for h in [4,13]:
                base=prev-pd.Timedelta(weeks=h)
                if base not in x.index or base not in old.index:continue
                prior=old.at[prev,k]-old.at[base,k];later=x.at[prev,k]-x.at[base,k]
                if not np.isfinite(prior+later):continue
                rows.append(dict(month=t,previous=prev,latest=end,k=k,span=h,weeks=(end-prev).days//7,old=prior,restated=later,
                          revision=later-prior,move=np.nan,apparent=np.nan,opposite=prior*later<-1e-14))
    revision=pd.DataFrame(rows)
    out(revision,"r1275/history.csv")
    out(revision.groupby(["k","span"]).agg(n=("revision","size"),changed=("opposite","sum"),
           median_absolute=("revision",lambda v:v.abs().median())).reset_index(),"r1275/summary.csv")
if __name__=="__main__":
    x,a=build();revisions(a)
    from endpoints1276 import bridge
    bridge(a)
    print(len(x))
