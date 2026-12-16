"""US-ACTIVITY-VINTAGES 1.0. Match on reference month, never row offset."""
from get1817 import root,Path,hashlib,pd,out
import numpy as np
from urllib.parse import parse_qs,urlparse
fields=dict(CFNAI="total",CFNAIMA3="ma3",CFNAIDIFF="diffusion")
def releases():
    manifest=Path("r1820/sources.csv")
    m=pd.read_csv(manifest if manifest.exists() else root/"progress.csv")
    assert m.status.eq("ok").all() and m.file.is_unique
    items=[]
    for job in m.itertuples():
        f=root/job.file
        assert hashlib.sha256(f.read_bytes()).hexdigest()==job.sha256
        a=pd.read_csv(f,index_col=0,parse_dates=[0])
        a.index=a.index.to_period("M")
        days=parse_qs(urlparse(job.url).query)["vintage_date"][0].split(",")
        assert len(days)==job.n and days[0]==job.start and days[-1]==job.end
        assert a.index.is_unique and list(a)==[job.series+"_"+d.replace("-","") for d in days]
        for key,date in zip(a,days):
            s=a[key].dropna()
            t=s.index.max()
            assert t.end_time<pd.Timestamp(date)
            items.append(dict(series=job.series,date=pd.Timestamp(date),period=str(t),**{"lag"+str(i):s.get(t-i,np.nan) for i in range(7)}))
    z=pd.DataFrame(items)
    assert not z.duplicated(["series","period"]).any()
    if not manifest.exists():out(m,manifest)
    return z
def clocks():
    a=pd.read_csv("r1819/vintages.csv",parse_dates=["release_date","as_of_date"]).set_index("period")
    z=releases()
    for k,col in fields.items():
        d=z[z.series.eq(k)].set_index("period")
        a[col+"_date"]=d.date
        a[col+"_diff"]=a[col]-d.lag0
        a[col+"_book_match"]=a[col+"_diff"].abs().le(.00500001)
        a[col+"_clock_match"]=a.release_date.eq(d.date.reindex(a.index))&a.release_date.notna()
        assert d.index.isin(a.index).all()
        if k=="CFNAI":
            for i in range(1,7):
                d1=a["v"+str(i)]-d["lag"+str(i)]
                z.loc[z.series.eq(k),"gap"+str(i)]=z.loc[z.series.eq(k),"period"].map(d1)
        print(col,len(d),a[[col+"_book_match",col+"_clock_match"]].sum().tolist())
        print(a[a[col+"_date"].notna()&(~a[col+"_book_match"]|~a[col+"_clock_match"])][["release_date",col+"_date",col+"_diff"]].head(9).to_string())
    out(z,"r1820/versions.csv")
    cols=[s for s in a if s.endswith(("_date","_diff","_match"))]
    out(a[cols].reset_index(),"r1820/compare.csv")
    a["dual"]=a.total_book_match&a.ma3_book_match
    a["single"]=a.index<a.total_date.first_valid_index()
    a["eligible"]=a.ok_index&(a.dual|a.single)
    a["clock_dispute"]=a.dual&~(a.total_clock_match&a.ma3_clock_match)
    a["day"]=a[["release_date","ma3_date","total_date"]].max(axis=1).where(a.eligible)
    a["parts"]=a.eligible&a.ok_parts
    a["breadth"]=a.eligible&a.diffusion_book_match&a.diffusion_date.le(a.day)
    assert a.day.dropna().is_monotonic_increasing and a.day.dropna().is_unique
    print(a.groupby(["eligible","single"])[["dual","parts","clock_dispute","breadth"]].agg(["size","sum"]))
    print(a[~a.eligible].index.tolist())
    out(a.reset_index(),"r1821/panel.csv")
    return a
if __name__=="__main__":clocks()
