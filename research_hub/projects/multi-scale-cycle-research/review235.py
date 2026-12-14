"""R235 independent reconstruction. Run from the project directory with
$env:PYTHONPATH='H:/Quant/data/local/ai_all_weather/.deps'; python -B review235.py
Requires local daily ZIP archives, the data center, SciPy, NumPy, DuckDB and git.
"""
from collections import defaultdict
import csv
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

import duckdb
import numpy as np
from scipy.optimize import minimize, root
from scipy.special import expit

LOCK = "8441fd807dc4afc77606722b3a1030b24445a0f3"
DATA = Path("H:/Quant/data/local/data_center")
DAY = timedelta(days=1)
WEEK = timedelta(days=7)
NAMES = ["sum_toptrader_long_short_ratio", "count_toptrader_long_short_ratio", "count_long_short_ratio"]


def frozen(path):
    raw = subprocess.check_output(["git", "show", LOCK+":./"+path])
    assert raw.replace(b"\r\n", b"\n") == Path(path).read_bytes().replace(b"\r\n", b"\n")
    return raw


def checked(path, digest):
    raw = path.read_bytes()
    assert sha256(raw).hexdigest() == digest
    return raw


def account_inputs(strict=False):
    refs = [r for r in csv.DictReader(frozen("r232/files.csv").decode().splitlines()) if r["symbol"]=="ETHUSDT"]
    assert len(refs)==252
    values = {}
    skipped = []
    for i, ref in enumerate(refs):
        d = date.fromisoformat(ref["day"])
        assert d == date(2021,12,22)+i*WEEK and d.weekday()==2
        data = checked(Path(".local/eth232",f"{d}.zip"),ref["sha"])
        with ZipFile(io.BytesIO(data)) as z:
            name = f"ETHUSDT-metrics-{d}.csv"
            assert z.namelist()==[name]
            ticks = list(csv.DictReader(z.read(name).decode("utf-8-sig").splitlines()))
        assert len(ticks)==int(ref["n"])
        stamps = set()
        distinct = [set() for j in NAMES]
        close = []
        invalid = False
        bad_rows = 0
        for row in ticks:
            stamp = datetime.fromisoformat(row["create_time"])
            if row["symbol"]!="ETHUSDT" or stamp.date()!=d or stamp in stamps:
                invalid = True
            stamps.add(stamp)
            triple = [float(row[key] or "nan") for key in NAMES]
            for j,v in enumerate(triple):
                if np.isfinite(v) and v>0:
                    distinct[j].add(v)
            if any(not np.isfinite(v) or v<=0 for v in triple):
                bad_rows += 1
            if stamp.strftime("%H:%M:%S")=="23:55:00":
                close.append(triple)
        ok = not invalid and len(close)==1 and all(len(v)>=2 for v in distinct)
        ok = ok and all(np.isfinite(v) and v>0 for v in close[0])
        assert ok == (ref["valid"]=="True") and bad_rows==int(ref["bad"]), d
        if strict and bad_rows:
            ok = False
        if not ok:
            skipped.append(str(d))
            continue
        p,a,g = np.log(close[0])
        h,w = a-g,p-a
        assert np.isclose(p,w+h+g,atol=1e-14,rtol=0)
        for lag in range(2,9):
            t = d + DAY*lag
            assert t not in values
            values[t] = (g,h,w,p)
    return values,dict(checked=len(refs),valid=len(refs)-len(skipped),excluded=len(skipped))


def funding(days, spec):
    meta = json.loads(checked(DATA/"normalized/manifest.json",spec["manifest_sha256"]))
    db = duckdb.connect(config={"threads":3})
    db.read_parquet([str(DATA/path) for path in meta["files"]["observations"]]).create_view("source_observations")
    rows = db.execute("""SELECT observation_time, published_at, value FROM source_observations
        WHERE series='funding_rate' AND instrument_id='binance:usdm:ETHUSDT' AND quality='PASS'
        ORDER BY observation_time""").fetchall()
    db.close()
    slots = defaultdict(dict)
    for time, pub, value in rows:
        t = datetime.fromtimestamp(time/1000, timezone.utc)
        assert time==pub and t.hour in (0,8,16) and t.minute==0 and np.isfinite(value)
        assert t.hour not in slots[t.date()]
        slots[t.date()][t.hour] = value
    result = {}
    for t in days:
        prior = [slots.get(t-j*DAY,{}) for j in range(1,8)]
        if all(len(s)==3 for s in prior):
            result[t] = sum(s[h] for s in prior for h in (0,8,16))
    assert [str(min(result)),str(max(result)),len(result)] == json.loads(frozen("r22/input.json"))["valid"]["ETHUSDT"]
    return result


