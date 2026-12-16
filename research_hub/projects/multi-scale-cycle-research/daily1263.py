"""CALENDAR-RISK 1.0. Change only the dates used to estimate the historical log offset."""
from implied1255 import pd,np,out,Path,markets,sha256
import gzip
from update import read
keys=["daily","monthly","reports"]
def build():
    old=pd.read_csv(".local/vol1254.csv",parse_dates=["day","origin","end","mature"]).query("regime=='fast' and mode=='base'")
    past=pd.read_csv("r1243/events.csv",parse_dates=["day"])
    path=Path(".local/VIX.csv")
    assert sha256(path.read_bytes()).hexdigest()==read("r1254/inputs.json")["sha256"]
    v=pd.read_csv(path,index_col=0,parse_dates=True).CLOSE
    m=next(x for k,x in markets() if k=="Market")
    ix=m.index
    day=ix[(ix>=pd.Timestamp("2001-04-01"))&(ix<=pd.Timestamp("2026-07-31"))]
    start=ix.get_indexer(day)+1
    date=pd.DataFrame(dict(day=day,origin=ix[start],first=~day.to_period("M").duplicated(),dow=day.dayofweek,
               cfnai=day.isin(past.day),qualified=day.isin(past[past.valid_input].day)))
    date["jobs"]=date.day.isin(pd.read_csv("r1034/calendar.csv",parse_dates=["day"]).day)
    g17=pd.read_csv("g17dates1060.csv").actual.dropna().str.split("|",regex=False).explode()
    date["ip"]=date.day.isin(pd.to_datetime(g17))
    cpi=pd.concat([pd.read_csv("cpi1072.csv"),pd.read_csv("r156/releases.csv").query("name=='cpi'")])
    date["cpi"]=date.day.isin(pd.to_datetime(cpi.day))
    date["fed"]=date.day.isin(pd.read_csv("r289/clock.csv",parse_dates=["Date"]).Date)
    date["other"]=date[["jobs","ip","cpi","fed"]].any(axis=1)
    for mode,side in [("prior","left"),("close","right")]:
        j=v.index.searchsorted(day,side=side)-1
        date[mode]=np.log(v.iloc[j].values/np.sqrt(252))
        date[mode+"_day"]=v.index[j]
    assert (date.prior_day<date.day).all() and (date.close_day<=date.day).all()
    out(date,"r1261/dates.csv")
    missing=past[~past.day.isin(day)&past.day.between(day.min(),day.max())]
    out(missing[["day","period","valid_input"]],"r1261/holiday.csv")
    out(date.groupby(["cfnai","qualified","other"]).size().rename("n").reset_index(),"r1261/counts.csv")
    returns=m.diff().to_numpy();squares=np.cumsum(np.nan_to_num(returns)**2)
    history=[]
    for h in [5,21,30,63,126,252]:
        if h==30:
            cutoff=ix[start]+pd.Timedelta(days=30);finish=ix.searchsorted(cutoff,side="right")-1
        else:
            finish=start+h;cutoff=ix[np.minimum(finish,len(ix)-1)]
        valid=(finish<len(ix))&(cutoff+pd.Timedelta(days=94)<pd.Timestamp("2026-12-16"))
        a=date[valid].copy()
        stop=finish[valid];begin=start[valid]
        a["h"]=h;a["end"]=ix[stop];a["mature"]=cutoff[valid]+pd.Timedelta(days=94)
        a["truth"]=.5*np.log((squares[stop]-squares[begin])/(stop-begin))
        anchor=old[old.h==h]
        comp=a.merge(anchor,on="day",suffixes=("","_old"))
        assert comp.qualified.all() and (comp.end==comp.end_old).all()
        assert max(abs(comp[k]-comp[k+"_old"]).max() for k in ["truth","prior","close"])<1e-8
        for tag,g in [("daily",a.copy()),("monthly",a[a["first"]]),("reports",anchor)]:
            o=a.origin.to_numpy(dtype="datetime64[ns]");mature=g.mature.to_numpy(dtype="datetime64[ns]")
            assert g.mature.is_monotonic_increasing
            n=np.searchsorted(mature,o,side="left")
            a["count_"+tag]=n
            take=n>=60
            assert (mature[n[take]-1]<o[take]).all()
            a["last_"+tag]=pd.to_datetime(np.where(take,mature[np.maximum(n-1,0)],np.datetime64("NaT")))
            for version in ["prior","close"]:
                x=g[version].to_numpy();y=g.truth.to_numpy()
                def average(data):return np.r_[0,np.cumsum(data)][n]/np.maximum(1,n)
                xm=average(x);ym=average(y)
                beta=(average(x*y)-xm*ym)/np.maximum(1.e-12,average(x*x)-xm*xm)
                test=a[version].to_numpy()
                a[tag+"_"+version]=np.where(take,ym+test-xm,np.nan)
                a[tag+"_slope_"+version]=np.where(take,ym+beta*(test-xm),np.nan)
        history.append(a.dropna())
    z=pd.concat(history,ignore_index=True)
    q=pd.read_csv("r1256/paths.csv.gz",parse_dates=["day"]).query("sample=='all' and mode=='base' and regime=='fast' and vintage=='prior'")
    b=z.merge(q,on=["day","h"],suffixes=("","_q"))
    assert b.qualified.all() and abs(b.reports_prior-b.bias).max()<1e-8
    path=Path("r1262/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(z.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    print(len(z),len(b),len(missing))
    g=z[z.qualified]
    out(g[["day","h","truth","prior","daily_prior","monthly_prior","reports_prior","count_reports"]],"r1263/shared.csv")
if __name__=="__main__":build()
