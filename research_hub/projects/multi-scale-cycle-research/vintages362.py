from get360 import targets,Path
from signals21 import pd,np,write,hashlib
from update import read
cols=["FlowInExNtv","FlowOutExNtv","SplyExNtv","BlkCnt","AssetEODCompletionTime"]
def load():
    raw={}
    log=[]
    for k,t,p in reversed(list(targets())):
        item=dict(commit=k,utc=t,status="missing")
        log.append(item)
        if not p.exists():continue
        b=p.read_bytes()
        sha=hashlib.sha256(b).hexdigest()
        a=pd.read_csv(p,index_col=0,parse_dates=[0])
        item.update(sha=sha,latest=a.index[-1].date())
        assert a.index.is_unique and a.index.is_monotonic_increasing
        if not set(cols)<=set(a.columns):
            item.update(status="incomplete_schema")
            continue
        stamp=pd.Timestamp(t).tz_localize(None)
        a=a[cols].copy()
        a["net"]=a.FlowInExNtv-a.FlowOutExNtv
        a["stock_error"]=a.SplyExNtv.diff()-a.net
        a["done"]=pd.to_datetime(a.AssetEODCompletionTime,unit="s")
        z=a[a.index<stamp.normalize()].dropna()
        z=z[z.done<stamp]
        item.update(status="OK",eligible=len(z),cutoff=z.index[-1].date(),flow_rows=int(a.net.notna().sum()),
            accounting_peak=z.stock_error.abs().max(),accounting_med=z.stock_error.abs().median(),
            earliest=z.index[0].date(),same_as_356=sha==read("r356/inputs.json")["btc356.csv"])
        raw[stamp]=a
    return raw,pd.DataFrame(log)
def compare(raw):
    rows=[]
    stamps=list(raw)
    for i,j in zip(stamps,stamps[1:]):
        x,y=raw[i],raw[j]
        common=x.index.intersection(y.index)
        for name in cols+["net","stock_error"]:
            for age,h in [("recent",common[common>=i.normalize()-pd.Timedelta(days=30)]),("earlier",common[common<i.normalize()-pd.Timedelta(days=30)])]:
                delta=y.loc[h,name]-x.loc[h,name]
                t=delta.dropna().abs()
                if t.empty:continue
                rows.append(dict(first=i.date(),second=j.date(),age=age,field=name,n=len(t),changed=t.gt(0).sum(),
                    beyond=t.gt(1e-8).sum(),peak=t.max(),largest_day=t.idxmax().date() if t.max()>0 else None,
                    reversed=(x.loc[h,name]*y.loc[h,name]).lt(0).sum()))
    return pd.DataFrame(rows)
def flow(a,day):
    ix=pd.date_range(end=day,periods=8)
    t=a.loc[ix]
    assert t[cols].notna().all(axis=None) and t.SplyExNtv.iloc[0]>0
    return t.net.iloc[1:].sum()/t.SplyExNtv.iloc[0]
def weekly(raw):
    last=raw[max(raw)]
    out=[]
    for stamp,x in raw.items():
        ok=x[cols].notna().all(axis=1)&x.done.lt(stamp)&(x.index<stamp.normalize())
        latest=ok[ok.rolling(8).sum().eq(8)].index.max()
        a,b=flow(x,latest),flow(last,latest)
        out.append(dict(commit_day=stamp.date(),last=latest.date(),original_bp=1e4*a,final_bp=1e4*b,change_bp=(b-a)*1e4,opposite=a*b<0))
    return pd.DataFrame(out)
if __name__=="__main__":
    for n in [360,361,362]:Path(f"r{n}").mkdir(exist_ok=True)
    raw,a=load()
    assert len(raw)>=2
    b=compare(raw)
    c=weekly(raw)
    write(a,"r360/inputs.csv")
    write(b,"r361/changes.csv")
    write(c,"r362/weekly.csv")
    print(a[["utc","status","cutoff","accounting_peak","accounting_med","same_as_356"]].to_string(index=False))
    print(b.groupby(["field","age"])[["n","beyond","reversed"]].sum())
    print(c.round(5).to_string(index=False))
