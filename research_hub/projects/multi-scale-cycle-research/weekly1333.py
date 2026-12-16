"""WEEKLY-CREDIT-RELEASE 1.0. Rebuild and compare weekly and month-end vintage clocks."""
from get1331 import root,pd,Path,validate,types,hashlib
from financial1275 import registry,snapshot
from turn422 import np,out
names=["credit","risk"]
def panel():
    calendar=pd.read_csv("r1331/calendar.csv",parse_dates=["version"])
    d=pd.read_csv("r1331/registry.csv")
    data={};rows=[]
    for j,k in enumerate(types):
        x={}
        dates=pd.DatetimeIndex(calendar[calendar.series==k].version)
        assert dates.is_unique and dates.is_monotonic_increasing
        if j:assert dates.equals(saved)
        saved=dates
        for q in d[d.series.eq(k)].to_dict("records"):
            if q["status"]!="ok":continue
            b=(root/q["file"]).read_bytes()
            assert hashlib.sha256(b).hexdigest()==q["sha256"]
            frame=validate(b,q)
            for col in frame:
                t=pd.to_datetime(col.rsplit("_",1)[-1],format="%Y%m%d")
                assert t not in x and t in dates
                x[t]=frame[col].dropna()
        for t in dates:
            v=x.get(t)
            if v is None:
                rows.append(dict(axis=names[j],version=t,status="missing"));continue
            e=v.index[-1]
            age=(t-e).days
            complete=pd.date_range(end=e,periods=14,freq="W-FRI").isin(v.index).all()
            rows.append(dict(axis=names[j],version=t,status="ok" if complete else "weekly_gap",start=v.index[0],end=e,
                 calendar_day=t.dayofweek,age=age,n=len(v),level=v[e],four=v[e]-v.get(e-pd.Timedelta(weeks=4),np.nan),
                 thirteen=v[e]-v.get(e-pd.Timedelta(weeks=13),np.nan)))
        data[names[j]]=x
    return data,dates,pd.DataFrame(rows)
def compare(data,dates):
    log=[]
    reports=registry()
    for item in reports[reports.series.isin(types)&reports.status.eq("ok")].itertuples():
        t=pd.Timestamp(item.date);k=names[types.index(item.series)]
        i=dates.searchsorted(t,side="right")-1
        assert i>=0
        pub=dates[i];info=dict(origin=t,axis=k,release=pub,lag=(t-pub).days)
        if pub not in data[k]:
            log.append(dict(**info,status="no_week"));continue
        a=snapshot(item)
        b=data[k][pub]
        z=pd.concat([a.rename("month"),b.rename("week")],axis=1,sort=True).dropna()
        delta=(z.month-z.week).abs()
        log.append(dict(**info,status="ok",n=len(z),extra=len(a)-len(z),same_end=a.index[-1]==b.index[-1],
            maxdiff=delta.max(),differences=(delta>1e-9).sum()))
    out(pd.DataFrame(log),"r1331/month_check.csv")
def first(data,dates,t,u):
    # A gap in observed releases is not permission to guess which was first.
    for pub in dates[dates.searchsorted(t,side="right"):]:
        if pub not in data:return None,"missing_vintage"
        if data[pub].index[-1]>=u:return pub,"ok"
    return None,"not_yet"
def monthly(data,dates):
    calendar=pd.read_csv("r1325/labels.csv",parse_dates=["origin","known_week","end","mature","start"])
    old=pd.read_csv("r1326/decomposition.csv",parse_dates=["origin"]).query("axis=='credit'").set_index(["origin","w","h"])
    x=data["credit"]
    rows=[]
    actual=pd.read_csv("r1332/actual.csv",parse_dates=["origin","end"]).query("series=='NFCICREDIT'").set_index("origin").end
    for item in calendar.itertuples():
        day=item.origin;u=item.end
        info=dict(origin=day,known_week=item.known_week,h=item.h,w=item.w,start=item.start,end=u,
                    timing=item.timing,monthly_status=item.state,month_version=item.mature)
        if actual[day]>=u:
            rows.append(dict(**info,status="already_known"));continue
        pub,why=first(x,dates,day,u)
        if pub is None:
            rows.append(dict(**info,status=why));continue
        series=x[pub]
        info.update(version=pub,pub_days=(pub-day).days,newest=series.index[-1],extra_weeks=(series.index[-1]-u).days//7)
        if not pd.date_range(item.start,u,freq="W-FRI").isin(series.index).all():
            rows.append(dict(**info,status="missing_grid"));continue
        v=series[u]-series[item.start]
        info.update(first=v,positive=int(v>1e-10))
        if item.state=="ok":
            later=old.loc[(day,item.w,item.h)]
            assert pub<=item.mature
            info.update(late=later.value,change=later.value-v,opposite=int((v>1e-10)!=bool(later.y)),lag=(item.mature-pub).days)
        rows.append(dict(**info,status="ok"))
    z=pd.DataFrame(rows)
    out(z,"r1332/first.csv")
    q=z[z.status.eq("ok")]
    a=q.groupby(["w","h"]).agg(n=("origin","size"),economic_future=("timing",lambda v:v.eq("future").sum()),
        bundled=("extra_weeks",lambda a:a.gt(0).sum()),days=("pub_days","median"),paired=("lag","count"),
        delayed=("lag","median"),different=("opposite","sum"),mean_revision=("change",lambda a:a.abs().mean())).reset_index()
    out(a,"r1333/monthly.csv")
    print(a.round(5).to_string(index=False))
def run():
    x,dates,d=panel()
    out(d,"r1331/versions.csv")
    compare(x,dates)
    monthly(x,dates)
if __name__=="__main__":run()
