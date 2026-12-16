"""GDP-NOW-FIRST 1.0. Explicit 2014Q2 live start. Data-only parsing and no embedded workbook code."""
from atl_archive import root,files,base,Path,out,pd,np,hashlib,put,read,sources,dates
import openpyxl as xl
def worksheet(book,name):
    data=book[name].values
    next(data)
    return pd.DataFrame(data).dropna(how="all")
def run():
    digest={f:dict(url=base+f if f in files else sources[f],sha256=hashlib.sha256((root/f).read_bytes()).hexdigest(),
          size=(root/f).stat().st_size) for f in files+list(sources) if (root/f).exists()}
    p=Path("r1386/sources.json")
    if p.exists():
        static=read(p)
        assert all(name in digest and digest[name]==static[name] for name in files)
        assert all(digest[k]==static[k] for k in digest)
    else:
        p.parent.mkdir(exist_ok=True)
        put(p,digest)
    book=xl.load_workbook(root/files[0],read_only=True,data_only=True)
    x=worksheet(book,"TrackingArchives")
    c=worksheet(book,"ContribArchives")
    z=worksheet(book,"TrackRecord").dropna(subset=[0]).set_index(0)
    assert len(x)==1909 and x[[0,1]].equals(c[[0,1]]) and x[0].is_unique and x[0].is_monotonic_increasing
    assert (x[32]-x[0]).dt.days.eq(x[33]).all()
    assert x[1].dt.to_period("Q").min()==pd.Period("2014Q2")
    assert x.groupby(1)[32].nunique().max()==x.groupby(1)[31].nunique().max()==1
    assert (x[27]-c[23]).abs().max()<.00005 and (c[23]-c[[2,5,12,21]].sum(axis=1)).abs().max()<1e-8
    panel=pd.DataFrame(dict(day=x[0],quarter=x[1].dt.to_period("Q"),now=x[27],sales=x[28],private=x[30],
                    headline=c[23],consumption=c[2],investment=c[5],government=c[12],external=c[21],
                    stocks=c[22],fixed=c[6],equipment=c[8],release=x[35],first=x[31],tracking_day=x[32],record_day=x[1].map(z[3]),
                    public_date=x[0].isin(pd.to_datetime(dates("GDPNOW")))))
    panel["growth_gap"]=panel.now-panel.headline
    v=panel.groupby("quarter").agg(rows=("day","size"),first_date=("day","min"),last_date=("day","max"),
                now=("now","last"),actual=("first","last"),tracking=("tracking_day","first"),record=("record_day","first"),
                date_overlap=("public_date","sum")).reset_index()
    v["dates_differ"]=v.tracking.ne(v.record)
    v["possible_same_day"]=v.last_date.ge(v.tracking)
    assert len(v)==50
    assert np.allclose(v.now,z[1].reindex(v.quarter.dt.to_timestamp(how="end").dt.normalize()).to_numpy(float),atol=1e-6)
    out(v,"r1386/quarters.csv")
    out(panel,".local/tracking1386.csv")
    other=xl.load_workbook(root/files[1],read_only=True,data_only=True)
    calendar=[]
    for k in ["PostedUpdates","InternalUpdates"]:
        f=worksheet(other,k)
        for i,row in f.iterrows():
            if isinstance(row[1],pd.Timestamp) or hasattr(row[1],"year"):
                calendar.append(dict(sheet=k,day=pd.Timestamp(row[1]),description=str(row[0]),source_time=str(row[2])))
    schedule=pd.DataFrame(calendar)
    schedule["after_cutoff"]=schedule.day>pd.Timestamp("2026-12-15")
    out(schedule,"r1386/schedule.csv")
    print(len(panel),len(calendar),v[v.dates_differ|v.possible_same_day].to_string(index=False))
if __name__=="__main__":run()
