from signals21 import pd,np,Path,lock,json,write
from validate30 import paired,subprocess
from update import read,put
freeze="6fdfdbfa6bbc3376728378ba60da09d46d644d42"
for name in ("freeze160.md","venue95.py","r95/btcusd.json","r95/ethusd.json","r30/results.json","validate30.py","freeze30.md"):
    assert subprocess.check_output(["git","show",freeze+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
def candles(k):
    key=k[:3].lower()+"usd"
    rows=[]
    for file in sorted(Path(".local").glob(key+"95*.json")):
        payload=json.loads(file.read_bytes())["data"]
        assert payload["pair"].lower().replace("/","")==key
        rows.extend(payload["ohlc"])
    a=pd.DataFrame(rows)
    a.index=pd.to_datetime(a.timestamp.astype(int),unit="s")
    assert a.index.equals(a.index.normalize())
    a=a[["close","volume","low","high","open"]].astype(float)
    assert a.groupby(level=0).nunique().max().max()==1
    a=a[~a.index.duplicated()].sort_index()
    lock(a[["close","volume","low","high"]],"r95/"+key+".json")
    assert a.close.between(a.low,a.high).all() and a.open.between(a.low,a.high).all()
    return a.loc["2024-01-02":"2026-10-21"]
def test(k):
    a=candles(k)
    z=pd.read_csv(".local/r30-"+k+".csv",index_col="day",parse_dates=["day","end"])
    prior=read("r30/results.json")[k]
    assert len(z)==1024 and z.end.tolist()==list(a.index)
    assert a.volume.gt(0).all() and a.high.gt(a.low).all() and a.low.gt(0).all()
    assert (z.index+pd.Timedelta(days=1)).equals(a.index)
    models=["today","mean7","ema","U","type","C","X","HAR","Hplus"]
    for b in models:
        assert abs(prior[b]-(z.y-z[b]).pow(2).mean())<1e-12
    label=np.log(np.log(a.high/a.low)).to_numpy()
    delta=label-z.y
    check=dict(asset=k,n=len(z),corr=np.corrcoef(z.y.values,label)[0,1],median_abs=delta.abs().median(),
        max_abs=delta.abs().max(),largest_target=z.loc[delta.abs().idxmax(),"end"].date())
    z["y"]=label
    z.to_csv(".local/r160-"+k+".csv",lineterminator="\n")
    loss=z[models].sub(z.y,axis=0).pow(2)
    yr=loss.groupby(z.index.year).sum()
    group=loss.groupby(z.weekend).sum()
    out=dict(freeze=freeze,n=len(z),weekends=int(z.weekend.sum()),mse=loss.mean().to_dict(),tests={})
    fail=[]
    for base,x in [("C","X"),("HAR","Hplus")]:
        def gain(v):
            return 1-v[x]/v[base]
        p=paired(loss[base],loss[x])
        r=dict(skill=gain(loss.sum()),annual=gain(yr).to_dict(),min_year=gain(yr.rsub(loss.sum(),axis=1)).min(),
            weekday=gain(group)[0.],weekend=gain(group)[1.],bootstrap=p)
        for label,valid in dict(gain=r["skill"]>=.01,years=min(r["annual"].values())>0,omit=r["min_year"]>0,
            omit_two=p["omit2"]>0,groups=min(r["weekday"],r["weekend"])>=-.01,
            opponents=loss[x].mean()<loss.drop(columns=["X","Hplus"]).mean().min(),
            p28=p["28"]["adjusted"]<=.05,p84=p["84"]["adjusted"]<=.05).items():
            if not valid:
                fail.append(base+"."+label)
        out["tests"][base]=r
        print(k,base,r["skill"],r["annual"],p["omit2"],p["28"]["adjusted"],p["84"]["adjusted"])
    out.update(failed=fail,status="BLOCKED" if z.weekend.value_counts().min()<150 else ("REJECTED" if fail else "HISTORICAL_TRANSFER_ONLY"))
    print(check,out["status"],fail)
    return check,out
if __name__=="__main__":
    for folder in ("r159","r160"):
        Path(folder).mkdir(exist_ok=True)
    checks=[]
    results={}
    for k in ("BTCUSDT","ETHUSDT"):
        check,results[k]=test(k)
        checks.append(check)
    write(pd.DataFrame(checks),"r159/labels.csv")
    put("r160/results.json",results)
