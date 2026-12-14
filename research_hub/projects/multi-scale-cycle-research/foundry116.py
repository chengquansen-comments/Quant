from signals21 import pd,np,prices,Path,json,hashlib,write
from calendar28 import ridge
import urllib.request
def validate():
    p=Path(".local/twrev115.bin")
    if not p.exists():
        url="https://api.finmindtrade.com/api/v4/data?dataset=TaiwanStockMonthRevenue&data_id=2330&start_date=2014-01-01&end_date=2026-10-21"
        p.write_bytes(urllib.request.urlopen(url,timeout=30).read())
    raw=pd.DataFrame(json.loads(p.read_bytes())["data"])
    assert raw.stock_id.eq("2330").all()
    raw.index=pd.PeriodIndex.from_fields(year=raw.revenue_year,month=raw.revenue_month,freq="M")
    assert raw.index.is_unique
    src=pd.read_csv("r115/sources.csv",parse_dates=["announced"],dtype={"month":str})
    src.index=pd.PeriodIndex(src.month,freq="M")
    assert src.index.equals(pd.period_range("2014-01","2026-09",freq="M"))
    values=raw.revenue.reindex(src.index)
    assert values.notna().all() and values.gt(0).all()
    digest=hashlib.sha256(values.to_csv(lineterminator="\n").encode()).hexdigest()
    path=Path("r115/revenue.sha256")
    if path.exists():
        assert digest==path.read_text().strip()
    else:
        path.write_text(digest+"\n",encoding="utf8")
    ir=Path(".local/ir115.csv")
    if ir.exists():
        ref=pd.read_csv(ir)
        assert list(src.month)==list(ref.month)
        diff=ref.million.values*1000000-values
        assert diff.eq(src.difference_ntd).all()
    approved=src.announced.notna()&src.difference_ntd.abs().le(500000)
    assert (src.announced.dropna().dt.to_period("M").index+1==src.announced.dropna().dt.to_period("M")).all()
    print("months",len(src),"press",src.announced.count(),"accepted",approved.sum())
    dates=src.announced.where(approved)
    visible=pd.concat([dates.shift(i) for i in [0,1,12,13]],axis=1).max(axis=1,skipna=False)
    yoy=np.log(values.where(approved)).diff(12)
    out=pd.DataFrame(dict(visible=visible,level=yoy,x=yoy.diff()))
    report=pd.DataFrame(dict(months=src.month,press=src.announced.notna(),valid=approved,complete=visible.notna()))
    write(report.groupby(report.index.year).sum(numeric_only=True).rename_axis("year").reset_index(),"r115/coverage.csv")
    return out.dropna()
def align(x):
    c=np.log(prices["SOXX"]/prices["QQQ"])
    f=pd.DataFrame(dict(s=c.diff(63),trend=c.diff(21),dd=c-c.rolling(63).max(),vol=c.diff().rolling(21).std(),
             end=c.index.to_series().shift(-21),y=c.shift(-21)-c))
    pos=f.index.searchsorted(x.visible,side="right")+2
    mask=(pos<len(f))&(x.visible>=f.index.min())
    g=x.loc[mask].copy()
    g.index=f.index[pos[mask]]
    assert g.index.is_unique and g.index.is_monotonic_increasing
    return g.join(f).dropna()
def evaluate(f):
    rows=[]
    for q,g in f.groupby(f.index.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<36:
            continue
        z=g[["x","y","end"]].copy()
        z["zero"]=0.
        z["U"]=tr.y.mean()
        z["train"]=len(tr)
        for name,cols in [("S",["s"]),("C",["s","trend","dd","vol"])]:
            for suffix,v in [("",[]),("plus",["x"]),("level",["level"])]:
                z[name+suffix]=ridge(tr,g,cols+v)
        rows.append(z)
    z=pd.concat(rows)
    z.to_csv(".local/r116.csv",lineterminator="\n")
    a=z.drop(columns=["x","y","end","train"]).sub(z.y,axis=0).pow(2)
    yr=a.groupby(a.index.year).sum()
    quarters=a.groupby(a.index.to_period("Q")).sum()
    out=[]
    split=pd.Series(False,index=z.index)
    cut=pd.Timestamp.min
    for day,t in z.end.items():
        if day>=cut:
            cut=t
            split[day]=True
    groups=z.assign(positive=z.x>0,separated=split)
    write(groups.groupby([z.index.year.rename("year"),"positive"]).agg(n=("x","size"),
         separate=("separated","sum")).reset_index(),"r116/support.csv")
    for k in ("C","S"):
        p=k+"plus"
        worst=quarters[k]-quarters[p]
        def gain(g):
            return 1-g[p]/g[k]
        out.append(dict(model=k,n=len(z),eligible=len(f),first=z.index[0].date(),last=z.index[-1].date(),max_train=z.train.max(),
            separated=split.sum(),positive=(split&(z.x>0)).sum(),negative=(split&(z.x<0)).sum(),zero=a.zero.mean(),U=a.U.mean(),
            base=a[k].mean(),candidate=a[p].mean(),level=a[k+"level"].mean(),gain=gain(a.sum()),
            worst_omit=gain(yr.rsub(a.sum(),axis=1)).min(),omit_two=gain(quarters.drop(worst.nlargest(2).index).sum()),
            **{str(i):v for i,v in gain(yr).items()}))
    print(pd.DataFrame(out).to_string(index=False))
    write(pd.DataFrame(out),"r116/diagnosis.csv")
if __name__=="__main__":
    Path("r116").mkdir(exist_ok=True)
    evaluate(align(validate()))
