"""EA-FOUR-CLOCKS 1.0. Date and reconcile industrial news without revising prior information."""
from early1641 import pd,Path,np,out,hashlib,root,re,feed
def industrial():
    index=pd.read_csv("r1637/inputs.csv")
    records=[]
    for source in index.itertuples():
        path=root/f"feed{source.page}.xml"
        assert hashlib.sha256(path.read_bytes()).hexdigest()==source.sha256
        for r in feed(source.page):
            t=pd.Timestamp(r["stamp"][:10])
            title=r["title"]
            if t<pd.Timestamp("2007-01-01") or not title.lower().startswith("industrial production"):continue
            assert t.strftime("%d%m%Y") in r["code"]
            if title.startswith("Industrial production stable"):rate=0.
            else:
                a=re.match(r"Industrial production (up|down) by\s+([.0-9]+)\s*%",title)
                assert a,r["code"]
                rate=float(a[2])*(1 if a[1]=="up" else -1)
            text=r["summary"]
            label=bool(re.search("corrig|erratum|correct",text,re.I))
            dt=re.search(r"(?i)(January|February|March|April|May|June|July|August|September|October|November|December) 20\d\d",text)
            period=pd.to_datetime(dt[0],format="%B %Y").to_period("M")
            assert period==t.to_period("M")-2
            assert "seasonally adjusted" in text.lower()
            change=re.search(r"(?i)(increased|rose|grew|fell|decreased|declined|dropped|went up|went down|recovered|stable|unchanged)(?: by\s+([.0-9]+)\s*%)?",text)
            assert change,(r["code"],text[:110])
            sign=0 if change[1].lower() in ("stable","unchanged") else 1 if change[1].lower() in ("increased","rose","grew","went up","recovered") else -1
            assert rate==sign*float(change[2] or 0),(r["code"],rate,change.group(),text[:115])
            records.append(dict(period=str(period),day=t,rate=rate,notice=label,feed=source.page,url=r["url"]))
    d=pd.DataFrame(records).sort_values("day").reset_index(drop=True)
    assert d.period.tolist()==pd.period_range("2006-11","2026-10",freq="M").astype(str).tolist()
    assert d.loc[d.notice,"period"].tolist()==["2024-12"]
    for k,v in [("lower",-.05),("value",0),("upper",.05)]:
        d[k]=100*np.log1p((d.rate+v)/100).rolling(3).sum()
    d["uncertain"]=d.lower.le(0)&d.upper.ge(0)
    out(d,"r1652/production.csv")
    return d
def state(axis,x):
    rows=[];prior=phase=0
    for r in x.sort_values("day").itertuples():
        s=int(np.sign(round(r.value,10))) if np.isfinite(r.value) else 0
        old=phase
        if not np.isfinite(r.value):phase=0
        elif s and (s==prior or axis=="M"):phase=s
        turn=old*phase<0
        warning=s*phase<0
        row=dict(axis=axis,day=r.day,period=r.period,value=r.value,sign=s,phase=phase,turn=turn,warning=warning,
                    initialized=phase!=0,valid=np.isfinite(r.value))
        if turn:
            ref=r if axis=="M" else last
            start=ref.day if axis=="M" else pd.Period(ref.period,freq="Q" if axis=="C" else "M").start_time
            back=start-pd.DateOffset(months=2) if axis in ("I","P") else start
            row.update(first=ref.day,low=start,whole=back,confirmation=(r.day-ref.day).days,delay=(r.day-start).days)
        rows.append(row)
        prior=s;last=r
    return pd.DataFrame(rows)
def run():
    for n in range(1652,1655):Path("r"+str(n)).mkdir(exist_ok=True)
    z=industrial()
    a=pd.read_csv("r1637/earlier.csv")
    b=pd.read_csv("r1631/published.csv")
    p=pd.concat([a[a.period<"2017-07"],b]).query("release=='FIN'").sort_values("period")
    assert p.period.tolist()==pd.period_range("2007-01","2026-10",freq="M").astype(str).tolist()
    p.day=pd.to_datetime(p.day)
    p.value=p.value.diff(3).round(3)
    i=state("I",z);price=state("P",p)
    v=pd.read_csv("r1642/main.csv",parse_dates=["flash_day","full_day"])
    c=price.merge(v,on="period",suffixes=("","_audit"),validate="one_to_one")
    assert len(c)==len(v) and (c.day==c.full_day).all() and (c.phase==c.phase_audit).all() and (c.turn==c.real).all()
    out(pd.concat([i,price]),"r1653/real.csv")
    m=pd.read_csv("r1500/policy.csv",parse_dates=["decision"]).rename(columns={"decision":"day","net":"value"})
    m["period"]=m.day.dt.strftime("%Y-%m-%d")
    m=m[m.value.ne(0)]
    policy=state("M",m)
    a=pd.read_csv("r1517/calendar.csv",parse_dates=["decision"])
    d=a.merge(pd.read_csv("r1499/information.csv")[["period","supplyB3"]],on="period",validate="one_to_one")
    gaps=d.decision.isna()
    assert d[gaps].period.tolist()==["2014Q1"]
    d.loc[gaps,"supplyB3"]=np.nan
    d.loc[gaps,"decision"]=pd.Timestamp("2014-01-01")
    credit=state("C",d[["decision","economic","supplyB3"]].rename(columns=dict(decision="day",economic="period",supplyB3="value")))
    x=pd.concat([i,price,policy,credit],ignore_index=True)
    out(x,"r1654/states.csv")
    out(x[x.turn],"r1654/turns.csv")
    print(x[x.turn].groupby("axis").agg({"day":["size","min","max"],"delay":"median","confirmation":"median"}))
    print("ambiguous",z.uncertain.sum())
if __name__=="__main__":run()
