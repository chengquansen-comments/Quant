from get333 import tasks,keys,pd,hashlib,Path
from survey189 import verified,cache as survey
from signals21 import write,np
def series(q,k,p):
    last=q.end_time.normalize()
    if not p.exists():return {"status":"unavailable"},None
    v=pd.read_csv(p,index_col=0,parse_dates=[0])
    head=v.columns[0]
    a=dict(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),header=head)
    if head!=k+"_"+last.strftime("%Y%m%d"):return {**a,"status":"wrong_vintage"},None
    x=v.iloc[:,0].dropna()
    if x.empty or not x.index.is_unique or not x.index.is_monotonic_increasing or x.index.max()>last or x.index.min()<last-pd.Timedelta(days=126):
        return {**a,"status":"wrong_dates"},None
    if k!="DGS2" and not (x.gt(0).all() and (x.index.dayofweek==2).all()):
        return {**a,"status":"off_calendar"},None
    return {**a,"status":"OK","first":x.index[0].date(),"last":x.index[-1].date(),"n":len(x)},x
def collect():
    idx=[]
    pages={}
    old=Path("r333/vintages.csv")
    records={} if not old.exists() else {(r.period,r.series):r for r in pd.read_csv(old).itertuples()}
    for q,k,p in tasks():
        meta,x=series(q,k,p)
        idx.append(dict(period=str(q),series=k,requested=q.end_time.date(),**meta))
        if records:
            prior=records[str(q),k]
            assert prior.status==meta["status"]
            if x is not None:assert prior.sha256==meta["sha256"]
        if x is not None:pages[q,k]=x
    return pd.DataFrame(idx),pages
def revisions(pages):
    records=[]
    for (q,k),a in pages.items():
        if (q+1,k) not in pages:continue
        b=pages[q+1,k]
        ix=a.index.intersection(b.index)
        if not len(ix):continue
        v=b[ix]/a[ix]-1
        records.append(dict(period=str(q),series=k,n=len(ix),changed=v.abs().gt(1e-12).sum(),
            peak_bps=v.abs().max()*1e4,latest=ix.max().date(),last_rev=abs(v.iloc[-1])>1e-12))
    return pd.DataFrame(records)
def panel(pages):
    survey_data=verified()
    rates=pd.read_csv("r188/vintages.csv")
    rates=rates[rates.series.eq("DGS2")&rates.status.eq("OK")].set_index("quarter")
    out=[]
    for q in pd.period_range("2007Q1","2026Q3",freq="Q"):
        row=dict(quarter=str(q),cutoff=q.end_time.date(),status="missing_panel")
        out.append(row)
        if not all((q,k) in pages for k in keys):continue
        x=pd.concat({k:pages[q,k] for k in keys},axis=1,join="inner")
        if x.empty:
            row["status"]="empty"
            continue
        last=x.index.max()
        prev=last-pd.Timedelta(weeks=13)
        age=(q.end_time.normalize()-last).days
        row.update(latest=last.date(),age=age)
        if age>14 or prev not in x.index:
            row["status"]="stale_or_missing"
            continue
        row.update(previous=prev.date(),status="no_eligible_rate")
        if str(q) not in rates.index:continue
        m,y=series(q,"DGS2",survey/f"{q}-DGS2.csv")
        assert m["sha256"]==rates.loc[str(q),"sha256"] and m["status"]=="OK"
        t=y.index.get_indexer([prev,last],method="pad",tolerance=pd.Timedelta(days=7))
        if min(t)<0:continue
        r=np.log(x.loc[last]/x.loc[prev])
        s=q.end_time.normalize()
        row.update(status="matched",rate_start=y.index[t[0]].date(),rate_end=y.index[t[1]].date(),
            shock=r.ABCOMPN-r.COMPAPER,finance=r.FINCPN-r.COMPAPER,total=np.log(x.loc[last].sum()/x.loc[prev].sum()),
            asset=r.ABCOMPN,nonfin=r.COMPAPER,short=y.iloc[t[1]]-y.iloc[t[0]])
        if s in survey_data.index:row.update(supply=survey_data.at[s,"supply"],demand=survey_data.at[s,"demand"])
    return pd.DataFrame(out)
if __name__=="__main__":
    for n in (333,334):Path(f"r{n}").mkdir(exist_ok=True)
    table,pages=collect()
    write(table,"r333/vintages.csv")
    rev=revisions(pages)
    write(rev,"r333/revisions.csv")
    p=panel(pages)
    p.to_csv(".local/r334.csv",index=False)
    write(p[["quarter","cutoff","status","latest","previous","age","rate_start","rate_end"]],"r334/visibility.csv")
    print(table.groupby(["series","status"]).size())
    print(rev.groupby("series")[["n","changed","last_rev"]].sum())
    print(p.status.value_counts(),p.supply.count())
