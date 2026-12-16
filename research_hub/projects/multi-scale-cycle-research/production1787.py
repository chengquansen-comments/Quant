"""EA-PIPELINE 1.0. Producer release dates, not reference months, define the forecasting origins."""
from early1641 import pd,np,out,Path,feed,re,hashlib
from euro1654 import state
from euro1658 import day,counts
def extract():
    records=[]
    for s in pd.read_csv("r1637/inputs.csv").itertuples():
        from early1641 import root
        assert hashlib.sha256((root/f"feed{s.page}.xml").read_bytes()).hexdigest()==s.sha256
        for r in feed(s.page):
            t=pd.Timestamp(r["stamp"][:10])
            if t<pd.Timestamp("2007-01-01") or not r["title"].startswith("Industrial producer prices"):continue
            name=r["title"].split("producer prices ")[1]
            label=re.match(r"(up by|down by|stable)\s*([.0-9]+)?",name)
            rate=0. if label[1]=="stable" else float(label[2])*(1 if label[1]=="up by" else -1)
            text=r["summary"]
            m=re.search(r"(?i)(January|February|March|April|May|June|July|August|September|October|November|December) 20\d\d",text)
            ref=pd.to_datetime(m[0],format="%B %Y").to_period("M")
            assert ref+2==t.to_period("M")
            check=re.search(r"(?i)(increased|decreased|fell|rose|declined|stable|unchanged)(?:, compared with [A-Za-z]+ 20\d\d,)?(?: by\s+([.0-9]+)\s*%)?",text)
            assert check,(r["code"],text[:120])
            value=float(check[2] or 0)*(-1 if check[1].lower() in ["decreased","fell","declined"] else 1)
            assert rate==value,(r["code"],rate,value,text[:124])
            code_ok=t.strftime("%d%m%Y") in r["code"]
            assert code_ok or r["code"] in ["4-04040216-ap","4-020102015-ap"]
            records.append(dict(period=str(ref),day=t,rate=rate,feed=s.page,date_code=code_ok,url=r["url"]))
    z=pd.DataFrame(records).sort_values("day")
    assert z.period.tolist()==pd.period_range("2006-11","2026-10",freq="M").astype(str).tolist()
    z["quarter"]=np.log1p(z.rate/100).rolling(3).sum()*100
    z["previous"]=z.quarter.shift()
    z["value"]=z.quarter.diff(3)
    return z
def consumer():
    a=pd.read_csv("r1637/earlier.csv",parse_dates=["day"])
    b=pd.read_csv("r1631/published.csv",parse_dates=["day"])
    p=pd.concat([a[a.period<="2017-07"],b[b.period>"2017-07"]]).sort_values("day")
    assert not p.duplicated(["period","release"]).any()
    return p
def calendars(d):
    q=consumer().pivot(index="period",columns="release",values="day")
    x=d.copy()
    x["output_day"]=x.period.map(pd.read_csv("r1652/production.csv",parse_dates=["day"]).set_index("period").day)
    for spec in ["FLS","FIN"]:
        for h in (0,1,2):
            period=(pd.PeriodIndex(x.period,freq="M")+h).astype(str)
            x[spec+str(h)]=(x.day-period.map(q[spec])).dt.days
    x["ip_lead"]=(x.output_day-x.day).dt.days
    out(x,"r1786/calendar.csv")
    print(x[["FLS0","FIN0","FLS1","FIN1","FLS2","ip_lead"]].agg(["min","median","max","count"]))
def measure(d):
    u=state("R",d)
    p=pd.read_csv("r1654/states.csv",parse_dates=["day","first","low","whole"]).query("axis=='P'")
    out(u,"r1787/states.csv")
    rows=[]
    for a,b in [(u,p),(p,u)]:
        for r in a[a.turn].itertuples():
            past=b[b.day<=r.day];later=b[(b.day>r.day)&b.turn]
            if not len(past) or not past.initialized.iloc[-1]:continue
            for h in [30,90,180,365]:
                end=r.day+h*day
                if end>b.day.max():continue
                found=len(later)>0 and later.day.iloc[0]<=end
                y=later.iloc[0] if found else None
                rows.append(dict(source=r.axis,target=b.axis.iloc[0],h=h,origin=r.day,through=end,
                 observed=found,confirmation=y.day if found else pd.NaT,early=found and r.day<y.low,
                 low=y.low if found else pd.NaT,whole=found and r.day<(y.low-pd.DateOffset(months=5 if y.axis=="R" else 2)),
                 announcement_lead=(y.day-r.day).days if found else None,economic_lead=(y.low-r.day).days if found else None,
                 initial_order=(y.low-r.low).days if found else None,target_phase=y.phase if found else None))
    v=pd.DataFrame(rows)
    v["common"]=v.groupby(["source","origin"]).h.transform("size")==4
    out(v,"r1787/pairs.csv")
    stats=[]
    for sample,f in [("all",v),("common",v[v.common])]:
        for (s,t,h),g in f.groupby(["source","target","h"]):
            # counts() expects the 'start' column as the event's first economic month.
            stats.append(dict(sample=sample,source=s,target=t,h=h,**counts(g.assign(start=g.low))))
    out(pd.DataFrame(stats),"r1787/leads.csv")
if __name__=="__main__":
    for n in range(1785,1788):Path("r"+str(n)).mkdir(exist_ok=True)
    x=extract()
    out(x,"r1785/ppi.csv");calendars(x);measure(x)
