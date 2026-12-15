from issue312 import datetime,timezone,ny,pd,np,Path,read,ridge,schedule,hashlib,subprocess
from new297 import more,targets,storage,parse
from score313 import verify,score,ASSETS
from update import put
freeze="2bb74db51673e3ca4c0bc2f5ec7fad6097b8f06a"
target=pd.Timestamp("2026-12-15")
prior=target-pd.Timedelta(days=1)
def timing(ts):
    v=ts.astimezone(ny)
    if v.date()!=target.date() or (v.hour,v.minute)>=(9,20):raise ValueError("issue window closed")
def build(k,sha,ref):
    a=pd.concat([targets(k),more(k)])
    x=parse(storage/f"{k}-1m-2026-12-14.zip",sha).tz_convert(ny).tz_localize(None)
    def value(start):
        g=x.reindex(pd.date_range(prior+pd.Timedelta(minutes=start),periods=390 if start==570 else 105,freq="min"))
        assert g.notna().all(axis=None) and g.gt(0).all(axis=None)
        return np.log(np.log(g[2].max()/g[3].min()))
    assert a.index[-1]==pd.Timestamp("2026-12-11") and a.tail(21).notna().all(axis=None)
    a.loc[prior]=[value(825),value(570)]
    a=a.reindex(a.index.append(pd.DatetimeIndex([target])))
    a["scheduled"]=a.index.isin(schedule()).astype(float)
    assert a.loc[[prior,target],"scheduled"].eq(0).all()
    a["lastmonth"]=(a.index.month%3==0).astype(float)
    controls=["lastmonth"]
    for name,g in [("weekday",a.index.dayofweek),("slot",np.minimum(3,(a.index.day-1)//7))]:
        d=pd.get_dummies(g,prefix=name,dtype=float)
        d.index=a.index
        a=a.join(d)
        controls.extend(d.columns)
    for key in ["y","whole"]:
        for n,h in [(1,1),(5,4),(21,15)]:a[key+str(n)]=a[key].shift().rolling(n,min_periods=h).mean()
    train=a[a.index<"2026-10-01"].drop(columns="whole").dropna()
    assert train.index.max()==pd.Timestamp("2026-09-30") and len(train)>=500
    def project(day):
        row=dict(U=train.y.mean(),W=train.y[train.index.dayofweek==day.dayofweek].mean(),A=train.y[train.scheduled.eq(0)].mean())
        for m,keys in [("S",["y"]),("C",["y","whole"])]:
            v=[n+str(j) for n in keys for j in (1,5,21)]+controls
            for tag,cols in [("",v),("x",v+["scheduled"])]:row[m+tag]=ridge(train,a.loc[[day]],cols)[0]
        return row
    for key,v in project(prior).items():assert abs(v-ref[key])<1e-12
    return dict(asset=k,version="MEETING-RANGE-1.0",day=target.date(),observed=prior.date(),scheduled=0,n_train=len(train),
        training_through=train.index.max().date(),**project(target))
if __name__=="__main__":
    dst=Path("r321")
    p=dst/"predictions.csv"
    if not p.exists():timing(datetime.now(timezone.utc))
    for name in ["freeze321.md","issue312.py","r34/tentative.csv","new297.py","validate295.py","calendar28.py"]:
        assert subprocess.check_output(["git","show",freeze+":./"+name])==Path(name).read_bytes().replace(b"\r\n",b"\n")
    old=score(storage)
    hashes={r["asset"]:r["minute_hash"] for r in old["results"]}
    ref=verify()
    a=pd.DataFrame([build(k,hashes[k],ref[k,"MEETING-RANGE-1.0"]) for k in ASSETS])
    assert len(a)==2 and a.notna().all(axis=None)
    b=a.to_csv(index=False,lineterminator="\n",float_format="%.14g").encode()
    digest=hashlib.sha256(b).hexdigest()
    meta=dst/"receipt.json"
    if p.exists():
        assert b==p.read_bytes().replace(b"\r\n",b"\n") and read(meta)["sha256_lf"]==digest
    else:
        now=datetime.now(timezone.utc)
        timing(now)
        dst.mkdir(exist_ok=True)
        assert not meta.exists()
        with p.open("xb") as f:f.write(b)
        put(meta,dict(freeze=freeze,recorded_utc=now.isoformat(),recorded_ny=now.astimezone(ny).isoformat(),
            inputs=hashes,sha256_lf=digest,origins=1,scored=0,status="PENDING_LABELS"))
    print(a.to_string(index=False))
