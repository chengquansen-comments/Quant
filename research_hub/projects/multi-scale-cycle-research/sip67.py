from pathlib import Path
from opening29 import bars,touch,pd,np,json,write
import hashlib
ROOT=Path("H:/Quant/data/local/soxs_template/refill_intraday_inputs/20261107T140253_663650Z")
# Early closes per ICE calendars used in R49 plus the 2017 calendar.
HALF=pd.to_datetime(("2017-07-03 2017-11-24 2018-07-03 2018-11-23 2018-12-24 2019-07-03 2019-11-29 2019-12-24 "
    "2020-11-27 2020-12-24 2021-11-26 2022-11-25 2023-07-03 2023-11-24 2024-07-03 2024-11-29 "
    "2024-12-24 2025-07-03 2025-11-28 2025-12-24").split())
def source():
    blob=(ROOT/"manifest.json").read_bytes()
    m=json.loads(blob)
    assert (m["symbol"],m["adjustment"],m["feed"],m["timeframe"])==("SOXS","split","sip","15Min")
    rows=[]
    for page in m["pages"]:
        b=(ROOT/page["path"]).read_bytes()
        assert hashlib.sha256(b).hexdigest()==page["sha256"]
        raw=json.loads(b)["bars"]
        assert list(raw)==["SOXS"] and len(raw["SOXS"])==page["rows"]
        rows.extend(raw["SOXS"])
    a=pd.DataFrame(rows)
    n=len(a)
    a=a.drop_duplicates()
    t=pd.to_datetime(a.t,utc=True).dt.tz_convert("America/New_York")
    assert t.is_unique and t.dt.second.eq(0).all() and (t.dt.minute%15==0).all()
    a["day"]=t.dt.tz_localize(None).dt.normalize()
    a["slot"]=(t.dt.hour*60+t.dt.minute-570)//15
    info=dict(manifest=hashlib.sha256(blob).hexdigest(),n=n,pages=len(m["pages"]),duplicates=n-len(a))
    return a[a.slot.between(0,25)].sort_values(["day","slot"]),info
def prepare():
    d=bars()
    b,info=source()
    d=d[d.index>=b.day.min()].copy()
    assert HALF.isin(d.index).all()
    b=b[b.day.isin(d.index)]
    n=b.groupby("day").size().reindex(d.index,fill_value=0)
    assert n.le(26).all()
    h=b.pivot(index="day",columns="slot",values="h").reindex(d.index)
    o=b.pivot(index="day",columns="slot",values="o").reindex(d.index)
    c=b.pivot(index="day",columns="slot",values="c").reindex(d.index)
    full=n.eq(26)&~d.index.isin(HALF)
    assert h[full].ge(o[full]).all().all() and h[full].ge(c[full]).all().all()
    audit=pd.DataFrame(dict(full=full,short=d.index.isin(HALF),missing=n.lt(26)&~d.index.isin(HALF)))
    for col,v in [("open",o[0]),("high",h.max(axis=1)),("close",c[25])]:
        audit[col]=full&np.isclose(v,d[col],atol=1e-6,rtol=1e-8)
    audit["matched"]=audit[["open","high","close"]].all(axis=1)
    info.update(sessions=len(d),first=d.index.min().date().isoformat(),last=d.index.max().date().isoformat(),
                **{k:int(v) for k,v in audit.sum().items()})
    return d,h,o,c,audit,info
def compare(d,h,o,audit,rate):
    base=touch(d,rate)
    rows=[]
    windows=[]
    for i,t in enumerate(base.index):
        if not audit.full.iloc[i+1:i+6].all():
            continue
        fee=0
        key="none"
        hit=None
        for j in range(i+1,i+6):
            fee+=d.close.iloc[j-1]*(d.index[j]-d.index[j-1]).days*rate/365
            target=d.close.iloc[i]*1.15
            slots=np.flatnonzero(h.iloc[j].values*1.00036+fee>=target)
            if len(slots):
                slot=slots[0]
                hit=d.index[j]
                if slot==0:
                    key="open" if o.iloc[j,0]*1.00036+fee>=target else "first15"
                else:
                    key="second15" if slot==1 else "morning" if slot<10 else "midday" if slot<22 else "last_hour"
                break
        windows.append(dict(origin=t,hit=hit,daily=base["first"].iloc[i]>0,phase=i%5,slot=key,
            matched=bool(audit.matched.iloc[i+1:i+6].all())))
    w=pd.DataFrame(windows)
    w.to_csv(f".local/r67-{int(rate*100)}.csv",index=False,lineterminator="\n")
    for label,g in [("complete",w),("matched",w[w.matched])]:
        for phase,u in [("all",g),*list(g.groupby("phase"))]:
            evt=u.slot.ne("none")
            counts={col:int(u.slot.eq(col).sum()) for col in ["open","first15","second15","morning","midday","last_hour"]}
            rows.append(dict(apr=rate,sample=label,phase=phase,n=len(u),daily=u.daily.sum(),events=evt.sum(),
                distinct_days=u.hit.nunique(),only_daily=(~evt&u.daily).sum(),only_15m=(evt&~u.daily).sum(),**counts))
    return rows
if __name__=="__main__":
    for folder in ("r66","r67"):
        Path(folder).mkdir(exist_ok=True)
    d,h,o,c,audit,info=prepare()
    print(info)
    lock=Path("r66/checks.json")
    if lock.exists():
        assert json.loads(lock.read_bytes())==info
    lock.write_text(json.dumps(info,indent=2)+"\n",encoding="utf8")
    write(audit.groupby(audit.index.year).sum().reset_index(),"r66/by_year.csv")
    rows=[]
    for rate in (0,.05,.1):
        rows.extend(compare(d,h,o,audit,rate))
    out=pd.DataFrame(rows)
    write(out,"r67/timing.csv")
    print(out[out.phase=="all"].to_string(index=False))
