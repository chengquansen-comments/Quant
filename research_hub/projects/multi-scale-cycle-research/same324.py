from sync210 import ROOT,gzip,Path,json,hashlib,pd,np,write,prices,lock
from sip67 import ROOT as SIP
from notices307 import events,notices
def frames():
    m=json.loads((ROOT/"manifest.json").read_bytes())
    ix=prices["SOXS"].loc[slice(*m["scope"])].index
    rows=[]
    for name,sha in m["files"].items():
        p=Path(name)
        assert p.resolve().parent==ROOT.resolve()
        b=p.read_bytes()
        assert hashlib.sha256(b).hexdigest()==sha
        a=json.loads(gzip.decompress(b))
        assert all(a["request"][key]==value for key,value in dict(timeframe="30Min",feed="sip",adjustment="split").items())
        for page in a["pages"]:
            for k,v in page["bars"].items():rows.extend(dict(asset=k,**r) for r in v)
    def tidy(rows):
        x=pd.DataFrame(rows).drop_duplicates()
        t=pd.to_datetime(x.t,utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
        x["day"]=t.dt.normalize()
        x["minute"]=t.dt.hour*60+t.dt.minute
        return x[x.n.gt(0)&x.c.between(x.l,x.h)&x.l.gt(0)]
    a=tidy(rows)
    def pivot(t):
        b=a[a.minute.eq(t)].pivot(index="day",columns="asset",values="c").reindex(ix)
        b.columns.name="symbol"
        return b
    left,right=pivot(480),pivot(510)
    lock(right,"r209/inputs.json")
    bars=[]
    for p in json.loads((SIP/"manifest.json").read_bytes())["pages"]:
        b=(SIP/p["path"]).read_bytes()
        assert hashlib.sha256(b).hexdigest()==p["sha256"]
        bars+=json.loads(b)["bars"]["SOXS"]
    v=tidy(bars)
    audit=[]
    for t,x in [(495,left),(525,right)]:
        other=v[v.minute==t].set_index("day").c.reindex(ix)
        ok=other.notna()&x.SOXS.notna()
        gap=np.log(other[ok]/x.SOXS[ok]).abs()
        audit.append(dict(minute=t,n=ok.sum(),mismatch=gap.gt(1e-10).sum(),max_bps=gap.max()*1e4))
    return np.log(right/left),pd.DataFrame(audit)
def join():
    x,a=frames()
    cal=events()
    cal["actual"]=cal.index.isin(notices().day)
    t=pd.concat([pd.read_csv(f".local/r{n}-SOXS.csv",parse_dates=[0],index_col=0) for n in (308,309)])
    assert t.scheduled.equals(cal.loc[t.index,"scheduled"])
    c=cal.join(x)
    c["sample"]=c.index.isin(t.index)
    c["archived"]=c.index.isin(x.index)
    c["early"]=c.index.year<2025
    return c,a
if __name__=="__main__":
    Path("r324").mkdir(exist_ok=True)
    c,a=join()
    write(a,"r324/align.csv")
    rows=[]
    c.to_csv(".local/r324.csv",index_label="day")
    for (early,sample,scheduled),z in c.groupby(["early","sample",c.scheduled.fillna(-1)]):
        common=z[["SOXS","SOXL","SPY"]].notna().all(axis=1)
        rows.append(dict(early=early,sample=sample,scheduled=scheduled,n=len(z),outside=(~z.archived).sum(),
            soxs=z.SOXS.count(),soxl=z.SOXL.count(),spy=z.SPY.count(),all_three=common.sum(),
            actual=z.actual.sum(),missed=(~z.actual&z.scheduled.eq(1)).sum(),matched_missed=(common&~z.actual&z.scheduled.eq(1)).sum()))
    b=pd.DataFrame(rows)
    write(b,"r324/support.csv")
    print(a.to_string(index=False),b.to_string(index=False),sep="\n")
