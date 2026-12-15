"""Independent R326 raw replay. Use data_center/.venv/Scripts/python.exe -B review326.py.
No main model imports, cached bars or forecasts beyond the frozen daily calendar.
"""
from bisect import bisect_left
from calendar import monthrange
import csv
from datetime import date, datetime, time, timedelta, timezone
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
from zoneinfo import ZoneInfo
from zipfile import ZipFile

import duckdb
import numpy as np
import pandas as pd

ROOT = Path("H:/Quant/data/local")
sys.path.append(str(ROOT/"ai_all_weather/.deps"))
from scipy.optimize import minimize, root
from scipy.special import expit

LOCK = "6d4813376f4166e4553852125d8af8b4425fc4b6"
NY = ZoneInfo("America/New_York")
DAY = timedelta(days=1)
LAST = date(2026,7,28)
STOCKS = ("SOXL","SOXS","SPY")
TOKENS = ("BTCUSDT","ETHUSDT")
HALF = set(map(date.fromisoformat, ("2020-11-27 2020-12-24 2021-11-26 2022-11-25 "
    "2023-07-03 2023-11-24 2024-07-03 2024-11-29 2024-12-24 2025-07-03 2025-11-28 2025-12-24").split()))


def frozen(path):
    raw = subprocess.check_output(["git","show",LOCK+":./"+path])
    assert raw.replace(b"\r\n",b"\n")==Path(path).read_bytes().replace(b"\r\n",b"\n")
    return raw


def records(name):
    return csv.DictReader(frozen(name).decode().splitlines())


def verified(path, digest):
    data = path.read_bytes()
    assert sha256(data).hexdigest()==digest
    return data


def calendar():
    scope = json.loads(frozen("snapshot.json"))
    bars = verified(Path(".local/bars.csv"),scope["inputs"]["bars"])
    sessions = [date.fromisoformat(r["day"]) for r in csv.DictReader(bars.decode().splitlines())
                if r["symbol"]=="SOXX" and r["quality"]=="PASS" and "2017-01-01"<=r["day"]<=str(LAST)]
    assert sorted(set(sessions))==sessions and HALF.issubset(sessions) and sessions[-1]==LAST
    days = [d for d in sessions if d>=date(2020,1,2) and d not in HALF]
    notices = {r["source"]:r for r in records("r306/notices.csv")}
    archives = {"cpi":{},"jobs":{}}
    for r in records("r156/releases.csv"):
        when = date.fromisoformat(r["day"])
        if when < date(2019,12,1):
            continue
        post = notices.pop(r["url"])
        assert r["verified"]=="True" and when not in archives[r["name"]]
        assert (r["name"]=="cpi")==(post["type"]=="Consumer Price Index")
        promised = None
        if post["target"]:
            promised = date.fromisoformat(post["target"])
            assert promised>when and post["zone"] in ("EST","EDT","ET") and post["line"]
            period = promised.replace(day=1)-DAY
            assert post["month_notice"].lower()==period.strftime("%B").lower()
            assert not post["year_explicit"] or int(post["year_explicit"])==period.year
        archives[r["name"]][when] = promised
    assert not notices and sum(map(len,archives.values()))==164
    schedule = {}
    for d in days:
        targets = []
        for series in archives.values():
            dates = sorted(series)
            j = bisect_left(dates,d)
            assert j>0 and dates[j-1]<d
            targets.append(series[dates[j-1]])
        if all(t is not None and t>=d for t in targets):
            schedule[d] = int(d in targets)
    return sessions,days,schedule,scope


