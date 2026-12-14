"""R33 independent replay. Run python -B review33.py using NumPy and DuckDB."""
import csv
from pathlib import Path
from hashlib import sha256
from datetime import date
import subprocess
import json
import numpy as np
import duckdb
from review30 import fit, panel, bootstrap, DAY, FIRST, LAST

LOCK = "9786660c1ac499d848b49e5531b514518cd70bc6"
CENTER = Path("H:/Quant/data/local/data_center")


def load():
    for name in ("freeze33.md","review30.py","calendar28.py","screen.py","stress31.py",
                 "snapshot.json","validate30.py","conditional23.py"):
        source = subprocess.check_output(["git","show",LOCK+":./"+name])
        assert source.replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    manifest = (CENTER/"normalized/manifest.json").read_bytes()
    assert sha256(manifest).hexdigest()==json.loads(Path("snapshot.json").read_bytes())["manifest_sha256"]
    db = duckdb.connect(config={"threads":2})
    paths = [str(CENTER/x) for x in json.loads(manifest)["files"]["bars"]]
    rows = db.execute("""select symbol,session,high,low,close from read_parquet(?)
        where source='binance' and market='spot' and adjustment='raw' and interval='1d'
        and quality='PASS' and symbol in ('SOLUSDT','BNBUSDT') order by symbol,session""",[paths]).fetchall()
    source = dict(bars=[],range=[])
    for k in ("SOLUSDT","BNBUSDT"):
        bars = {}
        for sym,session,h,l,c in rows:
            if k!=sym:
                continue
            d = date.fromisoformat(str(session))
            assert l>0 and l<=c<=h and h>l and d not in bars
            bars[d] = dict(symbol=k,day=str(d),high=h,low=l,close=c,quality="PASS")
        source["range"].extend(bars.values())
        start = min(bars)
        for i in range((max(bars)-start).days+1):
            d = start+i*DAY
            source["bars"].append(bars.get(d,dict(symbol=k,day=str(d),quality="missing")))
    return source


def compare(a,b,years):
    gain = a-b
    def skill(mask):
        return float(gain[mask].sum()/a[mask].sum())
    annual = {str(y):skill(years==y) for y in np.unique(years)}
    omit = min(skill(years!=y) for y in np.unique(years))
    sums = np.convolve(gain,np.ones(28),mode="valid")
    _,i,j = max((sums[k]+sums[m],k,m) for k in range(len(sums)-28)
                for m in range(k+28,len(sums)))
    ids = np.arange(len(gain))
    omit2 = skill(((ids<i)|(ids>=i+28))&((ids<j)|(ids>=j+28)))
    boot = {str(b):bootstrap(gain,b) for b in (28,84)}
    total = skill(slice(None))
    passed = (total>=.01 and min(annual.values())>0 and min(omit,omit2)>0 and
              all(x["adjusted"]<=.05 for x in boot.values()))
    return dict(skill=total,years=annual,min_year=omit,omit_two=omit2,
                starts=[str(FIRST+i*DAY),str(FIRST+j*DAY)],bootstrap=boot,passed=passed)


def check(source,key):
    dates, features = panel(source,key)
    ds = dates[(dates>=FIRST)&(dates<=LAST)]
    if ds.tolist()!=[FIRST+i*DAY for i in range(1024)]:
        return dict(status="BLOCKED",n=len(ds))
    dow = np.array([(d+DAY).weekday() for d in dates])
    a = np.column_stack([features[:,:9],np.eye(7)[dow],features[:,-1]])
    assert np.array_equal(a[:,8],a[:,14:16].sum(axis=1))
    parts, counts = [], {}
    cols = dict(C=list(range(8)),X=list(range(9)),HAR=[0,1,2],Hplus=[0,1,2,8],
                full=list(range(8))+list(range(9,16)),Hfull=[0,1,2]+list(range(9,16)))
    for y in range(2024,2027):
        for m in range(1,13,3):
            q = date(y,m,1)
            until = date(y+1,1,1) if m==10 else date(y,m+3,1)
            past = dates<q-DAY
            test = (dates>=q)&(dates<until)&(dates<=LAST)
            tr,te = a[past],a[test]
            counts[str(q)] = len(tr)
            if len(tr)<500:
                return dict(status="BLOCKED",training=counts)
            means = [tr[dow[past]==i,-1].mean() for i in range(7)]
            parts.append(np.column_stack([te[:,-1]]+[fit(tr,te,c)[0] for c in cols.values()]
                                         +[np.take(means,dow[test])]))
    rows = np.vstack(parts)
    with Path(".local/review33-"+key+".csv").open("w",encoding="utf8",newline="") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["day","y",*cols])
        writer.writerows([d,*r[:-1]] for d,r in zip(ds,rows))
    loss = {k:(rows[:,i]-rows[:,0])**2 for i,k in enumerate([*cols,"type"],1)}
    mse = {k:float(x.mean()) for k,x in loss.items()}
    tests = {}
    for name,base,full in (("C","X","full"),("HAR","Hplus","Hfull")):
        t = compare(loss[base],loss[full],np.array([d.year for d in ds]))
        t["passed"] = t["passed"] and mse[full]<min(mse[name],mse["type"])
        tests[name] = t
    status = "HISTORICAL_PREDICTIVE" if all(t["passed"] for t in tests.values()) else "REJECTED"
    return dict(status=status,n=len(ds),freeze=LOCK,training=counts,mse=mse,tests=tests,
                method="Independent Agent, raw DuckDB rows, review30 direct arrays and augmented least squares, explicit blocks")


if __name__=="__main__":
    source = load()
    out = {k:check(source,k) for k in ("SOLUSDT","BNBUSDT")}
    Path("r33").mkdir(exist_ok=True)
    Path("r33/independent.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
    for k,r in out.items():
        print(k,r["status"],r.get("tests"))
