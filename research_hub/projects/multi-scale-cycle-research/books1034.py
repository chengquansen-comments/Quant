"""Keep original workbooks intact. Ignore document properties, not data sheets."""
import io,zipfile
from get1034 import root,links,hashlib
from turn422 import pd,np,out,Path
def read(f,sheet,**kw):
    p=root/f
    if f.endswith("xlsx"):
        b=io.BytesIO()
        with zipfile.ZipFile(p) as z,zipfile.ZipFile(b,"w") as dst:
            for name in z.namelist():
                if name!="docProps/core.xml":dst.writestr(name,z.read(name))
        b.seek(0)
        p=b
    return pd.read_excel(p,sheet_name=sheet,**kw)


def clock():
    files=list(links())
    log=[dict(file=f,src=u,sha256=hashlib.sha256((root/f).read_bytes()).hexdigest()) for f,u in links().items()]
    check=Path("r1034/inputs.csv")
    if check.exists():assert pd.read_csv(check).to_dict("records")==log
    out(pd.DataFrame(log),check)
    y=read(files[3],0,header=None).iloc[4:48]
    assert y[0].tolist()==list(range(1966,2010))
    days=[]
    for rec in y.values:
        for i,z in enumerate(rec[1:],1):
            period=pd.Period(year=int(rec[0]),month=i,freq="M")
            note="dated"
            if isinstance(z,str):
                assert z in ["1/19/96*","11/5/98**"]
                note="delayed" if z.endswith("6*") else "premature"
                z=pd.to_datetime(z.replace("*",""),format="%m/%d/%y")
            days.append((str(period),pd.Timestamp(z).strftime("%Y-%m-%d"),note,links()[files[3]]))
    mid=pd.read_csv("bls1034.csv")
    late=pd.read_csv("r156/releases.csv").query("name=='jobs' and verified")
    both=mid.merge(late,on="period",validate="one_to_one")
    assert len(both)==1 and both.day_x.iloc[0]==both.day_y.iloc[0]
    for kind,w in [("archive",mid[mid.period<"2016-12"]),("head",late)]:
        for e in w.itertuples():
            assert pd.Timestamp(e.day).strftime("%m%d%Y") in e.url
            days.append((e.period,e.day,kind,e.url))
    d=pd.DataFrame(days,columns=["period","day","kind","url"]).set_index("period")
    d.index=pd.PeriodIndex(d.index,freq="M")
    assert d.index.is_unique
    d=d.reindex(pd.period_range("1966-01","2026-09",freq="M"))
    d.index.name="period"
    d["day"]=pd.to_datetime(d.day)
    d["normal"]=d.day.dt.to_period("M")==d.index+1
    assert d.day.dropna().is_monotonic_increasing
    out(d.reset_index(),"r1034/calendar.csv")
    return d
def changes(v):
    return 10000*np.log(v/v.shift(1))
def run():
    day=clock()
    files=list(links())
    x=read(files[0],0,index_col=0)
    x.index=pd.PeriodIndex(x.index.str.replace(":","-"),freq="M")
    v=pd.period_range("1964-12","2026-11",freq="M")
    assert x.columns.to_list()==[f"EMPLOY{t.year%100:02}M{t.month}" for t in v]
    x.columns=v
    a,b=[read(f,"DATA",header=4,index_col=0) for f in files[1:3]]
    for d in [a,b]:d.index=pd.PeriodIndex(d.index.str.replace(":","-"),freq="M")
    assert a.index.equals(b.index)
    rows=[]
    for t in a.index:
        z=x[t+1]
        old=x[t] if t in x else z*np.nan
        f=z.get(t);prior=z.get(t-1)
        val=changes(z)
        before=changes(old)
        diff=f-prior
        published=a.at[t,"First"]
        pct=b.at[t,"First"]
        row=dict(period=t,edition=t+1,printed=published,implied=diff,gap=diff-published,printed_annual=pct,
                 implied_annual=100*((f/prior)**12-1),first=val[t],revised=a.at[t,"Most_Recent"],
                 prior1=val[t-1],prior2=val[t-2],old1=before[t-1],old2=before[t-2],
                 rev1=val[t-1]-before[t-1],rev2=val[t-2]-before[t-2],
                 end=z.last_valid_index(),prior_end=old.last_valid_index())
        rows.append(row)
    r=pd.DataFrame(rows).set_index("period")
    r["valid"]=r.gap.abs().lt(1e-7)&(r.end==r.index)&r.printed.notna()&r["first"].notna()
    out(r.reset_index(),"r1035/revisions.csv")
    z=day.join(r)
    clean=z["valid"]&z.normal
    past=z["first"].where(clean).shift(1)
    z["last"]=past
    z["center"]=past.rolling(3,min_periods=3).median()
    z["v1"]=z["first"]-z.center
    z["v2"]=z.rev1+z.rev2
    z["ok"]=clean&z.v1.notna()&z.v2.notna()&z.prior_end.eq(z.index-1)
    z["side"]=np.sign(z.v1)
    out(z.reset_index(),"r1036/events.csv")
    out(z[z.ok].groupby([z[z.ok].day.dt.year//10*10,"side"]).size().rename("n").reset_index(),"r1036/support.csv")
    print(len(z),sum(z.ok),z[~clean].index.tolist()[:28],z[~z.ok].index.size)
    print(r.gap.abs().describe(),(r.printed_annual-r.implied_annual).abs().describe())
if __name__=="__main__":run()
