"""EURO-HICP-RELEASE 1.3. Match the reference month described in each release, regardless of publication lag."""
from cal1631 import feed,pd,Path,root,hashlib,re,read,put,out
from changes1635 import evaluate,np
def materials():
    items=[]
    for j in range(1,46):
        f=root/f"feed{j}.xml"
        rows=list(feed(j))
        items.append(dict(page=j,n=len(rows),first=min(z["stamp"] for z in rows),last=max(z["stamp"] for z in rows),
            sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
    p=Path("r1637/inputs.csv")
    if p.exists():assert pd.read_csv(p).sha256.tolist()==[r["sha256"] for r in items]
    out(pd.DataFrame(items),p)
def early():
    records=[];prior=[]
    for j in range(16,46):
        for r in feed(j):
            pub=r["stamp"][:10]
            if pub>="2017-08-01" or not re.search("inflation",r["title"],re.I):continue
            if pub<"2007-01-01":
                prior.append(dict(page=j,day=pub,code=r["code"]))
                continue
            if not r["code"].startswith(("2-","02-")) or r["title"].startswith("G20"):continue
            text=r["summary"].replace("−","-")
            date=re.search(r"(?i)(January|February|March|April|May|June|July|August|September|October|November|December) 20\d\d",text)
            period=pd.to_datetime(date[0],format="%B %Y").strftime("%Y-%m")
            if period<"2007-01":continue
            label="FLS" if "expected to be" in text else "FIN"
            rate=float(re.search(r"(-?\d+(?:\.\d+)?)\s*%",r["title"].replace("−","-"))[1])
            quoted=float(re.search(r"(-?\d+(?:\.\d+)?)\s*%",text)[1])
            assert rate==quoted,(r["code"],rate,quoted)
            agree=pd.Timestamp(pub).strftime("%d%m%Y") in r["code"]
            assert agree or (r["code"]=="2-2802211-ap" and pub=="2011-02-28")
            records.append(dict(period=period,release=label,day=pub,value=rate,feed=j,url=r["url"],date_code=agree))
    a=pd.DataFrame(records).sort_values("day")
    b=pd.read_csv("r1631/published.csv").query("period=='2017-07'")
    b=b[list(a)[:-1]].assign(date_code=True)
    a=pd.concat([a,b],ignore_index=True)
    assert len(a)==254 and a.day.is_unique and a.day.is_monotonic_increasing
    out(pd.DataFrame(prior),"r1637/excluded.csv")
    out(a,"r1637/earlier.csv")
    return a
def panel():
    a=early()
    b=pd.read_csv("r1631/published.csv").query("'2017-08'<=period<='2026-10'")
    v=pd.concat([a,b])
    z=v.pivot(index="period",columns="release",values="value")
    t=v.pivot(index="period",columns="release",values="day").apply(pd.to_datetime)
    assert z.notna().all().all() and z.index.tolist()==pd.period_range("2007-01","2026-10",freq="M").astype(str).tolist()
    assert (t.FLS<t.FIN).all() and (t.FIN.shift().iloc[1:]<t.FLS.iloc[1:]).all()
    return z.join(t.add_suffix("_day")).reset_index()
def examine(z):
    d=z.copy()
    d["lag3"]=d.FIN.shift(3)
    d["reference"]=d.FIN.shift()
    a=evaluate(d)
    a["warning"]=a.prior*a.slow.shift()<0
    x=a[a.evaluated].merge(d,on="period",validate="one_to_one")
    x["days"]=(x.FIN_day-x.FLS_day).dt.days
    x["to_month"]=(pd.PeriodIndex(x.period,freq="M").start_time-x.FLS_day).dt.days
    x["distance"]=(x.FLS-x.lag3).round(2)
    x["final_distance"]=(x.FIN-x.lag3).round(2)
    return x
def run():
    for n in range(1637,1642):Path("r"+str(n)).mkdir(exist_ok=True)
    materials()
    z=panel()
    a=examine(z[z.period<"2017-08"])
    b=examine(z[z.period>="2017-08"])
    d=examine(z)
    out(a,"r1638/earlier.csv")
    out(d,"r1639/all.csv")
    f=b.set_index("period")
    old=pd.read_csv("r1636/main.csv",index_col="period")
    assert old.index.equals(f.index)
    for field in ["quick","pure","real","warning"]:assert f[field].astype(int).equals(old[field].astype(int))
    out(d[d.quick!=d.real],"r1640/exceptions.csv")
    out(d[d.warning].groupby(["quick","real","distance"]).size().reset_index(name="n"),"r1640/boundary.csv")
    rows=[]
    for k,v in [("early",a),("late",b),("continuous",d),("pre2026",d[d.period<"2026-01"])]:
        for mode in ["warning","quick","pure"]:
            predict=v[mode]
            hit=predict&v.real
            if mode=="pure":hit &= v.fin.eq(v.pure_phase)
            rows.append(dict(sample=k,method=mode,n=len(v),events=v.real.sum(),alerts=predict.sum(),same=hit.sum(),
                extra=(predict&~hit).sum(),miss=(~hit&v.real).sum(),up=(hit&(v.fin>0)).sum(),down=(hit&(v.fin<0)).sum(),
                median=v.loc[hit,"days"].median() if mode!="warning" else None,
                before_month=(hit&(v.to_month>0)).sum() if mode!="warning" else None))
    s=pd.DataFrame(rows)
    out(s,"r1641/summary.csv")
    print(s.to_string(index=False))
if __name__=="__main__":run()