def panel(strict=False):
    accounts, coverage = account_inputs(strict)
    spec = json.loads(frozen("snapshot.json"))
    raw = checked(Path(".local/bars.csv"),spec["inputs"]["bars"])
    rows = [r for r in csv.DictReader(raw.decode().splitlines()) if r["symbol"]=="ETHUSDT"]
    days = [date.fromisoformat(r["day"]) for r in rows]
    assert days == [days[0]+i*DAY for i in range(len(days))] and days[-1]==date(2026,10,21)
    prices = np.array([float(r["close"]) if r["quality"]=="PASS" else np.nan for r in rows])
    fees = funding(days,spec)
    r = np.diff(np.log(prices),prepend=np.nan)
    t, x, y = [], [], []
    last, ew = None,None
    for i in range(1,len(days)-7):
        if np.isfinite(r[i]):
            if last is None:
                ew = r[i]**2
            else:
                weight = .94**(i-last)
                ew = (weight*ew+.06*r[i]**2)/(weight+.06)
            last=i
        d = days[i]
        if d not in accounts or d not in fees:
            continue
        assert i>=62 and np.all(prices[i-62:i+8]>0)
        t.append(d)
        y.append(float(any(prices[j]/prices[i] <= 1-.07 for j in range(i+1,i+8))))
        x.append([np.log(prices[i]/prices[i-7]), np.linalg.norm(np.minimum(r[i-29:i+1],0))/np.sqrt(30),
                  fees[d], np.log(prices[i]/prices[i-21]), np.log(prices[i]/max(prices[i-62:i+1])),
                  np.std(r[i-20:i+1],ddof=1), np.sqrt(ew), *accounts[d]])
    return np.array(t), np.array(x), np.array(y), coverage


def predict(a, y, b):
    mu = np.mean(a,axis=0)
    sd = np.maximum(np.std(a,axis=0),1e-10)
    def design(m):
        return np.column_stack((np.ones(len(m)),np.clip((m-mu)/sd,-5,5)))
    base = design(a)
    def objective(v):
        return np.logaddexp(0,(1-2*y)*(base@v)).sum()+5*(v[1:]@v[1:])
    def gradient(v):
        g = base.T@(expit(base@v)-y)
        g[1:] += 10*v[1:]
        return g
    v = minimize(objective,np.zeros(base.shape[1]),jac=gradient,method="BFGS",options={"gtol":1e-9}).x
    if np.linalg.norm(gradient(v),ord=np.inf)>1e-9:
        v = root(gradient,v,method="hybr",options={"xtol":1e-11}).x
    assert np.linalg.norm(gradient(v),ord=np.inf)<1e-8
    return expit(design(b)@v)


def replay(strict=False):
    t,x,y,coverage = panel(strict)
    features = {"T":[3],"S0":[0,1,2],"C0":list(range(7))}
    for k in ("S","C"):
        features[k]=features[k+"0"]+[7,8]
        features[k+"x"]=features[k]+[9]
        features[k+"p"]=features[k]+[10]
        features[k+"w"]=features[k+"0"]+[9]
    starts = [date(yr,m,1) for yr in range(2021,2027) for m in (1,4,7,10)]
    scored = np.zeros(len(t),dtype=bool)
    friday = np.array([d.weekday()==4 for d in t])
    pred = {k:np.full(len(t),np.nan) for k in ("U","T","S0","C0","S","C","Sx","Cx","Sp","Cp","Sw","Cw")}
    sizes = {}
    for q,stop in zip(starts,starts[1:]+[date(2027,1,1)]):
        tr = t < q-WEEK
        use = (t>=q)&(t<stop)&friday
        if tr.sum()<500 or not use.any():
            continue
        assert t[tr][-1]+WEEK<q<=t[use][0]
        scored |= use
        sizes[str(q)] = int(tr.sum())
        pred["U"][use] = y[tr].mean()
        for name,c in features.items():
            pred[name][use] = predict(x[tr][:,c],y[tr],x[use][:,c])
    assert all(np.isfinite(p[scored]).all() for p in pred.values())
    if strict:
        scores = {k:np.mean(np.square(p[scored]-y[scored])) for k,p in pred.items()}
        return dict(n=int(scored.sum()),coverage=coverage,skill={k:1-scores[k+"x"]/scores[k] for k in ("S","C")})
    with Path(".local/review235.csv").open("w",encoding="utf8",newline="") as fp:
        writer = csv.writer(fp,lineterminator="\n")
        writer.writerow(["day","y",*pred])
        writer.writerows(zip(t[scored],y[scored],*(p[scored] for p in pred.values()),strict=True))
    losses = {k:np.square(p[scored]-y[scored]) for k,p in pred.items()}
    return t[scored],y[scored],x[scored,9],losses,sizes,coverage


