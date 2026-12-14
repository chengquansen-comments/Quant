import urllib.request,json
from morning101 import B,inputs,evaluate,pd,np,fit,ridge,write,Path
from signals21 import lock
def taiwan():
    files={"2330":"finmind","2454":"2454","2303":"2303","TAIEX":"TAIEX"}
    out={}
    for k,name in files.items():
        p=Path(".local",name+"106.bin")
        if not p.exists():
            url="https://api.finmindtrade.com/api/v4/data?dataset=TaiwanStockPrice&data_id="+k+"&start_date=2016-01-01&end_date=2026-10-21"
            p.write_bytes(urllib.request.urlopen(url,timeout=20).read())
        raw=json.loads(p.read_bytes())
        assert raw["status"]==200
        a=pd.DataFrame(raw["data"])
        a.index=pd.to_datetime(a.date)
        assert a.index.is_unique and a.index.is_monotonic_increasing and a.stock_id.eq(k).all()
        valid=a.Trading_Volume.gt(0)&a["min"].gt(0)&a.open.between(a["min"],a["max"])&a.close.between(a["min"],a["max"])
        out[k]=np.log(a.close/a.open).where(valid)
        print(k,len(a),valid.sum())
    a=pd.DataFrame(out)
    lock(a,"r106/inputs.json")
    a["TW"]=a[["2330","2454","2303"]].mean(axis=1,skipna=False)-a.TAIEX
    return a
def panel():
    a=taiwan()
    f=inputs()
    f["g2"]=f.g.pow(2)
    f=f.join(a[["TW","TAIEX"]])
    tai=(f.index+pd.Timedelta(hours=13,minutes=30)).tz_localize("Asia/Taipei")
    ny=(f.index+pd.Timedelta(hours=9,minutes=20)).tz_localize("America/New_York")
    gap=(ny-tai).total_seconds()/60
    assert min(gap)>=470
    f["minutes"]=gap
    p=f.groupby(f.index.year).agg(pre_open=("g","size"),common=("TW","count"),shortest=("minutes","min"),longest=("minutes","max"))
    write(p.reset_index(),"r106/coverage.csv")
    print(p.sum().iloc[:2])
    return f
def forecast(f,k,start="2017",stop="2023"):
    s=["down","g"]
    c=B+["g","abs_g","g2"]
    a=f.assign(y=f[k],end=f["end_"+k]).dropna(subset=c+["y","end","TAIEX","TW"])
    a=a[a.end<stop]
    parts=[]
    for q,g in a[a.index>=start].groupby(lambda t:t.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["end","g","y"]].copy()
        z["n_train"]=len(tr)
        z["last_label"]=tr.end.max()
        z["U"]=tr.y.mean()
        if k=="remaining":
            z["zero"]=0.
        for name,cols in [("gap",["g"]),("S",s),("C",c),("Sn",s+["TAIEX"]),("Cn",c+["TAIEX"]),
            ("Splus",s+["TW"]),("Cplus",c+["TW"])]:
            z[name]=ridge(tr,g,cols) if k=="remaining" else fit(tr[cols].values,tr.y.values,g[cols].values)
        parts.append(z)
    return pd.concat(parts)
if __name__=="__main__":
    for folder in ("r106","r107"):
        Path(folder).mkdir(exist_ok=True)
    f=panel()
    rows=[]
    for k in ["risk","remaining"]:
        z=forecast(f,k)
        z.to_csv(".local/r107-"+k+".csv",lineterminator="\n")
        r=evaluate(z,k)
        rows.append(r)
    a=pd.DataFrame(rows).rename(columns={"Sn":"S_index","Cn":"C_index"})
    write(a,"r107/scores.csv")
    print(a[["id","n","C_gain","S_gain","C_min_year","C_omit2","outcome"]].to_string(index=False))
