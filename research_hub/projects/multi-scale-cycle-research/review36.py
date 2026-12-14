"""Independent review of FOMC-DATE-SOXS 1.0 using session arrays and augmented least squares."""
from datetime import date
from collections import Counter
from pathlib import Path
from hashlib import sha256
import csv, subprocess, json
import duckdb
import numpy as np
from review30 import smooth, fit, bootstrap

FREEZE = "5ce626ca8a53b63ca3de0fe71a7b78356ac1397c"
CENTER = Path("H:/Quant/data/local/data_center")


def inputs():
    for file in ("freeze36.md","design34.md","policy35.py","calendar28.py","screen.py",
                 "r34/tentative.csv","r34/soxs.json","snapshot.json","validate30.py","review30.py"):
        original = subprocess.check_output(["git","show",FREEZE+":./"+file])
        assert original.replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
    schedule = {}
    with open("r34/tentative.csv",encoding="utf8") as f:
        for row in csv.DictReader(f):
            d,p = map(date.fromisoformat,[row["scheduled"],row["published"]])
            assert d not in schedule and d.weekday() in (2,3) and d.year>p.year
            schedule[d]=p
    assert Counter(d.year for d in schedule)=={y:8 for y in range(2016,2027)}
    snapshot = json.loads(Path("snapshot.json").read_bytes())
    files = (CENTER/"normalized/manifest.json").read_bytes()
    assert sha256(files).hexdigest()==snapshot["manifest_sha256"]
    paths = [str(CENTER/p) for p in json.loads(files)["files"]["bars"]]
    db = duckdb.connect(config={"threads":2})
    bars = db.execute("""select distinct session,high,low,close from read_parquet(?)
        where source='alpaca' and market='us_equity' and symbol='SOXS' and adjustment='split'
        and interval='1d' and quality='PASS' order by 1""",[paths]).fetchall()
    digest = sha256(b"day,high,low,close\n")
    for day,hi,lo,c in bars:
        assert hi>lo>0 and lo<=c<=hi
        digest.update(f"{day},{hi},{lo},{c}\n".encode())
    assert digest.hexdigest()==json.loads(Path("r34/soxs.json").read_bytes())["sha256"]
    dates = np.array([date.fromisoformat(str(x[0])) for x in bars])
    assert len(set(dates))==len(dates)==2519 and dates[-1]==date(2026,10,21)
    assert all(d.weekday()<5 for d in dates)
    high,low,c = np.array([x[1:] for x in bars]).T
    amp = np.log(np.log(high/low))
    lc = np.log(c)
    ret = np.diff(lc,prepend=np.nan)
    rms = np.sqrt(smooth(ret**2))
    samples = []
    for i in range(62,len(dates)-1):
        d = dates[i+1]
        on = d in schedule
        if on:
            assert schedule[d]<dates[i]
        samples.append([amp[i],amp[i-6:i+1].mean(),amp[i-29:i+1].mean(),
                        lc[i]-lc[i-21],np.log(c[i]/max(c[i-62:i+1])),
                        ret[i-20:i+1].std(ddof=1),np.sqrt(np.mean(np.minimum(ret[i-29:i+1],0)**2)),
                        rms[i],*np.eye(5)[d.weekday()],float(on),amp[i+1]])
    return dates[62:-1],dates[63:],np.array(samples)


def compute():
    starts,ends,data = inputs()
    cols = dict(C=list(range(13)),Cplus=list(range(14)),HAR=[0,1,2,*range(8,13)],
                HARplus=[0,1,2,*range(8,14)])
    predictions,counts = [],{}
    for y in range(2024,2027):
        for m in range(1,13,3):
            start = date(y,m,1)
            end = date(y+1,1,1) if m==10 else date(y,m+3,1)
            tr = data[ends<start]
            te = data[(starts>=start)&(starts<end)]
            assert len(tr)>=500
            counts[str(start)] = len(tr)
            predictions.append(np.column_stack([te[:,-1]]+[fit(tr,te,c)[0] for c in cols.values()]))
    rows = np.vstack(predictions)
    mask = starts>=date(2024,1,1)
    ds,target = starts[mask],ends[mask]
    assert ds[0]==date(2024,1,2) and ds[-1]==date(2026,10,20) and len(ds)==len(rows)
    event = data[mask,-2].astype(bool)
    with open(".local/review36.csv","w",encoding="utf8",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(["day","y",*cols,"end","scheduled"])
        w.writerows([d,*r,t,int(k)] for d,r,t,k in zip(ds,rows,target,event))
    losses = {k:(rows[:,j]-rows[:,0])**2 for j,k in enumerate(cols,1)}
    years = np.array([d.year for d in ds])
    tests = {}
    for key in ["C","HAR"]:
        base = losses[key]
        diff = base-losses[key+"plus"]
        def skill(m):
            return float(diff[m].sum()/base[m].sum())
        annual = {str(y):skill(years==y) for y in sorted(set(years))}
        min_year = min(skill(years!=y) for y in set(years))
        omitted = np.flatnonzero(event)[np.argsort(diff[event])[-2:]]
        retain = np.ones(len(ds),dtype=bool)
        retain[omitted] = False
        omit2 = skill(retain)
        boot = {}
        for block in [28,84]:
            p = bootstrap(diff,block)["p"]
            boot[str(block)] = dict(p=p,adjusted=min(1.,16*p))
        conditions = dict(gain=skill(slice(None))>=.01,annual=min(annual.values())>0,
                          min_year=min_year>0,omit2=omit2>0,on=skill(event)>0,
                          off=skill(~event)>=-.01,p28=boot["28"]["adjusted"]<=.05,
                          p84=boot["84"]["adjusted"]<=.05)
        tests[key] = dict(skill=skill(slice(None)),years=annual,min_year=min_year,omit2=omit2,
                          omitted_target=[str(d) for d in target[omitted]],on=skill(event),off=skill(~event),
                          positive=int((diff[event]>0).sum()),negative=int((diff[event]<0).sum()),
                          bootstrap=boot,failed=[k for k,v in conditions.items() if not v])
    enough = int(event.sum())>=30 and len(set(years[event]))>=3
    status = "BLOCKED" if not enough else ("REJECTED" if any(t["failed"] for t in tests.values()) else "HISTORICAL_PREDICTIVE")
    return dict(status=status,freeze=FREEZE,n=len(ds),meetings=int(event.sum()),training=counts,
                mse={k:float(x.mean()) for k,x in losses.items()},tests=tests,
                method="Independent Agent, raw session arrays, augmented least squares, explicit circular blocks")


if __name__=="__main__":
    result = compute()
    Path("r36").mkdir(exist_ok=True)
    Path("r36/independent.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(result)