def bootstrap(d, block):
    n = len(d)
    rng = np.random.default_rng(20261214)
    starts = rng.integers(n,size=(19999,(n+block-1)//block))
    indices = ((starts[:,:,None]+np.arange(block))%n).reshape(19999,-1)[:,:n]
    means = d[indices].mean(axis=1)
    p = (1+int(np.count_nonzero(means-d.mean()>=d.mean())))/20000
    return dict(delta=d.mean(),p=p,adjusted=min(1.,36*p),ci=np.quantile(means,[.025,.975]).tolist())


def audit():
    for name in ("freeze235.md","design233.md","design232.md","screen.py","signals21.py"):
        frozen(name)
    t,y,w,loss,sizes,coverage = replay()
    assert all(a+WEEK<=b for a,b in zip(t,t[1:]))
    years = np.array([d.year for d in t])
    support = {}
    for name,mask in (("positive",w>0),("negative",w<0),("zero",w==0)):
        support[name] = dict(events=int(y[mask].sum()),nonevents=int(mask.sum()-y[mask].sum()))
    sufficient = (len(t)>=100 and y.sum()>=30 and len(set(years))>=3
                  and all(min(support[k].values())>=30 for k in ("positive","negative")))
    scores = {k:v.mean() for k,v in loss.items()}
    tests = {}
    fails = []
    for base in ("S","C"):
        for suffix in ("x","p","w"):
            name = base+suffix
            ref = base+"0" if suffix=="w" else base
            a,b = loss[ref],loss[name]
            d = a-b
            def gain(mask):
                return 1-b[mask].sum()/a[mask].sum()
            skill = gain(slice(None))
            annual = {str(k):gain(years==k) for k in sorted(set(years))}
            omitted = {str(k):gain(years!=k) for k in sorted(set(years))}
            blocks = [d[i:i+4].sum() for i in range(len(t)-3)]
            pairs = ((i,j) for j in range(4,len(blocks)) for i in range(j-3))
            i,j = max(pairs,key=lambda p:blocks[p[0]]+blocks[p[1]])
            keep = np.ones(len(t),dtype=bool)
            keep[i:i+4] = keep[j:j+4] = False
            if suffix=="x":
                if skill<.01:
                    fails.append(name+".skill")
                if sum(v>0 for v in annual.values())<=len(annual)/2:
                    fails.append(name+".annual")
                if min(omitted.values())<=0 or gain(keep)<=0:
                    fails.append(name+".deletion")
            for length in (4,12):
                bs = bootstrap(d,length)
                key = f"{name}_{length}"
                tests[key] = dict(reference=ref,skill=skill,annual=annual,omit_year=omitted,
                                  omit2=gain(keep),starts=[str(t[i]),str(t[j])],**bs)
                if suffix=="x" and bs["adjusted"]>.05:
                    fails.append(key+".adjusted")
    for baseline in ("U","T","S0","C0","S","C"):
        if scores["Cx"]>=scores[baseline]:
            fails.append("Cx_vs_"+baseline)
    status = "BLOCKED" if not sufficient else ("REJECTED" if fails else "HISTORICAL_ONLY")
    result = dict(status=status,freeze=LOCK,n=len(t),events=int(y.sum()),separated=len(t),
                  first=str(t[0]),last=str(t[-1]),coverage=coverage,training=sizes,support=support,
                  method="Independent Agent. UTC ZIP slot checks, raw fee rows, explicit path labels, "
                         "BFGS, exhaustive pair deletion and direct circular sampling.",
                  brier=scores,tests=tests,failed=fails,strict_all_slots_sensitivity=replay(True))
    Path("r235").mkdir(exist_ok=True)
    Path("r235/independent.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(json.dumps({k:v for k,v in result.items() if k!="tests"}))
    print({k:(v["skill"],v["adjusted"]) for k,v in tests.items()})


if __name__=="__main__":
    audit()
