"""Independent DVOL-ETH 1.0 replay, offline. Run python -B review63.py."""
from datetime import date, timedelta
from pathlib import Path
import csv, json, subprocess
from hashlib import sha256
import numpy as np
from review30 import panel, fit, bootstrap

LOCK = "1be142c29797fe01a4ae3d6f7b467cb1c515ed35"
DAY = timedelta(days=1)
START = date(2021,7,1)
LAST = date(2026,10,20)


def inputs():
    for name in ("freeze63.md","options61.py","options62.py","design61.md","r61/ETH.json",
                 "review30.py","screen.py","calendar28.py","validate30.py","conditional23.py",
                 "stress31.py","range.sha256","snapshot.json"):
        frozen = subprocess.check_output(["git","show",LOCK+":./"+name])
        assert frozen.replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    data = {}
    duplicates = 0
    for suffix in ("","1","2","3"):
        doc = json.loads(Path(".local/ETH61"+suffix+".json").read_bytes())
        assert not doc["testnet"] and doc["result"]["continuation"] is None
        for t,o,h,l,c in doc["result"]["data"]:
            assert t%86400000==0 and 0<l<=o<=h and l<=c<=h
            dt = date(1970,1,1)+DAY*(t//86400000)
            if dt in data:
                assert data[dt]==(o,h,l,c)
                duplicates += 1
            data[dt] = (o,h,l,c)
    digest = sha256(b"date,open,high,low,close\n")
    for dt,(o,h,l,c) in sorted(data.items()):
        digest.update(f"{dt},{float(o)},{float(h)},{float(l)},{float(c)}\n".encode())
    assert digest.hexdigest()==json.loads(Path("r61/ETH.json").read_bytes())["sha256"]
    assert duplicates==3 and all(START+i*DAY in data for i in range((LAST-START).days+1))
    src = {}
    for key,expected in [("range",Path("range.sha256").read_text().strip()),
                         ("bars",json.loads(Path("snapshot.json").read_bytes())["inputs"]["bars"])]:
        p = Path(".local",key+".csv")
        assert sha256(p.read_bytes()).hexdigest()==expected
        with p.open(encoding="utf8") as f:
            src[key] = [row for row in csv.DictReader(f) if row["symbol"]=="ETHUSDT"]
    ds,x = panel(src,"ETHUSDT")
    closes = {date.fromisoformat(r["day"]):float(r["close"]) for r in src["bars"] if r["quality"]=="PASS"}
    rows,dates = [],[]
    for dt,v in zip(ds,x):
        ivday = dt-DAY
        if ivday<START or ivday>LAST or ivday not in data:
            continue
        r = np.diff(np.log([closes[dt-i*DAY] for i in range(31,0,-1)]))
        assert len(r)==30
        rv = np.log(np.std(r,ddof=1))
        iv = np.log(data[ivday][-1])
        rows.append([*v[:8],*np.eye(7)[(dt+DAY).weekday()],iv,rv,v[-1]])
        dates.append(dt)
    assert dates[0]==START+DAY and dates[-1]==LAST
    return np.array(dates),np.array(rows)


def test(base,alt,rv,ds):
    diff = base-alt
    def skill(m):
        return float(diff[m].sum()/base[m].sum())
    ids = np.arange(len(base))
    quarter = np.array([(d.month+2)//3 for d in ds])
    weekend = np.array([(d+DAY).weekday()>=5 for d in ds])
    q = {str(i):skill(quarter==i) for i in (1,2,3,4)}
    sums = np.convolve(diff,np.ones(28),mode="valid")
    _,i,j = max((sums[k]+sums[m],k,m) for k in range(len(sums)-28)
                for m in range(k+28,len(sums)))
    omit2 = skill(((ids<i)|(ids>=i+28))&((ids<j)|(ids>=j+28)))
    boot = {str(b):bootstrap(diff,b) for b in (28,84)}
    checks = dict(gain=skill(slice(None))>=.01,vs_rv=alt.mean()<rv.mean(),
                  quarters=min(q.values())>0,omit2=omit2>0,weekend=skill(weekend)>=-.01,
                  weekday=skill(~weekend)>=-.01,p28=boot["28"]["adjusted"]<=.05,
                  p84=boot["84"]["adjusted"]<=.05)
    return dict(skill=skill(slice(None)),vs_rv=float(1-alt.mean()/rv.mean()),quarters=q,
                weekday=skill(~weekend),weekend=skill(weekend),omit2=omit2,
                starts=[str(ds[i]),str(ds[j])],bootstrap=boot,failed=[k for k,v in checks.items() if not v])


def replay():
    dates,x = inputs()
    ds = dates[dates>=date(2026,1,1)]
    assert list(ds)==[date(2026,1,1)+i*DAY for i in range((LAST-date(2026,1,1)).days+1)]
    cols = {}
    for name,indices in [("C",list(range(8))),("HAR",[0,1,2])]:
        b = indices+list(range(8,15))
        cols[name],cols[name+"iv"],cols[name+"rv"] = b,b+[15],b+[16]
    parts,counts = [],{}
    for m in (1,4,7,10):
        start = date(2026,m,1)
        stop = date(2026,m+3,1) if m<10 else date(2027,1,1)
        tr = x[dates<start-DAY]
        te = x[(dates>=start)&(dates<stop)]
        assert len(tr)>=500
        counts[str(start)] = len(tr)
        parts.append(np.column_stack([te[:,-1]]+[fit(tr,te,c)[0] for c in cols.values()]))
    rows = np.vstack(parts)
    assert len(ds)==len(rows)
    with Path(".local/review63.csv").open("w",encoding="utf8",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(["day","y",*cols])
        w.writerows([d,*r] for d,r in zip(ds,rows))
    loss = {key:(rows[:,i]-rows[:,0])**2 for i,key in enumerate(cols,1)}
    tests = {k:test(loss[k],loss[k+"iv"],loss[k+"rv"],ds) for k in ("C","HAR")}
    status = "BLOCKED" if len(set(d.year for d in ds))<3 else (
        "REJECTED" if any(t["failed"] for t in tests.values()) else "HISTORICAL_PREDICTIVE")
    return dict(status=status,freeze=LOCK,n=len(ds),training=counts,first=str(ds[0]),last=str(ds[-1]),
                tests=tests,mse={k:float(x.mean()) for k,x in loss.items()},
                method="Independent Agent, raw ETH DVOL and explicit lags, augmented least squares, circular blocks")


if __name__=="__main__":
    result = replay()
    Path("r63").mkdir(exist_ok=True)
    Path("r63/independent.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(result)
