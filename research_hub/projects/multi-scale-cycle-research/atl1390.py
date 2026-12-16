"""GDP-NOW-FIRST 1.0. Verify the first available GDP quarter and the public forecaster history separately."""
from atl_archive import dates,root,parse,hashlib,Path,pd,np,out
def series():
    manifest=pd.read_csv("r1387/registry.csv")
    books={}
    for code,g in manifest.groupby("series"):
        v={}
        for job in g.to_dict("records"):
            b=(root/job["file"]).read_bytes()
            assert hashlib.sha256(b).hexdigest()==job["sha256"]
            x=parse(b,job)
            for column in x:
                t=pd.to_datetime(column.split("_")[-1],format="%Y%m%d")
                assert t not in v
                a=x[column].dropna()
                a.index=a.index.to_period("Q")
                assert a.index.is_unique and np.isfinite(a.to_numpy()).all()
                v[t]=a
        assert sorted(v)==list(pd.to_datetime(dates(code)))
        books[code]=v
    return books
def actual(g):
    rows=[];last=None
    for day,x in sorted(g.items()):
        q=x.index[-1]
        assert q<day.to_period("Q") and (q-1) in x.index
        assert last is None or q>=last
        y=100*((x[q]/x[q-1])**4-1)
        rows.append(dict(edition=day,quarter=str(q),level=x[q],previous=x[q-1],annualized=y,first=q!=last))
        last=q
    z=pd.DataFrame(rows)
    out(z,"r1387/gdp.csv")
    a=z[z["first"]].copy()
    x=pd.read_csv("r1386/quarters.csv",parse_dates=["tracking","record","last_date"])
    q=x.merge(a,on="quarter",validate="one_to_one",how="left")
    f=pd.read_csv("r412/revisions.csv").rename(columns={"first":"philly"})
    q=q.merge(f[["quarter","philly"]],on="quarter",validate="one_to_one",how="left")
    q["track_gap"]=(q.tracking-q.edition).dt.days
    q["record_gap"]=(q.record-q.edition).dt.days
    q["calculation_gap"]=q.annualized-q.actual
    q["philly_gap"]=q.annualized-q.philly
    q["date_buffer"]=(q.edition-q.last_date).dt.days
    out(q,"r1388/first.csv")
    print("first quarter audit",len(q),q[["track_gap","record_gap","calculation_gap","philly_gap","date_buffer"]].agg(["min","max"]))
    return a
def public(g,a):
    rows=[]
    previous=None;old=None
    for day,x in sorted(g.items()):
        q=x.index[-1]
        prev=x.get(q-1,np.nan)
        rows.append(dict(day=day,quarter=str(q),estimate=x[q],prev_quarter=prev,change=x[q]-old if q==previous else np.nan,
                   switched=q!=previous,quarter_end=q.end_time.normalize(),before_end=day<=q.end_time.normalize()))
        old=x[q];previous=q
    p=pd.DataFrame(rows).merge(a[["quarter","edition","annualized"]],on="quarter",how="left",validate="many_to_one")
    p["days"]=(p.edition-p.day).dt.days
    p["eligible"]=p.edition.isna()|p.days.gt(0)
    p["ended"]=p.edition.notna()
    out(p,"r1387/nowcasts.csv")
    print("ordered_quarters",(pd.PeriodIndex(p.quarter,freq="Q").is_monotonic_increasing))
    t=pd.read_csv(".local/tracking1386.csv",parse_dates=["day"])
    w=p.merge(t[["day","quarter","now"]],on=["day","quarter"],how="outer",indicator=True,validate="one_to_one")
    w["gap"]=w.estimate-w.now
    w["status"]=np.select([w._merge.eq("left_only"),w._merge.eq("right_only"),w.gap.abs().le(.00005001)],
                  ["public_only","workbook_only","rounding"],default="value_diff")
    out(w[["day","quarter","status","gap"]],"r1389/mapping.csv")
    out(w.groupby(["quarter","status"]).size().rename("n").reset_index(),"r1389/groups.csv")
    schedule=pd.read_csv("r1386/schedule.csv",parse_dates=["day"])
    schedule["alfred_day"]=schedule.day.isin(p.day)
    out(schedule,"r1389/calendar.csv")
    print(w.status.value_counts(),p.groupby(["eligible","ended"]).size())
    return p
def overlap(p):
    x=p.copy()
    us=pd.read_csv("r1073/states.csv",parse_dates=["day"]).query("credit==2 & valid==True")
    for k in ["I","P","M","C"]:
        u=us[us.axis.eq(k)].sort_values("day")
        x[k+"_same"]=x.day.isin(u.day)&x.day.le(u.day.max())
        x[k+"_coverage"]=x.day.between(u.day.min(),u.day.max())
        idx=u.day.searchsorted(x.day,side="left")-1
        v=u.iloc[idx].reset_index(drop=True)
        x[k+"_prior"]=v.day.where(x[k+"_coverage"])
        assert (x.loc[x[k+"_coverage"],k+"_prior"]<x.loc[x[k+"_coverage"],"day"]).all()
    credit=pd.read_csv("r1331/calendar.csv",parse_dates=["version"]).query("series=='NFCICREDIT'")
    x["B_same"]=x.day.isin(credit.version)
    x["B_coverage"]=x.day.between(credit.version.min(),credit.version.max())
    x["changes"]=np.sign(x.change)
    x["in_prices"]=x.day.between("2016-10-13","2026-10-20")
    x["in_crypto"]=x.day.between("2017-08-17","2026-10-19")
    out(x,"r1390/calendar.csv")
    out(x.groupby(["quarter","changes"],dropna=False).size().rename("n").reset_index(),"r1390/support.csv")
    eligible=x[x.eligible&x.change.notna()]
    print(eligible.changes.value_counts())
    print(eligible[[k+"_same" for k in "IPMCB"]].sum())
def run():
    g=series()
    a=actual(g["GDPC1"])
    p=public(g["GDPNOW"],a)
    overlap(p)
if __name__=="__main__":run()
