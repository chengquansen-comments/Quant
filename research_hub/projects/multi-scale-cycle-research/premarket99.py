from sip67 import ROOT,HALF,hashlib,pd,np,Path,json,write
from screen import prices
def observations():
    b=(ROOT/"manifest.json").read_bytes()
    assert hashlib.sha256(b).hexdigest()==json.loads(Path("r66/checks.json").read_bytes())["manifest"]
    m=json.loads(b)
    rows=[]
    for page in m["pages"]:
        data=(ROOT/page["path"]).read_bytes()
        assert hashlib.sha256(data).hexdigest()==page["sha256"]
        rows.extend(json.loads(data)["bars"]["SOXS"])
    a=pd.DataFrame(rows).drop_duplicates()
    ts=pd.to_datetime(a.t,utc=True).dt.tz_convert("America/New_York")
    assert ts.is_unique
    a["day"]=ts.dt.tz_localize(None).dt.normalize()
    a["minute"]=60*ts.dt.hour+ts.dt.minute
    ix=prices["SOXS"].loc[m["start"]:].index
    pre=a[a.minute.eq(540)].set_index("day").reindex(ix)
    assert pre.minute.dropna().eq(540).all()
    return pre
if __name__=="__main__":
    Path("r99").mkdir(exist_ok=True)
    p=observations()
    rows=[]
    for y,g in p.groupby(p.index.year):
        rows.append(dict(year=y,sessions=len(g),records=g.c.count(),positive_trades=g.n.gt(0).sum(),zero_volume=g.v.eq(0).sum(),
            median_trades=g.n.median(),min_trades=g.n.min(),positive_vwap=g.vw.gt(0).sum(),
            in_range=g.c.between(g.l,g.h).sum(),flat=g.h.eq(g.l).sum()))
    out=pd.DataFrame(rows)
    write(out,"r99/quality.csv")
    print(out.to_string(index=False))
    print(p.c.count(),len(p),p.v.eq(0).sum(),p.vw.gt(0).sum())
