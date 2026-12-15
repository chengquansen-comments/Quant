"""FOUNDRY-MACRO 1.0. Posted rounded revenue, same-month availability and first sector production dates."""
from screen import series,pd,np,hashlib,Path,json
from turn422 import out,corr
from long436 import assets
from industry677 import inventory
from decimal import Decimal
def sources():
    x=pd.read_csv("sources882.csv",dtype=str)
    assert x.url.is_unique
    x["publisher"]=np.where(x.url.str.contains("pr.tsmc.com",regex=False),"TSMC","SEC")
    x["date"]=pd.to_datetime(x.issued,format="mixed",errors="coerce")
    x["complete"]=x.date.notna()&x.ntd_billion.notna()
    y=x[x.complete].copy()
    y.index=pd.PeriodIndex(y.month,freq="M")
    y["rounded"]=y.ntd_billion.map(lambda value:float(Decimal(value)*1000))
    y["half"]=y.ntd_billion.map(lambda value:float(Decimal(500).scaleb(Decimal(value).as_tuple().exponent)))
    y["delay"]=(y.date.dt.to_period("M").array.asi8-y.index.asi8)
    assert y.delay.eq(1).all() and (y.rounded>0).all()
    ir=pd.read_csv(".local/ir115.csv",index_col="month")
    ir.index=pd.PeriodIndex(ir.index,freq="M")
    reg=pd.read_csv("r115/sources.csv",index_col="month",parse_dates=["announced"])
    reg.index=pd.PeriodIndex(reg.index,freq="M")
    vals=pd.DataFrame(json.loads(Path(".local/twrev115.bin").read_bytes())["data"])
    vals.index=pd.PeriodIndex.from_fields(year=vals.revenue_year,month=vals.revenue_month,freq="M")
    assert hashlib.sha256(vals.revenue.reindex(reg.index).to_csv(lineterminator="\n").encode()).hexdigest()==Path("r115/revenue.sha256").read_text().strip()
    assert (ir.million*1e6-vals.revenue.reindex(ir.index)).equals(reg.difference_ntd.astype(float)) or np.array_equal(ir.million*1e6-vals.revenue.reindex(ir.index),reg.difference_ntd)
    rows=[]
    for t,g in y.groupby(level=0):
        mid=g.rounded.iloc[0]
        old=reg.announced.get(t,pd.NaT)
        delta=mid-ir.million.get(t,np.nan)
        good=g.date.nunique()==1 and g.rounded.nunique()==1
        if np.isfinite(delta):good &= abs(delta)<=g.half.min()+1.e-7
        if pd.notna(old):good &= old==g.date.iloc[0]
        rows.append(dict(month=t,release=g.date.iloc[0],known=g.date.iloc[0]+pd.Timedelta(days=3),
             documents=len(g),pairs=g.publisher.nunique(),rounded_million=mid,ir_diff=delta,
             old_date=old,old_qualified=pd.notna(old) and abs(reg.at[t,"difference_ntd"])<=500000,
             qualified=good,precision=g.half.min()))
    z=pd.DataFrame(rows).set_index("month")
    out(z.reset_index(),"r882/calendar.csv")
    out(x.groupby(["publisher","complete"]).size().rename("n").reset_index(),"r882/coverage.csv")
    a=z.reindex(pd.period_range("2009-01","2026-11",freq="M"))
    m=a.rounded_million.where(a.qualified.eq(True))
    f=pd.DataFrame(dict(level=m,low=m-a.precision,high=m+a.precision,known=a.known,pairs=a.pairs))
    f["growth"]=100*np.log(m/m.shift(12))
    f["lower"]=100*np.log(f.low/f.high.shift(12))
    f["upper"]=100*np.log(f.high/f.low.shift(12))
    f["dual"]=f.pairs.eq(2)&f.pairs.shift(12).eq(2)
    f.index=f.index+1
    f=f[f.known.notna()&(f.known<=f.index.end_time)]
    out(f.reset_index(names="origin"),"r883/revenue.csv")
    return f
def production(f):
    raw=series("HH2027__IPG3344S")
    raw["obs"]=raw.dt.dt.to_period("M")
    raw["stamp"]=pd.to_datetime(raw.vintage_start)
    d=inventory()
    outrows=[]
    for t in d.index:
        e=t-1
        if t not in f.index:continue
        v=f.loc[t]
        z=raw.loc[raw.obs==e,"stamp"]
        if z.empty:continue
        date=z.min()
        if date.to_period("M")<t or date>t.end_time:continue
        hist=raw[raw.stamp<=date].sort_values("stamp").drop_duplicates("obs",keep="last").set_index("obs")
        if not e-12 in hist.index:continue
        rate=100*np.log(hist.at[e,"value"]/hist.at[e-12,"value"])
        outrows.append(dict(t=t,month=e,available=v.known,first=date,days=(date-v.known).days,ahead=v.known<date,
              revenue=v.growth,sector=rate,dual=v.dual))
    z=pd.DataFrame(outrows).set_index("t")
    out(z.reset_index(),"r884/lead.csv")
    # Use the full R671 calendar for future outcomes, not the subset with same-month releases.
    a=d.join(f[["growth","dual"]]).join(z[["sector","ahead"]].rename(columns={"sector":"first_growth"}))
    rows=[]
    for y in ["first_growth","future_sector","future_relative"]:
        x=a.dropna(subset=["growth",y]+([] if y=="first_growth" else ["sector","industrial"]))
        if y=="first_growth":x=x[x.ahead.eq(True)]
        for label,g in [("all",x),("dual",x[x.dual.eq(True)]),("ex",x[((x.index+(0 if y=="first_growth" else 4)).year<2020)|(x.index.year>2021)])]:
            w=g[["growth",y]+([] if y=="first_growth" else ["sector","industrial"])]
            # For a contemporaneous publication only, controls overlapping its own release are forbidden.
            rows.append(dict(y=y,group=label,n=len(w),rank=corr(w,0) if len(w)>5 else None,
               conditional=corr(w,1) if y!="first_growth" and len(w)>6 else None,
               above=(g.growth>0).sum(),below=(g.growth<0).sum()))
    out(pd.DataFrame(rows),"r885/results.csv")
def finance(f):
    r=assets()
    rows=[]
    for k in ["market","Chips"]:
        f=f.copy()
        f["future"]=r[k].rolling(3).sum().shift(-3)*100
        f["prior"]=r[k].rolling(3).sum().shift()*100
        g=f[(f.index+5)<=pd.Period("2026-11")].dropna(subset=["future","prior","growth"])
        for side,v in g.groupby(np.sign(g.growth)):
            x=v[["growth","future","prior"]]
            rows.append(dict(k=k,sign=side,n=len(v),years=v.index.year.nunique(),mean=v.future.mean(),
                      median=v.future.median(),up=(v.future>0).sum(),prior=v.prior.mean(),
                      rank=corr(x,0) if len(x)>5 else None,partial=corr(x,1) if len(x)>5 else None))
    out(pd.DataFrame(rows),"r886/results.csv")
    index=pd.period_range(f.index.min(),pd.Period("2026-06"),freq="M")
    v=f.growth.reindex(index)
    rows=[]
    for side in [-1,1]:
        hit=v*side>0
        rows.append(dict(sign=side,total=v.count(),months=hit.sum(),entries=(hit&~hit.shift(fill_value=False)).sum(),
             turns=(hit&(v.shift()*side<0)).sum(),years=v[hit].index.year.nunique()))
    out(pd.DataFrame(rows),"r887/support.csv")
if __name__=="__main__":
    f=sources()
    production(f)
    finance(f)
