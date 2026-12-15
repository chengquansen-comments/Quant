"""US-CPI-ASSETS: prove market window membership before any predictive comparisons."""
from turn422 import pd,np,out,corr
from weekly541 import assets
import exchange_calendars as xc
def read():
    cal=pd.read_csv("sources838.csv").set_index("economic")
    cal.index=pd.PeriodIndex(cal.index,freq="M")
    cal["day"]=pd.to_datetime(cal.url.str.extract(r"cpi_(\d{8})\.htm",expand=False),format="%m%d%Y")
    assert (cal.day.dt.to_period("M")==cal.index+1).all() and cal.day.is_unique
    assert cal.index.equals(pd.period_range("2014-01","2026-10",freq="M").difference([pd.Period("2025-10")]))
    x=pd.read_csv("r825/predictions.csv",index_col="origin")
    y=pd.read_csv("r827/predictions.csv",index_col="origin").query("lead==0")
    assert x.index.equals(y.index)
    x["core_error"]=y.y-y.Cx
    x["core_actual"]=y.y
    x["update"]=x.Cx-x.C
    x["err"]=x.y-x.C
    x["errx"]=x.y-x.Cx
    x.index=pd.PeriodIndex(x.index,freq="M")
    a=cal.join(x)
    a["has_forecast"]=a.Cx.notna()
    out(a[["url","day","has_forecast"]].reset_index(),"r838/calendar.csv")
    a=a[a.has_forecast].copy()
    out(a[["day","C","Cx","update","err","errx","core_error"]].reset_index(),"r839/news.csv")
    rows=[]
    for tag,v in [("all",a),("ex",a[(a.index.year<2020)| (a.index.year>2021)])]:
        for item in ["err","errx","core_error","core_actual"]:
            rows.append(dict(period=tag,other=item,n=len(v),same=(v["update"]*v[item]>0).sum(),
                       rank=v["update"].rank().corr(v[item].rank()),mae=v[item].abs().mean()))
    out(pd.DataFrame(rows),"r839/compare.csv")
    return a
def markets(m,a,crypto):
    if crypto:
        idx=pd.date_range("2014-10-01","2026-12-31")
        close=idx.tz_localize("UTC")+pd.Timedelta(hours=20)
    else:
        raw=xc.get_calendar("XNYS").schedule.loc["2014-10-01":"2026-12-31"]
        idx=raw.index.tz_localize(None)
        close=pd.DatetimeIndex(raw.close)
    rows=[]
    for k,price in m.items():
        mixed=k in ["ALT","BTC_ALT"]
        y=price.reindex(idx).to_numpy()
        seam=idx.searchsorted(pd.Timestamp("2025-09-04"))
        def valid(i,j):
            return 0<=i<j<len(y) and np.isfinite(y[i:j+1]).all() and not (mixed and i<seam<=j)
        def ret(i,j):return 100*(y[j]-y[i]) if valid(i,j) else np.nan
        def log_rms(i,j):return np.log(np.sqrt(np.mean(np.diff(y[i:j+1])**2))) if valid(i,j) else np.nan
        for t,v in a.iterrows():
            # First close AFTER the economic month; historical inputs only through penultimate close.
            i=idx.searchsorted((t+1).start_time)
            last=i-2
            j=idx.get_indexer([v.day])[0]
            if j>=0:assert i<=j and idx[j]==v.day
            region=("two" if i<seam else "three") if mixed else "full"
            q=dict(asset=k,region=region,t=t,day=v.day.date(),first=close[i],fifth_return_end=close[i+5],
                  previous=close[last],release_close=close[j] if j>=0 else None,
                  reach_day=(i+5>=j) if j>=0 else None,overlap=(i<j<=i+5) if j>=0 else None,
                  mature=t+2,past=ret(last-5,last),past20=ret(last-20,last),risk=log_rms(last-5,last),
                  forward=ret(i,i+5),forward_risk=log_rms(i,i+5),before=None,on_date=None,later=None)
            if j>=0:
                q.update(before=ret(i,j-1),on_date=ret(j-1,j),later=ret(j,j+5))
            if mixed:
                # Any fitted row must belong wholly to one basket regime.
                if i-22<seam<=i+5:
                    q.update(forward=np.nan,forward_risk=np.nan)
                if j>=0 and i-22<seam<=j+5:q.update(before=None,on_date=None,later=None)
            rows.append(q)
    return pd.DataFrame(rows)
def associations(z):
    coverage=[];pre=[];after=[]
    for (k,r),g in z.groupby(["asset","region"]):
        x=g.dropna(subset=["past","past20","risk","forward","forward_risk"])
        y=g.dropna(subset=["past20","on_date"])
        coverage.append(dict(k=k,regime=r,origins=len(g),fixed=len(x),first=x.t.min(),last=x.t.max(),same_day=len(y),
            overlaps=x.overlap.sum(),absent_calendar=g.release_close.isna().sum(),post=g.later.count()))
        for target in ["forward","forward_risk"]:
            v=x.copy()
            if target=="forward_risk":v["update"]=v["update"].abs()
            d=v[["update",target,"past","past20","risk","C","hold"]]
            if len(d)>=10:pre.append(dict(k=k,regime=r,target=target,n=len(d),raw=corr(d,0),controlled=corr(d,1)))
        for term in ["err","errx","core_error"]:
            d=y[[term,"on_date","update","past20"]]
            if len(d)>=10:after.append(dict(k=k,regime=r,term=term,n=len(d),raw=corr(d,0),controlled=corr(d,1)))
    out(pd.DataFrame(coverage),"r840/coverage.csv")
    out(pd.DataFrame(pre),"r841/forward.csv")
    out(pd.DataFrame(after),"r842/response.csv")
def run():
    a=read()
    coin,etf=assets()
    y=pd.concat([markets(coin,a,True),markets(etf,a,False)],ignore_index=True)
    f=y.join(a[["update","err","errx","core_error","C","hold"]],on="t")
    out(f,"r840/markets.csv")
    associations(f)
if __name__=="__main__":run()