def stocks(sessions):
    directory = ROOT/"soxs_template/v7_hourly_inputs/sip_proxy_v1"
    meta = json.loads((directory/"manifest.json").read_bytes())
    assert meta["scope"]==["2017-01-01",str(LAST)] and set(meta["assets"])==set(STOCKS)
    data = {}
    for name,digest in meta["files"].items():
        p = Path(name)
        assert p.resolve().parent==directory.resolve()
        archive = json.loads(gzip.decompress(verified(p,digest)))
        req = archive["request"]
        assert (req["timeframe"],req["feed"],req["adjustment"])==("30Min","sip","split")
        for page in archive["pages"]:
            for k,rows in page["bars"].items():
                assert k in STOCKS
                for row in rows:
                    stamp = datetime.fromisoformat(row["t"]).astimezone(NY)
                    if stamp.hour!=8:
                        continue
                    assert stamp.minute in (0,30) and stamp.second==0
                    if row["n"]>0 and 0<row["l"]<=row["c"]<=row["h"]:
                        key = k,stamp.date(),stamp.minute
                        assert key not in data or data[key]==row
                        data[key]=row
    def price(k,d,m):
        return float(data.get((k,d,m),{}).get("c",np.nan))
    right = pd.DataFrame({k:[price(k,d,30) for d in sessions] for k in STOCKS},
                         index=pd.DatetimeIndex(sessions,name="day"))
    assert sha256(right.to_csv(lineterminator="\n").encode()).hexdigest()==json.loads(frozen("r209/inputs.json"))["sha256"]
    return {k:{d:np.log(price(k,d,30)/price(k,d,0)) for d in sessions} for k in STOCKS}


def daily_marks(scope):
    base = ROOT/"data_center"
    catalog = json.loads(verified(base/"normalized/manifest.json",scope["manifest_sha256"]))
    files = [str(base/p) for p in catalog["files"]["bars"]]
    db = duckdb.connect(config={"threads":3})
    rows = db.execute("""SELECT symbol,session,close FROM read_parquet(?)
        WHERE source='binance' AND market='mark' AND interval='1d' AND quality='PASS'
          AND symbol IN ('BTCUSDT','ETHUSDT')""",[files]).fetchall()
    db.close()
    marks = {(k,date.fromisoformat(str(d))):float(price) for k,d,price in rows}
    assert len(rows)==len(marks)
    return marks


def crypto(k,days,marks):
    month_root = ROOT/"market_research/crypto_intraday/volume_continuation_inputs/monthly/markPriceKlines"
    refs = {r["month"]:r["sha"] for r in records("r173/pages.csv") if r["symbol"]==k}
    assert len(refs)==82
    changes, quality = {}, {}
    for ym,digest in refs.items():
        path = (month_root/k/"1m" if ym>="2020-12" else Path(".local/mark173"))/f"{k}-1m-{ym}.zip"
        assert Path(str(path)+".CHECKSUM").read_text().split()==[digest,path.name]
        with ZipFile(io.BytesIO(verified(path,digest))) as z:
            assert z.namelist()==[path.stem+".csv"] and z.infolist()[0].file_size<30000000
            content = z.read(z.namelist()[0])
        raw = pd.read_csv(io.BytesIO(content),header=None,skiprows=int(content.startswith(b"open_time")),usecols=[0,1,4,6])
        start = date.fromisoformat(ym+"-01")
        minutes = 1440*monthrange(start.year,start.month)[1]
        ms = raw[0].to_numpy()
        assert (ms%60000==0).all() and (raw[6]-ms==59999).all()
        idx = ms//60000-(start-date(1970,1,1)).days*1440
        assert idx.min()>=0 and idx.max()<minutes
        counts = np.bincount(idx,minlength=minutes).reshape(-1,1440)
        oc = np.full((minutes,2),np.nan)
        oc[idx] = raw[[1,4]].to_numpy()
        for i,block in enumerate(oc.reshape(-1,1440,2)):
            d = start+i*DAY
            if d>date(2026,10,21):
                break
            row = quality.setdefault(d.year,[0,0,0,0])
            row[0]+=1
            if not ((counts[i]==1).all() and np.isfinite(block).all() and block.min()>0):
                continue
            row[1]+=1
            if not np.isclose(block[-1,1],marks.get((k,d),np.nan),rtol=1e-10,atol=1e-8):
                row[2]+=1
                continue
            row[3]+=1
            if d in days:
                stamp = datetime.combine(d,time(8,29),NY).astimezone(timezone.utc)
                j = stamp.hour*60+stamp.minute
                assert stamp.date()==d and j in (749,809)
                changes[d] = np.log(block[j+30,1]/block[j,1])
    ref = {int(r["year"]):[int(r[key]) for key in ("n","valid","mismatch","kept")]
           for r in records("r173/quality.csv") if r["asset"]==k}
    assert quality==ref
    return changes


