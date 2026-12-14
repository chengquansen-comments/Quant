from finra214 import get as volume
from signals21 import prices,pd,Path,np,write,lock,json,fit,frame
from urllib.request import Request,urlopen
import time

def stock(k):
    f=Path(".local",f"stock217-{k}.json")
    if not f.exists():
        url="https://api.finra.org/data/group/otcMarket/name/consolidatedShortInterest"
        body={"compareFilters":[dict(fieldName="symbolCode",fieldValue=k,compareType="equal")],"limit":5000}
        request=Request(url,data=json.dumps(body).encode(),headers={"Content-Type":"application/json","Accept":"application/json"})
        b=urlopen(request,timeout=30).read()
        assert all(r["symbolCode"]==k for r in json.loads(b))
        f.write_bytes(b)
    x=pd.DataFrame(json.loads(f.read_bytes()))
    assert x.symbolCode.eq(k).all() and len(x)<5000
    x.index=pd.to_datetime(x.settlementDate)
    assert x.index.is_unique
    a=x.sort_index().loc["2017-12-29":"2026-10-21"]
    cols=["currentShortPositionQuantity","previousShortPositionQuantity","averageDailyVolumeQuantity","daysToCoverQuantity","stockSplitFlag","revisionFlag"]
    lock(a[cols],f"r217/{k}.json")
    prev=a.currentShortPositionQuantity.shift()
    ratio=a.currentShortPositionQuantity/a.averageDailyVolumeQuantity
    usable=a.stockSplitFlag.isna()&a.revisionFlag.isna()&a.currentShortPositionQuantity.gt(0)&a.averageDailyVolumeQuantity.gt(0)
    mismatched=prev.notna()&a.previousShortPositionQuantity.ne(prev)
    daily,_=volume(k)
    overlap=pd.DataFrame(dict(stock=ratio.where(usable),flow=daily.ratio)).dropna()
    out=dict(asset=k,n=len(a),eligible=usable.sum(),split=a.stockSplitFlag.notna().sum(),revised=a.revisionFlag.notna().sum(),
        chain_mismatch=mismatched.sum(),unflagged=(mismatched&usable).sum(),reported_one=a.daysToCoverQuantity.eq(1).sum(),
        reconstructed_under_one=ratio.lt(1).sum(),median_reconstructed=ratio.median(),common_days=len(overlap),
        corr_stock_volume=overlap.stock.corr(overlap.flow))
    return np.log(ratio.where(usable)),out

def reports():
    series={}
    audits=[]
    for k in ["SOXS","SOXL","SOXX"]:
        series[k],r=stock(k)
        audits.append(r)
    print(pd.DataFrame(audits).to_string(index=False))
    write(pd.DataFrame(audits),"r217/coverage.csv")
    f=pd.DataFrame(series)
    us=prices["SOXS"].index
    assert us.is_monotonic_increasing
    i=us.searchsorted(f.index,side="right")+11
    ok=i<len(us)
    g=f.loc[ok].copy()
    g["source"]=g.index
    g.index=us[i[ok]]
    assert g.index.is_unique
    # Reindex against the full settlement calendar, including flagged records.
    v=g.reindex(us,method="ffill",limit=19)
    df,h=frame("SOXS",v.SOXS,v.SOXL)
    return df.assign(sector=v.SOXX,source=v.source).dropna(),g.dropna().index
def forecast(f,ix):
    b=["t","dd","v","down","ew"]
    rows=[]
    days=f[f.index.isin(ix)]
    for q,g in days.groupby(days.index.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["source","y","end"]].copy()
        z["n_train"]=len(tr)
        z["reports_train"]=tr.source.nunique()
        z["last_train_end"]=tr.end.max()
        z["U"]=tr.y.mean()
        for name,v in [("C",b),("S",["down"])]:
            for label,cols in [("",[]),("SOXS",["x"]),("SOXL",["control"]),("SOXX",["sector"])]:
                z[name+label]=fit(tr[v+cols].values,tr.y.values,g[v+cols].values)
        rows.append(z)
    return pd.concat(rows)
def scores(z):
    out=[]
    sep=[]
    t=pd.Timestamp.min
    for d,g in z.iterrows():
        if d>=t:
            t=g.end
            sep.append(g.y)
    a=z.drop(columns=["source","y","end","n_train","reports_train","last_train_end"]).sub(z.y,axis=0).pow(2)
    annual=a.groupby(a.index.year).sum()
    for b in ["S","C"]:
        x=b+"SOXS"
        def gain(u):
            return 1-u[x]/u[b]
        strong=(a[b]-a[x]).nlargest(2).index
        out.append(dict(base=b,n=len(z),events=int(z.y.sum()),first=z.index[0].date(),last=z.index[-1].date(),
            separated=len(sep),separated_events=int(sum(sep)),min_training_reports=z.reports_train.min(),max_training_reports=z.reports_train.max(),
            original=a[b].mean(),U=a.U.mean(),SOXS=a[x].mean(),SOXL=a[b+"SOXL"].mean(),SOXX=a[b+"SOXX"].mean(),
            gain=gain(a.sum()),worst_year=gain(annual.rsub(a.sum(),axis=1)).min(),
            omit_two=gain(a.drop(strong).sum()),**{str(i):v for i,v in gain(annual).items()}))
    return pd.DataFrame(out)
if __name__=="__main__":
    for folder in ["r217","r218"]:
        Path(folder).mkdir(exist_ok=True)
    f,ix=reports()
    z=forecast(f,ix)
    z.to_csv(".local/r218.csv",lineterminator="\n")
    a=scores(z)
    write(a,"r218/diagnosis.csv")
    print(a.to_string(index=False))
