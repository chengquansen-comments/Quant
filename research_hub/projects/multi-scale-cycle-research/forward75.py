"""One historical snapshot, no future target retrieval or scheduling."""
from datetime import datetime,timezone
import hashlib,json,subprocess
from extend56 import original,crosscheck,assets,run,C,HAR,pd,np,ridge,prices,panel,Path
freeze="4f638a879de7f588d902b1d69f96183c73fa6efa"
for name in ["freeze75.md","screen.py","calendar28.py","extend56.py","r55/inputs.csv"]:
    assert subprocess.check_output(["git","show",freeze+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
origin=pd.Timestamp("2026-12-12")
def records(k,a):
    old=original(k)
    g=a[a.asset==k].set_index("day")[["high","low","close"]]
    assert old.loc["2026-10":].equals(g.loc[:"2026-10-21"])
    v=pd.concat([old,g.loc["2026-10-22":]])
    assert v.index[-1]==origin and v.index.equals(pd.date_range(v.index[0],origin))
    prices[k]=v.close
    r=np.log(np.log(v.high/v.low))
    base=panel(k,r)[0][["t","dd","v","down","ew"]]
    base=base.assign(today=r,mean7=r.rolling(7).mean(),mean30=r.rolling(30).mean()).dropna()
    for h in range(3,10):
        f=base.copy()
        t=f.index+pd.Timedelta(days=h)
        f["end"]=t
        f["y"]=r.reindex(t).values
        f["dow"]=t.dayofweek
        f["weekend"]=(t.dayofweek>=5).astype(float)
        d=pd.get_dummies(f.dow,prefix="d",dtype=float)
        f=f.join(d)
        tr=f[f.end<"2026-10-01"].dropna()
        te=f.loc[[origin]]
        assert len(tr)>=500 and te.y.isna().all()
        row=dict(asset=k,feature_day=origin.date(),target=te.end.iloc[0].date(),h=h,n_train=len(tr),
                 training_through=tr.end.max().date(),weekday_mean=tr.groupby("dow").y.mean()[t[-1].dayofweek])
        for name,cols in [("C",C),("HAR",HAR)]:
            for suffix,add in [("",[]),("_weekend",["weekend"]),("_dow",d.columns.tolist())]:
                row[name+suffix]=ridge(tr,te,cols+add)[0]
        yield row

def main():
    dst=Path("r75")
    dst.mkdir(exist_ok=True)
    p=dst/"predictions.csv"
    record=dst/"receipt.json"
    if not p.exists() and datetime.now(timezone.utc).date().isoformat()!="2026-12-14":
        raise ValueError("Issue window closed; no historical predictions may be backfilled")
    a=crosscheck(run())
    f=pd.DataFrame(row for k in assets for row in records(k,a))
    assert len(f)==28 and not f.isna().any().any()
    payload=f.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode()
    digest=hashlib.sha256(payload).hexdigest()
    if p.exists():
        assert p.read_bytes().replace(b"\r\n",b"\n")==payload
        assert json.loads(record.read_bytes())["sha256_lf"]==digest
    else:
        assert not record.exists()
        ts=datetime.now(timezone.utc)
        assert ts.date().isoformat()=="2026-12-14"
        with p.open("xb") as out:
            out.write(payload)
        with record.open("x",encoding="utf8") as out:
            json.dump(dict(freeze=freeze,recorded_utc=ts.isoformat(),sha256_lf=digest,
                model="WEEK-DIRECT 1.0",last_input="2026-12-12",rows=28,origins=1,
                first_target="2026-12-15",last_target="2026-12-21",scored=0,status="PENDING_LABELS"),out,indent=2)
            out.write("\n")
    print(digest)
if __name__=="__main__":
    main()