def samples(k,days,schedule,path):
    common = np.array([all(np.isfinite(path[name].get(t,np.nan)) for name in (*STOCKS,*TOKENS)) for t in days])
    values = np.full((len(days),3),np.nan)
    for i,d in enumerate(days):
        if common[i]:
            a,b = path[k][d],path["SOXS"][d]
            values[i] = [(1-np.sign(a)*np.sign(b))/2,abs(a),abs(b)]
    rows,y,t = [],[],[]
    for i,d in enumerate(days):
        if not common[i] or d not in schedule:
            continue
        hist = []
        for col,window,minimum in [(0,21,15),(0,63,45),(1,21,15),(2,21,15)]:
            z = values[max(0,i-window):i,col]
            z = z[np.isfinite(z)]
            hist.append(z.mean() if len(z)>=minimum else np.nan)
        if not np.isfinite(hist).all():
            continue
        assert d.weekday()<5
        rows.append([*hist,*np.eye(5)[d.weekday()],int(d.month%3==0),
                     *np.eye(4)[min(3,(d.day-1)//7)],schedule[d]])
        t.append(d)
        y.append(values[i,0])
    return np.array(t),np.array(rows),np.array(y),int(common.sum())


def forecast(a,y,b):
    mu,sd = a.mean(axis=0),np.maximum(a.std(axis=0),1e-10)
    def design(v):
        return np.column_stack([np.ones(len(v)),np.clip((v-mu)/sd,-5,5)])
    m = design(a)
    def objective(beta):
        z = m@beta
        return np.sum(np.logaddexp(0,z)-y*z)+5*(beta[1:]@beta[1:])
    def gradient(beta):
        g = m.T@(expit(m@beta)-y)
        g[1:] += 10*beta[1:]
        return g
    beta = minimize(objective,np.zeros(m.shape[1]),jac=gradient,method="BFGS",options={"gtol":1e-9}).x
    if abs(gradient(beta)).max()>1e-9:
        beta = root(gradient,beta,method="hybr",options={"xtol":1e-11}).x
    assert abs(gradient(beta)).max()<1e-8
    return expit(design(b)@beta)


def replay(k,days,schedule,path):
    t,x,y,n = samples(k,days,schedule,path)
    event = x[:,-1].astype(int)
    starts = [date(yr,m,1) for yr in range(2020,2027) for m in (1,4,7,10)]
    pred = {name:[] for name in ("U","A","H","S","C","Sx","Cx")}
    specs = dict(S=[0,1], C=list(range(14)), Sx=[0,1,14], Cx=list(range(15)))
    chosen = np.zeros(len(t),dtype=bool)
    sizes = {}
    for q,stop in zip(starts,starts[1:]+[date(2027,1,1)]):
        train = t<q
        use = (t>=q)&(t<stop)
        if train.sum()<500 or not use.any():
            continue
        assert t[train][-1] < q <= t[use][0]
        chosen |= use
        sizes[str(q)] = int(train.sum())
        pred["U"].extend([y[train].mean()]*int(use.sum()))
        pred["H"].extend([.5]*int(use.sum()))
        pred["A"].extend(np.take([y[train & (event==v)].mean() for v in (0,1)],event[use]))
        for name,fields in specs.items():
            pred[name].extend(forecast(x[train][:,fields],y[train],x[use][:,fields]))
    with Path(f".local/review326-{k}.csv").open("w",encoding="utf8",newline="") as fp:
        writer = csv.writer(fp,lineterminator="\n")
        writer.writerow(["day","y","scheduled",*pred])
        writer.writerows(zip(t[chosen],y[chosen],event[chosen],*pred.values(),strict=True))
    loss = {key:np.square(y[chosen]-v) for key,v in pred.items()}
    return t[chosen],y[chosen],event[chosen].astype(bool),loss,sizes,n


def bootstrap(delta,length):
    n = len(delta)
    rng = np.random.default_rng(20261214)
    origins = rng.integers(n,size=(19999,(n+length-1)//length))
    sims = []
    for rows in np.array_split(origins,50):
        idx = ((rows[:,:,None]+np.arange(length))%n).reshape(len(rows),-1)[:,:n]
        sims.extend(delta[idx].mean(axis=1))
    p = (1+int(np.sum(np.array(sims)-delta.mean() >= delta.mean())))/20000
    return dict(p=p,adjusted=min(1.,16*p),delta=delta.mean(),ci=np.quantile(sims,[.025,.975]).tolist())


def evaluate(t,y,event,loss,sizes,n):
    scores = {k:v.mean() for k,v in loss.items()}
    years = np.array([d.year for d in t])
    tests = {}
    for label in ("S","C"):
        a,b = loss[label],loss[label+"x"]
        delta = a-b
        def gain(mask):
            return 1-b[mask].sum()/a[mask].sum()
        annual = {str(yr):gain(years==yr) for yr in sorted(set(years))}
        omit = min(gain(years!=yr) for yr in set(years))
        sums = [delta[i:i+28].sum() for i in range(len(t)-27)]
        pairs = ((i,j) for j in range(28,len(sums)) for i in range(j-27))
        i,j = max(pairs,key=lambda pair:sums[pair[0]]+sums[pair[1]])
        keep = np.ones(len(t),dtype=bool)
        keep[i:i+28] = keep[j:j+28] = False
        trimmed = np.ones(len(t),dtype=bool)
        trimmed[np.flatnonzero(event)[np.argsort(-delta[event],kind="stable")[:2]]] = False
        gates = dict(skill=gain(slice(None))>=.01,annual=sum(v>0 for v in annual.values())>len(annual)/2,
                     min_year=omit>0,omit2=gain(keep)>0,omit_events=gain(trimmed)>0,
                     no_ties=gain(y!=.5)>0,on=gain(event)>0,off=gain(~event)>=-.01)
        if label=="C":
            gates["controls"] = scores["Cx"] < min(scores[k] for k in ("U","A","H","S","C"))
        for length in (28,84,3,6):
            mask = event if length<10 else slice(None)
            r = bootstrap(delta[mask],length)
            gates["p"] = r["adjusted"]<=.05
            tests[f"{label}_{length}"] = dict(skill=gain(mask),annual=annual,min_year=omit,omit2=gain(keep),
                block_starts=[str(t[i]),str(t[j])],omit_events=gain(trimmed),removed=[str(q) for q in t[~trimmed]],
                on=gain(event),off=gain(~event),no_ties=gain(y!=.5),failed=[k for k,v in gates.items() if not v],**r)
    positives = int((event&(y==1)).sum())
    negatives = int((event&(y==0)).sum())
    blocked = len(set(years))<3 or event.sum()<30 or min(positives,negatives)<10
    failed = any(v["failed"] for v in tests.values())
    status = "BLOCKED" if blocked else ("REJECTED" if failed else "HISTORICAL_LIMITED")
    return dict(freeze=LOCK,status=status,n=len(t),meetings=int(event.sum()),positive_meetings=positives,
                negative_meetings=negatives,ties=int((y==.5).sum()),first=str(t[0]),last=str(t[-1]),
                method="Independent Agent. Raw SIP, UTC minute and daily mark checks, previous BLS notice, "
                       "fractional binomial score equations via BFGS, disjoint pair search, direct circular sampling.",
                common_valid=n,training=sizes,brier=scores,tests=tests)


def audit():
    for source in ("freeze326.md","freeze295.md","freeze235.md","same324.py","same325.py","sip67.py"):
        frozen(source)
    sessions,days,schedule,scope = calendar()
    path = stocks(sessions)
    marks = daily_marks(scope)
    out = {}
    for k in TOKENS:
        path[k] = crypto(k,set(days),marks)
    for k in TOKENS:
        r = out[k] = evaluate(*replay(k,days,schedule,path))
        print(k,{key:v for key,v in r.items() if key!="tests"})
        print({name:(v["skill"],v["adjusted"],v["failed"]) for name,v in r["tests"].items()})
    Path("r326").mkdir(exist_ok=True)
    Path("r326/independent.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")


if __name__=="__main__":
    audit()
