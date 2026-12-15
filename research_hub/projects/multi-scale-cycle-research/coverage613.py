"""Check release dates and joint support only. No blending different base years."""
from ecb613 import series,path,base,pd,Path,put,hashlib
from turn422 import out
import json,numpy as np
def extract(code):
    x=pd.read_csv(path(code),low_memory=False)
    assert x.KEY.eq("RTD."+series[code]).all() and set(x.ACTION)<=set(["Delete","Replace"])
    x["month"]=pd.PeriodIndex(x.TIME_PERIOD.str.replace("-",""),freq="Q")
    x["date"]=pd.to_datetime(x.VALID_FROM.fillna(x.VALID_TO),utc=True).dt.tz_convert(None)
    assert x.date.notna().all()
    return x
def eligible(code):
    x=extract(code)
    z=x[x.ACTION.eq("Replace")].copy()
    assert not z.duplicated(["date","month"]).any()
    assert z.OBS_VALUE.notna().all()
    last=z.date.max()
    rows=[]
    for q in pd.period_range("2001Q1","2026Q3",freq="Q"):
        a=z[(z.date>=q.start_time)&(z.date<=q.end_time)&z.month.between(q-5,q-1)&z.OBS_VALUE.gt(0)]
        c=a.groupby("date").size()
        d=c[c==5]
        if len(d):
            chosen=d.index[-1]
            b=a[a.date==chosen].sort_values("month")
            dates=set(b.month)
            deleted=x[x.ACTION.eq("Delete")&(x.date>chosen)&(x.date<=q.end_time)&x.month.isin(dates)]
            valid=len(deleted)==0
            row=dict(q=q,series=code,n_candidates=len(d),date=chosen,valid=valid,
                 flags="".join(b.OBS_STATUS),later_delete=len(deleted))
            if valid:row["values"]=b.OBS_VALUE.to_numpy()
        else:row=dict(q=q,series=code,n_candidates=0,valid=False)
        rows.append(row)
    return rows
def run():
    registry=[];meta={};summary=[]
    for code in series:
        x=extract(code)
        a=eligible(code)
        t=pd.DataFrame(a)
        registry+=t.drop(columns=["values"],errors="ignore").to_dict("records")
        complete=t.valid.rolling(4).sum().eq(4)
        meta[code]=dict(sha256=hashlib.sha256(path(code).read_bytes()).hexdigest(),
               url=base+series[code]+"?"+("startPeriod=1999-Q1&" if code=="JP" else "")+"includeHistory=true&format=csvdata")
        summary.append(dict(code=code,records=len(x),earliest=x.date.min(),latest=x.date.max(),
               replacements=x.ACTION.eq("Replace").sum(),deletions=x.ACTION.eq("Delete").sum(),
               snapshots=t.valid.sum(),paths=complete.sum()))
    out(pd.DataFrame(registry),"r613/calendar.csv")
    out(pd.DataFrame(summary),"r613/coverage.csv")
    f=Path("r613/inputs.json")
    if f.exists():assert json.loads(f.read_bytes())==meta
    else:put(f,meta)
    print(summary)
if __name__=="__main__":run()
