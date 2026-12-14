from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from pathlib import Path
import hashlib,json,subprocess
from extend311 import pd,np,lock,events,read,last_data,schedule,ridge
from new297 import more,targets,storage
freeze="ead366464714ac07cb3a520c0006f2bdb2e56709"
target=pd.Timestamp("2026-12-14")
ny=ZoneInfo("America/New_York")
def timing(now):
    local=now.astimezone(ny)
    if str(local.date())!="2026-12-14" or local.hour>=8:raise ValueError("outside issue window")
def build(k,early):
    if early:
        v=pd.read_csv(f".local/r307-{k}.csv",index_col=0,parse_dates=[0])
        lock(v,f"r307/{k}.json")
        d=pd.concat([v,last_data(k)])
        label="BLS-ADVANCE-1.1"
        reference=309
    else:
        d=pd.concat([targets(k),more(k)])
        label="MEETING-RANGE-1.0"
        reference=295
    assert d.index.is_unique and d.index.is_monotonic_increasing and d.index[-1]==pd.Timestamp("2026-12-11")
    assert d.tail(21).notna().all(axis=None)
    d=d.reindex(d.index.append(pd.DatetimeIndex([target])))
    assert d.loc[target].isna().all()
    d["fed"]=d.index.isin(schedule()).astype(float)
    d["quarter_end"]=(d.index.month%3==0).astype(float)
    assert not d.at[target,"fed"]
    extra=["quarter_end"]
    if early:
        cal=events()
        ext=pd.read_csv("r311/next.csv",parse_dates=["published","announced"])
        first=pd.read_csv("r306/notices.csv",parse_dates=["target"])
        for name,category in [("jobs","Employment Situation"),("cpi","Consumer Price Index")]:
            new=ext[ext.name==name].sort_values("published")
            assert new.published.iloc[0]==first[first.type==category].target.max()
            assert new.published.iloc[1]==new.announced.iloc[0]
            assert new.published.iloc[1]<target<new.announced.iloc[1]
        d["scheduled"]=d.index.isin(ext.published).astype(float)
        d.loc[cal.index,"scheduled"]=cal.scheduled
        extra=["fed"]+extra
    else:d["scheduled"]=d.fed
    assert d.at[target,"scheduled"]==0
    for key in ("y","whole"):
        for n,h in [(1,1),(5,4),(21,15)]:
            d[key+str(n)]=d[key].shift().rolling(n,min_periods=h).mean()
    for tag,b in [("weekday",d.index.dayofweek),("slot",np.minimum(3,(d.index.day-1)//7))]:
        w=pd.get_dummies(b,prefix=tag,dtype=float)
        w.index=d.index
        d=d.join(w)
        extra+=list(w.columns)
    f=d.drop(columns="whole").dropna()
    train=f[f.index<"2026-10-01"]
    assert len(train)>=500 and train.index.max()==pd.Timestamp("2026-09-30")
    now=d.loc[[target]]
    prev=pd.concat([pd.read_csv(f".local/r{reference}-{k}.csv",index_col=0,parse_dates=[0]),
                    pd.read_csv(f".local/r{311 if early else 297}-{k}.csv",index_col=0,parse_dates=[0]).loc["2026-10-22":]]).loc["2026-10":]
    prior=d.loc[prev.index]
    assert prev.index.equals(f.loc["2026-10":].index)
    row=dict(asset=k,version=label,day=target.date(),observed="2026-12-11",scheduled=0,
        training_through=train.index.max().date(),n_train=len(train),U=train.y.mean(),
        W=train.y[train.index.dayofweek==target.dayofweek].mean(),A=train.y[train.scheduled.eq(0)].mean())
    for m,fields in [("S",["y"]),("C",["y","whole"])]:
        cols=[v+str(n) for v in fields for n in (1,5,21)]+extra
        for tag,add in [("",[]),("x",["scheduled"])]:
            spec=cols+add
            assert abs(ridge(train,prior,spec)-prev[m+tag]).max()<1e-12
            row[m+tag]=ridge(train,now,spec)[0]
    return row
def main():
    dst=Path("r312")
    p=dst/"predictions.csv"
    receipt=dst/"receipt.json"
    if not p.exists():timing(datetime.now(timezone.utc))
    for n in ["freeze312.md","r311/next.csv","r34/tentative.csv","r306/notices.csv","r156/releases.csv",
              "extend311.py","new297.py","notices307.py","validate295.py","r194/page_hashes.csv","calendar28.py"]:
        assert subprocess.check_output(["git","show",freeze+":./"+n])==Path(n).read_bytes().replace(b"\r\n",b"\n")
    rows=[]
    hashes={}
    for k in ["BTCUSDT","ETHUSDT"]:
        file=storage/f"{k}-1m-2026-12-11.zip"
        sha,name=Path(str(file)+".CHECKSUM").read_text().split()
        assert file.name==name and hashlib.sha256(file.read_bytes()).hexdigest()==sha
        hashes[k]=sha
        for early in (True,False):rows.append(build(k,early))
    a=pd.DataFrame(rows)
    assert len(a)==4 and a.notna().all(axis=None)
    b=a.to_csv(index=False,lineterminator="\n",float_format="%.14g").encode()
    h=hashlib.sha256(b).hexdigest()
    if p.exists():
        assert p.read_bytes().replace(b"\r\n",b"\n")==b
        assert read(receipt)["sha256_lf"]==h and read(receipt)["inputs"]==hashes
    else:
        ts=datetime.now(timezone.utc)
        timing(ts)
        dst.mkdir(exist_ok=True)
        assert not receipt.exists()
        with p.open("xb") as f:f.write(b)
        with receipt.open("x",encoding="utf8") as f:
            json.dump(dict(freeze=freeze,recorded_utc=ts.isoformat(),recorded_ny=ts.astimezone(ny).isoformat(),sha256_lf=h,
                origins=1,rows=4,scored=0,inputs=hashes,status="PENDING_LABELS"),f,indent=2)
            f.write("\n")
    print(a[["asset","version","C","Cx"]].to_string(index=False))
if __name__=="__main__":main()
