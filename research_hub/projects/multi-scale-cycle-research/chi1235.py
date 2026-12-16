"""Align public activity dates with other reports. No backfill of an unpublished vintage."""
from chi1231 import pd,np,out,root
def timing():
    raw=pd.read_csv("r1231/raw.csv",parse_dates=["release_date","as_of_date"])
    assert set(raw.loc[~raw.valid,"month"])=={"2022-11","2025-12","2018-12"}
    a=raw[raw.valid].sort_values("release_date").copy()
    a.month=pd.PeriodIndex(a.month,freq="M")
    a=a.set_index("month")
    assert a.index.is_unique and a.index.is_monotonic_increasing and a.release_date.is_unique
    assert abs(a.mean_gap).max()<=.0001
    a["parts_ok"]=a.sum_gap.abs()<=.0003
    a["signed"]=a.positive+a.negative
    a["moving"]=a.improved+a.deteriorated
    a["count_ok"]=(a.signed.between(1,85)&a.moving.between(1,85)&
         a.improved_still_negative.between(0,a.improved)&(a.improved_still_negative<=a.negative)&
         ((a.improved-a.improved_still_negative)<=a.positive+85-a.signed))
    a["rec_days"]=(a.release_date-a.as_of_date).dt.days
    a["delay"]=(a.release_date-a.index.end_time.normalize()).dt.days
    assert min(a.rec_days)>=0 and min(a.delay)>0
    out(a.reset_index(),"r1232/eligible.csv")
    out(a.groupby("archive").agg(n=("release_date","size"),day_lag=("rec_days","median"),
              complete_breadth=("count_ok","sum"),all_components=("parts_ok","sum"),
              n_available=("indicators_available","count"),fewest=("indicators_available","min"),
              most=("indicators_available","max"),median=("indicators_available","median")).reset_index(),"r1232/support.csv")
    return a
def run():
    x=timing()
    current=pd.read_csv(root/"cfnai-data-series-csv.csv")
    current.index=pd.PeriodIndex(current.Date.str.replace("/","-"),freq="M")
    x["recent_level"]=current.CFNAI
    x["recent_ma"]=current.CFNAI_MA3
    x["month_matched"]=x.index.to_series().shift().eq(x.index-1)
    x["rev"]=x.index_prior-x["index"].shift()
    x["prev_release"]=x.release_date.shift()
    x["ma_revision"]=x.ma3_prior-x.ma3.shift()
    x["reversed"]=(x.index_prior*x["index"].shift()<0)
    x["reversed_ma"]=(x.ma3_prior*x.ma3.shift()<0)
    r=x[x.month_matched]
    out(r.reset_index()[["month","release_date","prev_release","revision_reason","rev","ma_revision","reversed","reversed_ma"]],
                    "r1233/revisions.csv")
    out(r.groupby("revision_reason",dropna=False).agg(n=("rev","size"),revision=("rev",lambda v:v.abs().median()),
              flip=("reversed","sum"),moving_flip=("reversed_ma","sum")).reset_index(),"r1233/reasons.csv")
    first=x["index"].reindex(pd.period_range(x.index.min(),x.index.max(),freq="M"))
    x["chain"]=first.rolling(3,min_periods=3).mean()
    x["prior_release_month"]=x.prev_release.dt.to_period("M")
    inputs=[]
    g=pd.read_csv("g17dates1060.csv",index_col=0)
    c=pd.concat([pd.read_csv("cpi1072.csv"),pd.read_csv("r156/releases.csv").query("name=='cpi'")]).drop_duplicates("period")
    c=c.set_index("period").day
    jobs=pd.read_csv("r1034/calendar.csv",index_col="period").day
    fed=pd.DatetimeIndex(pd.read_csv("r690/actions.csv",parse_dates=["date"]).date)
    cr=pd.read_csv("r1003/calendar.csv",parse_dates=["known"]).set_index("quarter")
    extra=pd.read_csv("latest1097.csv",parse_dates=["day"])
    jobs.loc["2026-10"]="2026-11-06"
    c.loc["2026-10"]=str(extra[extra.axis.eq("P")].day.min().date())
    survey=pd.concat([cr.known,extra[extra.axis.eq("C")].day+pd.Timedelta(days=1)]).dropna()
    fed=fed.append(pd.DatetimeIndex(extra[extra.axis.eq("M")&extra.primary.eq(4)].day))
    for t,v in x.iterrows():
        anchor=v.release_date
        ip=g.at[str(t+1),"actual"]
        if str(t)=="2025-09":ip="2025-12-03"
        if str(t)=="2025-11":ip="2025-12-23"
        if isinstance(ip,str) and "|" in ip:ip=None
        info=dict(month=t,date=anchor)
        for lab,d in [("industrial",ip),("cpi",c.get(str(t))),("jobs",jobs.get(str(t)))]:
            delta=(anchor-pd.Timestamp(d)).days if pd.notna(d) else np.nan
            info[lab]=delta
        info["last_move"]=fed[fed<=anchor].max() if anchor<=fed.max() else pd.NaT
        info["survey"]=survey[survey<=anchor].max()
        inputs.append(info)
    dates=pd.DataFrame(inputs)
    out(dates,"r1234/arrivals.csv")
    summary=[]
    for k in ["jobs","cpi","industrial"]:
        u=dates[k]
        summary.append(dict(announcement=k,n=u.count(),before=sum(u>0),same=sum(u==0),later=sum(u<0),missing=u.isna().sum(),median=u.median()))
    out(pd.DataFrame(summary),"r1234/coverage.csv")
    out(x.reset_index()[["month","release_date","index","ma3","chain","recent_level","recent_ma","indicators_available","delay"]],
               "r1235/levels.csv")
    print(len(r),sum(r.reversed),sum(r.reversed_ma),sum(x.ma3*x.chain<0),x.chain.count(),sum(x.ma3*x.recent_ma<0))
if __name__=="__main__":run()
