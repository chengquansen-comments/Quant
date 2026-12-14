from signals21 import prices,Path,pd,np,lock,write,fit,panel,hashlib,json
from screen import first_release
from validate30 import paired
import gzip,urllib.request

def history():
    series=[]
    for k in ("DAAA","DBAA","DGS2","DGS10"):
        p=Path(".local",k+"186.csv")
        if not p.exists():
            url="https://fred.stlouisfed.org/graph/fredgraph.csv?id="+k
            p.write_bytes(urllib.request.urlopen(url,timeout=45).read())
        a=pd.read_csv(p,index_col=0,parse_dates=[0])
        assert a.index.is_unique and a.index.is_monotonic_increasing
        series.append(a[k])
    x=pd.concat(series,axis=1,sort=True).loc["2001":"2026-10-21"]
    lock(x,"r186/input.json")
    old=first_release("DGS2").value
    overlap=x.DGS2.dropna().to_frame().join(old.rename("first"),how="inner").dropna()
    print("short",len(overlap),int((overlap.DGS2!=overlap["first"]).sum()))
    return x

def vintage(x):
    rows=[]
    target=Path("r186/snapshots.csv")
    for y in (2018,2020,2024,2025):
        for k in ("DAAA","DBAA"):
            p=Path(".local",k+str(y)+"-04-30.csv")
            if not p.exists():
                url=f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id={k}&vintage_date={y}-04-30&cosd={y}-01-01&coed={y}-04-30"
                p.write_bytes(urllib.request.urlopen(url,timeout=45).read())
            a=pd.read_csv(p,index_col=0,parse_dates=[0])
            if a.empty or list(a)!=[k+f"_{y}0430"]:
                continue
            a=a.dropna()
            assert a.index.max()<=pd.Timestamp(f"{y}-04-30")
            b=x[k].reindex(a.index)
            assert b.notna().all()
            e=(b-a.iloc[:,0]).abs()
            rows.append(dict(vintage=f"{y}-04-30",series=k,n=len(a),last=a.index.max().date(),
                different=int(e.gt(1e-10).sum()),max_diff=e.max(),sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    z=pd.DataFrame(rows)
    assert len(z)==8
    if target.exists():
        assert pd.read_csv(target).sha256.tolist()==z.sha256.tolist()
    write(z,target)
    print(z.drop(columns="sha256").to_string(index=False))

def make(data,k):
    if k=="legacy":
        b=gzip.decompress(Path("H:/Quant/data/local/ai_all_weather/market/raw/SOXX.json.gz").read_bytes())
        assert hashlib.sha256(b).hexdigest()=="0f2e83b91ce6621d1b6ff97112bdbb5cad48be0ba756a113590ccd8622b61f89"
        a=json.loads(b)["chart"]["result"][0]
        prices[k]=pd.Series(a["indicators"]["quote"][0]["close"],index=pd.to_datetime(a["timestamp"],unit="s").normalize()).loc[:"2016-10-12"]
    c=prices[k]
    ix=c.index
    v=data.reindex(ix).dropna().diff(63).dropna()
    z=pd.DataFrame(dict(short=v.DGS2,slope=v.DGS10-v.DGS2,longrate=v.DGS10,credit=v.DBAA-v.DAAA))
    ix0=ix.get_indexer(z.index)+3
    u=z[ix0<len(ix)].copy()
    u["source"]=u.index
    u.index=ix[ix0[ix0<len(ix)]]
    aligned=u.reindex(ix,method="ffill")
    aligned=aligned[(aligned.index-aligned.source).dt.days<=10]
    f=panel(k,c)[0].join(aligned.drop(columns="source")).dropna()
    return f,z
def estimate(f):
    rows=[]
    for q,g in f.groupby(f.index.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["end","y"]].copy()
        z["n_train"]=len(tr)
        z["last_train_end"]=tr.end.max()
        for b,features in [("S",["down"]),("C",["t","dd","v","down","ew"])]:
            for key,cols in [("raw",[]),("long",["longrate"]),("",["short","slope"]),("plus",["short","slope","credit"])]:
                names=features+cols
                z[b+key]=fit(tr[names].values,tr.y.values,g[names].values)
        rows.append(z)
    return pd.concat(rows)

def stats(k,z):
    a=z.drop(columns=["y","last_train_end","end","n_train"]).sub(z.y,axis=0).pow(2)
    year=a.groupby(a.index.year).sum()
    rows=[]
    for b in ("S","C"):
        p=b+"plus"
        def gain(x):
            return 1-x[p]/x[b]
        y=gain(year)
        trim=paired(a[b],a[p])["omit2"]
        omit=gain(year.rsub(a.sum(),axis=1))
        rows.append(dict(window=k,model=b,n=len(z),first=z.index[0].date(),last=z.index[-1].date(),events=z.y.sum(),
            prices=a[b+"raw"].mean(),long_only=a[b+"long"].mean(),base=a[b].mean(),new=a[p].mean(),
            gain=gain(a.sum()),positive=int(y.gt(0).sum()),total=len(y),min_year=omit.min(),
            omit_crisis=omit[2008 if k=="legacy" else 2020],omit2=trim,**{str(i):val for i,val in y.items()}))
    return rows
if __name__=="__main__":
    for tag in ("r186","r187"):
        Path(tag).mkdir(exist_ok=True)
    x=history()
    vintage(x)
    rows=[]
    profiles=[]
    for k in ["legacy","SOXX"]:
        f,z=make(x,k)
        profiles.append(dict(window=k,n=len(z),corr_short=z.short.corr(z.credit),corr_slope=z.slope.corr(z.credit),
            same_sign=int((z.short*z.credit>0).sum()),opposite=int((z.short*z.credit<0).sum())))
        m=estimate(f)
        m.to_csv(".local/r187-"+k+".csv",lineterminator="\n")
        rows+=stats(k,m)
    a=pd.DataFrame(rows)
    write(a,"r187/comparison.csv")
    write(pd.DataFrame(profiles),"r186/correlation.csv")
    print(a.iloc[:,:15].to_string(index=False))
