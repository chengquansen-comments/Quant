"""ACTIVITY-BREADTH 1.0. Public information dates, not construction dates."""
from macro1055 import pd,np,out,Path,history,move
from books1034 import read,root
def dates():
    raw=pd.read_csv("r1232/eligible.csv",parse_dates=["release_date"])
    a=raw[raw.count_ok&raw.negative.gt(0)].copy()
    a["share"]=a.positive/a.signed
    a["better"]=a.improved/a.moving
    a["healing"]=a.improved_still_negative/a.negative
    a["min_denom"]=a.negative
    assert a.healing.between(0,1).all()
    a["origin"]=a.release_date.dt.to_period("M")
    a["repeat"]=a.origin.duplicated()
    out(a[["month","release_date","origin","share","better","healing","negative","improved_still_negative","repeat"]],"r1236/share.csv")
    jobs=pd.read_csv("r1035/revisions.csv",index_col="period")
    days=pd.read_csv("r1034/calendar.csv",index_col="period").day
    days.loc["2026-10"]="2026-11-06"
    jobs["day"]=pd.to_datetime(days)
    # The September 2025 report was delayed. Do not substitute the later revised value.
    jobs.loc[~jobs.valid,"first"]=np.nan
    jobs=jobs[jobs.day.notna()].sort_values("day")
    prices=pd.read_csv("r1073/states.csv",parse_dates=["day"]).query("axis=='P' and credit==2 and source=='released'")[["day","value"]]
    z=pd.read_csv("r1098/readings.csv").query("k=='P' and day=='2026-11-10'").iloc[0]
    prices.loc[len(prices)+100000]=[pd.Timestamp(z.day),z.reading]
    ip=history("ipt");p=history("pcpi")
    g17=pd.read_csv("g17dates1060.csv").dropna()
    # The first of the December pair has no separate monthly-vintage file.
    g17=g17[g17.actual.str.len()==10].copy();g17["day"]=pd.to_datetime(g17.actual)
    g17=pd.concat([g17,pd.DataFrame([dict(day=pd.Timestamp("2025-12-03"),publication_month=None),
                                     dict(day=pd.Timestamp("2025-12-23"),publication_month="2025-12")])]).sort_values("day")
    rows=[];labels=[]
    for q in a.to_dict("records"):
        t=q["origin"];day=q["release_date"]
        payroll=jobs[jobs.day<=day].iloc[-1]
        price=prices[prices.day<=day].sort_values("day").iloc[-1]
        latest=g17[g17.day<=day].iloc[-1]
        v=latest.publication_month
        info=dict(origin=t,release=day,month=q["month"],level=q["index"],ma3=q["ma3"],avail=q["indicators_available"],
           healing=q["healing"],share=q["share"],better=q["better"],delay=q["delay"],denom=q["negative"],repeat=q["repeat"],
           payroll=payroll["first"],payroll_day=payroll.day,cpi=price.value,price_day=price.day,industrial_day=latest.day)
        for h in [1,3]:
            info["ip"+str(h)]=move(ip,pd.Period(v),pd.Period(v)-1,h) if pd.notna(v) else np.nan
        rows.append(info)
        for k,frame in [("I",ip),("P",p)]:
            for h in [1,3,6,12]:
                due=t+h+2
                value=move(frame,t+h+1,t+h,h) if due<=pd.Period("2026-11") else np.nan
                labels.append(dict(release=day,asset=k,h=h,start=(t+1).start_time,end=(t+h).end_time.normalize(),
                       mature=due.end_time.normalize(),edition=t+h+1,y=value))
    d=pd.DataFrame(rows)
    assert all((d[c]<=d.release).all() for c in ["industrial_day","price_day","payroll_day"])
    out(d,"r1237/inputs.csv")
    out(pd.DataFrame(labels),"r1238/labels.csv")
    print(len(d),d.isna().sum()[lambda x:x>0])
if __name__=="__main__":dates()
