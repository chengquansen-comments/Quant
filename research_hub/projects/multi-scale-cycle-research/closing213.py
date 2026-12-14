from sip67 import ROOT,Path,pd,np,hashlib,json,prepare,write
import gzip
from sync210 import ROOT as MULTI
from signals21 import connect
from update import put
def series(rows):
    a=pd.DataFrame(rows).drop_duplicates()
    t=pd.to_datetime(a.t,utc=True).dt.tz_convert("America/New_York")
    assert t.is_unique
    a["day"]=t.dt.normalize().dt.tz_localize(None)
    a["minute"]=60*t.dt.hour+t.dt.minute
    return a.sort_values("t")
def frames():
    r=[]
    for page in json.loads((ROOT/"manifest.json").read_bytes())["pages"]:
        b=(ROOT/page["path"]).read_bytes()
        assert hashlib.sha256(b).hexdigest()==page["sha256"]
        r+=json.loads(b)["bars"]["SOXS"]
    src={"SOXS":[],"SOXL":[],"SPY":[]}
    for name,sha in json.loads((MULTI/"manifest.json").read_bytes())["files"].items():
        data=Path(name).read_bytes()
        assert hashlib.sha256(data).hexdigest()==sha
        for page in json.loads(gzip.decompress(data))["pages"]:
            for k,records in page["bars"].items():
                src[k].extend(records)
    return series(r),{k:series(records) for k,records in src.items()}
def quotes(f,n):
    last=f[f.minute.eq(960-n)].set_index("day").c
    close=f[f.minute.eq(960)].set_index("day").o
    return last,close
def audit():
    d,h,o,c,valid,info=prepare()
    ix=d.index[valid.full]
    base=d.close.loc[ix]
    single,multi=frames()
    rows=[]
    for n,v in [(15,single),(30,multi["SOXS"])]:
        eligible=ix[ix<=v.day.max()]
        left,right=quotes(v,n)
        for key,p in [("before",left),("at_1600",right)]:
            pair=p.reindex(eligible).dropna()
            daily=base.loc[pair.index]
            error=(pair/daily-1).abs()*10000
            rows.append(dict(minutes=n,field=key,possible=len(eligible),covered=len(pair),missing=len(eligible)-len(pair),
                matches=int(np.isclose(pair,daily,rtol=1e-8,atol=1e-6).sum()),median_bp=error.median(),p95=error.quantile(.95),
                largest_bp=error.max(),worst=error.idxmax().date()))
    out=pd.DataFrame(rows)
    print(out.to_string(index=False))
    write(out,"r212/matching.csv")
    db=connect("bars")
    a=db.sql("""select session,symbol,close from bars where market='us_equity' and source='alpaca' and quality='PASS'
       and symbol in ('SOXS','SOXL','SPY') and interval='1d' and adjustment='split' and session='2020-03-16'""").df()
    previous=a.set_index("symbol").close
    stress=[]
    for k,v in multi.items():
        left,right=quotes(v,30)
        t=pd.Timestamp("2020-03-16")
        stress.append(dict(asset=k,before_bp=(left.get(t,np.nan)/previous[k]-1)*10000,
                           after_bp=(right.get(t,np.nan)/previous[k]-1)*10000))
    print(stress)
    write(pd.DataFrame(stress),"r213/crisis.csv")
    p=Path("H:/Quant/data/local/soxs_template/risk_audit_inputs/v5_etf_20251121_sip.json")
    body=p.read_bytes()
    raw=json.loads(body)
    assert raw["request"]["feed"]=="sip" and raw["request"]["adjustment"]=="split" and raw["request"]["timeframe"]=="1Min"
    t=pd.Timestamp("2025-11-21")
    m=series(raw["bars"]["SOXS"])
    assert m.day.eq(t).all() and set(m.minute)==set(range(570,961))
    s=single[single.day.eq(t)].set_index("minute")
    g=m[m.minute.between(945,959)]
    compare=dict(date=str(t.date()),sha256=hashlib.sha256(body).hexdigest(),minutes=len(m))
    for k,v in [("o",g.o.iloc[0]),("h",g.h.max()),("l",g.l.min()),("c",g.c.iloc[-1])]:
        compare["ratio_"+k]=v/s.loc[945,k]
    compare["ratio_1600"]=m.o.iloc[-1]/s.loc[960,"o"]
    compare["opening_1600_to_daily"]=m.o.iloc[-1]/base.loc[t]
    compare["previous_to_daily"]=g.c.iloc[-1]/base.loc[t]
    print(compare)
    put("r213/one_minute.json",compare)
if __name__=="__main__":
    for tag in ("r212","r213"):
        Path(tag).mkdir(exist_ok=True)
    audit()
