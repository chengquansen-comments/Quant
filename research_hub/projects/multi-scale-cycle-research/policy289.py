import openpyxl,hashlib
from signals21 import pd,np,Path,write,prices
from update import put,read
from credit187 import history
from separate42 import align
from pairs242 import calendar
def tables():
    p=Path(".local/USMPD289.xlsx")
    info=dict(url="https://www.frbsf.org/wp-content/uploads/USMPD.xlsx?2026-12-11",sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    path=Path("r289/input.json")
    if path.exists():assert read(path)==info
    else:put(path,info)
    wb=openpyxl.load_workbook(p,read_only=True,data_only=True)
    assert "10 December 2026" in str(list(wb["README"].values)[3])
    def frame(name):
        rows=list(wb[name].values)
        a=pd.DataFrame(rows[1:],columns=rows[0]).set_index("Date")
        assert a.index.is_unique and a.index.is_monotonic_increasing and (a.index==a.date_time.dt.normalize()).all()
        for k in ["MP1","MP2","UST2Y","UST10Y"]:
            a[k]=a[k]*100
        return a.loc[:"2026-10-21"]
    a,b,c=[frame(k) for k in ["Statements","Press Conferences","Monetary Events"]]
    assert a.index.equals(c.index) and a.date_time.equals(c.date_time) and a.Unscheduled.equals(c.Unscheduled)
    assert b.index.equals(c.index[c.PC==1])
    return a,b,c
def parts(x):
    yield "all",x
    for i,j in [(1994,2007),(2008,2015),(2016,2019),(2020,2026)]:
        yield str(i)+"-"+str(j),x.loc[str(i):str(j)]
def sign(v):
    return np.sign(v.where(abs(v)>1e-10,0)).where(v.notna())
def event(a,b,c):
    f=c[["date_time","Unscheduled","PC","MP1","MP2","UST2Y","SP500"]].copy()
    f["gap"]=(b.date_time-a.date_time).dt.total_seconds()/60-30
    f["statement"]=a.UST2Y
    f["conference"]=b.UST2Y
    f["error"]=f.UST2Y-f.statement-f.conference.fillna(0)
    return f
if __name__=="__main__":
    Path("r289").mkdir(exist_ok=True)
    a,b,c=tables()
    f=event(a,b,c)
    rows=[]
    for name,t in [("statement",a),("press",b),("whole",c)]:
        for period,g in parts(t):
            if g.empty:continue
            x,y=sign(g.MP1),sign(g.MP2)
            rows.append(dict(window=name,period=period,n=len(g),unscheduled=g.Unscheduled.sum() if "Unscheduled" in g else None,
                MP1=g.MP1.count(),MP2=g.MP2.count(),two=g.UST2Y.count(),equity=g.SP500.count(),
                zero1=x.eq(0).sum(),zero2=y.eq(0).sum(),opposite=(x*y<0).sum(),median_gap_bps=(g.MP1-g.MP2).abs().median()))
    v=pd.DataFrame(rows)
    write(v,"r289/coverage.csv")
    out=f[["date_time","Unscheduled","PC","gap"]].copy()
    out["window_residual_bps"]=f.error
    write(out.reset_index(),"r289/clock.csv")
    print(v[v.period=="all"].to_string(index=False))
    print(f.groupby("gap").error.agg(["size","count","min","max"]))
    print(f.groupby("PC").error.agg(["size","count","min","max"]))
