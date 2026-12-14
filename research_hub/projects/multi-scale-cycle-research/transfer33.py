from signals21 import connect,lock,prices,panel
from validate30 import paired,pd,np,Path,subprocess,json,write,ridge,C,HAR
freeze="9786660c1ac499d848b49e5531b514518cd70bc6"
for file in ["freeze33.md","screen.py","calendar28.py","validate30.py","stress31.py","snapshot.json"]:
    assert subprocess.check_output(["git","show",freeze+":./"+file]).replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
def candles(k):
    d=connect("bars")
    assert k in ["BNBUSDT","SOLUSDT"]
    a=d.sql(f"""select session,high,low,close from bars where source='binance' and symbol='{k}'
     and market='spot' and interval='1d' and adjustment='raw' and quality='PASS' order by session""").df()
    a["day"]=pd.to_datetime(a.pop("session"))
    assert a.day.is_unique and a.close.between(a.low,a.high).all() and (a.high>a.low).all()
    a=a.set_index("day")
    lock(a,"r33/"+k+".json")
    return a.reindex(pd.date_range(a.index.min(),a.index.max(),name="day"))
def matrix(k):
    a=candles(k)
    prices[k]=a.close
    r=np.log(np.log(a.high/a.low))
    f,_=panel(k,r)
    f["today"]=r
    f["mean7"]=r.rolling(7).mean()
    f["mean30"]=r.rolling(30).mean()
    f["ema"]=r.ewm(alpha=.06,adjust=False).mean()
    f["end"]=r.index.to_series().shift(-1)
    f["dow"]=f.end.dt.dayofweek
    f["weekend"]=(f.dow>=5).astype(float)
    f["y"]=r.shift(-1)
    return f.join(pd.get_dummies(f.dow.astype("Int64"),prefix="d",dtype=float)).dropna()
def one(k):
    f=matrix(k)
    z=[]
    for q,g in f.loc["2024":].groupby(lambda d:d.to_period("Q")):
        tr=f[f.end<q.start_time]
        assert len(tr)>=500
        p=g[["y"]].copy()
        p["type"]=g.dow.map(tr.groupby("dow").y.mean())
        for base,w,x,c in [("C","X","full",C),("HAR","Hplus","Hfull",HAR)]:
            p[base]=ridge(tr,g,c)
            p[w]=ridge(tr,g,c+["weekend"])
            p[x]=ridge(tr,g,c+["d_"+str(i) for i in range(7)])
        z.append(p)
    z=pd.concat(z)
    assert z.index.equals(pd.date_range("2024-01-01","2026-10-20"))
    z.to_csv(".local/r33-"+k+".csv",lineterminator="\n")
    a=z.drop(columns="y").sub(z.y,axis=0).pow(2)
    loss=a.mean()
    year=a.groupby(a.index.year).sum()
    omit=year.rsub(a.sum(),axis=1)
    out=dict(freeze=freeze,n=len(z),loss=loss.to_dict(),tests={})
    failed=[]
    for base,w,x in [("C","X","full"),("HAR","Hplus","Hfull")]:
        b=paired(a[w],a[x])
        b.update(skill=1-loss[x]/loss[w],annual=(1-year[x]/year[w]).to_dict(),min_year_out=(1-omit[x]/omit[w]).min())
        out["tests"][base]=b
        for label,flag in dict(skill=b["skill"]>=.01,years=min(b["annual"].values())>0,omit=b["min_year_out"]>0,
            omit2=b["omit2"]>0,alternatives=loss[x]<min(loss[base],loss.type),
            p28=b["28"]["adjusted"]<=.05,p84=b["84"]["adjusted"]<=.05).items():
            if not flag:
                failed.append(base+"."+label)
        print(k,base,b["skill"],b["annual"],b["28"]["adjusted"],b["84"]["adjusted"])
    out.update(status="REJECTED" if failed else "HISTORICAL_PREDICTIVE",failed=failed)
    print(failed)
    return out
if __name__=="__main__":
    Path("r33").mkdir(exist_ok=True)
    Path("r33/results.json").write_text(json.dumps({k:one(k) for k in ["SOLUSDT","BNBUSDT"]},indent=2,allow_nan=False)+"\n",encoding="utf8")
