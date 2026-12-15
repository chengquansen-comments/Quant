from clock51 import matrix,prices,pd,np,Path,write
from notices307 import notices
from policy35 import schedule
def utc(d,h,m):
    return (d+pd.Timedelta(hours=h,minutes=m)).tz_localize("America/New_York").tz_convert("UTC").tz_localize(None)
def build():
    matrix()
    ix=prices["BTC20USDT"].index[:-1]
    f=pd.DataFrame(index=ix)
    start=ix+pd.Timedelta(hours=20)
    end=start+pd.Timedelta(days=1)
    n=notices()[["name","day","target"]]
    e=pd.read_csv("r311/next.csv",parse_dates=["published","announced"]).rename(columns={"published":"day","announced":"target"})
    n=pd.concat([n,e[n.columns]])
    for name in ["jobs","cpi"]:
        v=n[n.name==name].sort_values("day")
        t=v.day.searchsorted(ix,side="left")-1
        assert t.min()>=0 and (v.day.iloc[t].values<ix).all()
        stamp=utc(pd.DatetimeIndex(v.target.iloc[t]),8,30)
        ok=(stamp>start)&stamp.notna()
        f[name]=np.where(ok,(stamp<=end).astype(float),np.nan)
        f[name+"_stamp"]=stamp
        assert not pd.Series(stamp[ok&(stamp<=end)]).duplicated().any()
    f["known"]=f[["jobs","cpi"]].notna().all(axis=1)
    f["event"]=f[["jobs","cpi"]].max(axis=1,skipna=False)
    f["real"]=end.normalize().isin(n.day)
    f["end"]=end.normalize()
    fed=utc(schedule(),14,0)
    assert (fed.hour<=20).all()
    f["fed"]=end.isin(fed.normalize()+pd.Timedelta(hours=20)).astype(float)
    f["two"]=f.end.le("2025-09-04")
    return f
if __name__=="__main__":
    Path("r341").mkdir(exist_ok=True)
    a=build()
    rows=[]
    for (stage,y),t in a.groupby(["two",a.end.dt.year]):
        rows.append(dict(phase="two" if stage else "three",year=y,n=len(t),eligible=t.known.sum(),unknown=(~t.known).sum(),
            weekends=(t.known&t.end.dt.dayofweek.ge(5)).sum(),pre=t.event.sum(),
            expected_and_real=(t.event.eq(1)&t.real).sum(),unexpected=(t.real&t.event.eq(0)).sum(),
            real_unknown=(t.real&t.event.isna()).sum(),same_fed=(t.fed.eq(1)&t.event.eq(1)).sum()))
    b=pd.DataFrame(rows)
    write(b,"r341/known.csv")
    print(b.to_string(index=False))
