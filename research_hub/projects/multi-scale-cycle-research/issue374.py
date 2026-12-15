from forward272 import pd,np,extend,observed,datetime,timezone,storage,ridge,dataset,Path,hashlib,subprocess,read
from update import put
from score313 import score
from score274 import verify
def timing(ts):
    if ts.astimezone(timezone.utc).date().isoformat()!="2026-12-15":raise ValueError("issuance closed")
def run():
    target=pd.Timestamp("2026-12-16")
    old=verify()
    original=read("r272/receipt.json")["inputs"]
    frozen={r["asset"]:r["minute_hash"] for r in score(storage)["results"]}
    f=extend()[0]
    output=[]
    for day,check in [("2026-12-13",original),("2026-12-14",frozen)]:
        values,current=observed(day,storage,check)
        t=pd.Timestamp(day)
        assert t==f.index[-1]+pd.Timedelta(days=1)
        f.loc[t]=values
        for k in ("z","q"):
            d,s,c,w=dataset(f,k,1)
            train=d[d.end<"2026-10-01"]
            assert len(train)==2136 and train.end.max()==pd.Timestamp("2026-09-30")
            end=t+pd.Timedelta(days=2)
            x=pd.DataFrame(index=[end-pd.Timedelta(days=1)])
            for key in ["z","q","btc","eth"]:
                for n in [1,7,30]:
                    hist=f[key].tail(n)
                    assert hist.notna().all()
                    x[key+str(n)]=hist.mean()
            x["weekend"]=float(end.dayofweek>=5)
            for j in range(7):x["dow_"+str(j)]=float(j==end.dayofweek)
            forecasts=dict(U=train.y.mean(),latest=f.at[t,k],priorweek=f.at[end-pd.Timedelta(days=7),k])
            for tag,cols in [("S",s),("C",c)]:
                for suffix,features in [("",[]),("full",w),("weekend",["weekend"])]:
                    forecasts[tag+suffix]=ridge(train,x,cols+features)[0]
            if end<target:
                assert set(old[k])==set(forecasts) and all(abs(old[k][m]-v)<1e-12 for m,v in forecasts.items())
            else:
                assert end==target
                output.append(dict(target=k,observed=day,label=str(end.date()),n_train=len(train),training_through=str(train.end.max().date()),**forecasts))
    return pd.DataFrame(output),frozen
def issue():
    dst=Path("r374")
    p=dst/"predictions.csv"
    stamp=dst/"receipt.json"
    if not p.exists():timing(datetime.now(timezone.utc))
    commit=subprocess.check_output(["git","log","--format=%H","--reverse","--","freeze374.md"]).decode().splitlines()[0]
    for name in ("freeze374.md","forward272.py","calendar28.py","joint265.py","score313.py","score274.py"):
        assert subprocess.check_output(["git","show",commit+":./"+name])==Path(name).read_bytes().replace(b"\r\n",b"\n")
    rows,refs=run()
    assert rows.shape==(2,14) and rows.notna().all(axis=None)
    b=rows.to_csv(index=False,float_format="%.14g",lineterminator="\n").encode()
    h=hashlib.sha256(b).hexdigest()
    if p.exists():
        assert p.read_bytes().replace(b"\r\n",b"\n")==b and read(stamp)["sha256_lf"]==h
    else:
        ts=datetime.now(timezone.utc)
        timing(ts)
        dst.mkdir(exist_ok=True)
        assert not stamp.exists()
        with p.open("xb") as f:f.write(b)
        put(stamp,dict(freeze=commit,model="CO-RISK 1.1 lag=1",recorded_utc=ts.isoformat(),sha256_lf=h,
            inputs=refs,origins=1,scored=0,status="PENDING_LABELS"))
    print(rows.to_string(index=False))
if __name__=="__main__":issue()
