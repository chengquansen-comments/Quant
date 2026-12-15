"""R382 independent historical audit. Same local environment as review102.py.
$env:OPENBLAS_NUM_THREADS='1'; $env:PYTHONPATH='H:/Quant/data/local/ai_all_weather/.deps'
python -B review382.py
"""
import csv
from datetime import date, datetime
import json
import os
from pathlib import Path
import subprocess
import sys
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import scipy
from review23 import predict
from review70 import bootstrap, checked
from review102 import daily, SIP

LOCK = "887f3453ff5a6aec41dbb5b0f842791692d2ea2b"
STARTS = (480,510,540)
NY = ZoneInfo("America/New_York")


def frozen(name):
    b = subprocess.check_output(["git","show",LOCK+":./"+name])
    assert b.replace(b"\r\n",b"\n") == Path(name).read_bytes().replace(b"\r\n",b"\n")
    return b


def sip_prices():
    checks = json.loads(frozen("r66/checks.json"))
    m = json.loads(checked(SIP/"manifest.json", checks["manifest"]))
    assert (m["symbol"],m["timeframe"],m["adjustment"],m["feed"])==("SOXS","15Min","split","sip")
    records = {}
    total = 0
    for page in m["pages"]:
        bars = json.loads(checked(SIP/page["path"],page["sha256"]))["bars"]
        assert list(bars)==["SOXS"] and len(bars["SOXS"])==page["rows"]
        total += len(bars["SOXS"])
        for r in bars["SOXS"]:
            ts = datetime.fromisoformat(r["t"]).astimezone(NY)
            assert ts.second==ts.microsecond==0 and ts.minute%15==0
            if ts in records:
                assert records[ts]==r
            records[ts]=r
    assert total==checks["n"] and total-len(records)==checks["duplicates"]
    usable = {}
    for ts,r in records.items():
        minute = 60*ts.hour+ts.minute
        if minute in STARTS and r["n"]>0 and 0<r["l"]<=r["c"]<=r["h"]:
            usable[str(ts.date()),minute] = r["c"]
    return usable


def panel():
    t, op, high, close = daily()
    ticks = sip_prices()
    dates = list(map(date.fromisoformat,t))
    ret = np.diff(-np.log(close),prepend=np.nan)
    ew = ret[1]**2
    stored, labels, ids, open_hit = [],[],[],[]
    for anchor in range(1,len(t)-5):
        ew = .94*ew+.06*ret[anchor]**2
        if anchor<62:
            continue
        i = anchor+1
        initial = close[anchor]
        features = [np.log(close[anchor-21]/initial), np.log(min(close[anchor-62:i])/initial),
                    np.std(ret[i-21:i],ddof=1),np.linalg.norm(np.minimum(0,ret[i-30:i]))/np.sqrt(30),np.sqrt(ew)]
        gaps = [np.log(ticks.get((t[i],minute),np.nan)/initial) for minute in STARTS]
        stored.append(features+gaps)
        ids.append(i)
        fees, hit = 0.,False
        for j in range(i,i+5):
            fees += (dates[j]-dates[j-1]).days*close[j-1]*.05/365
            if j==i:
                open_hit.append(op[j]*1.00036+fees>=initial*1.15)
            if high[j]*1.00036+fees>=initial*1.15:
                hit = True
                break
        labels.append(float(hit))
    ids = np.array(ids)
    assert np.array(labels)[open_hit].all()
    return t[ids],t[ids+4],np.array(stored),np.array(labels),np.array(open_hit)


def replay(data, common):
    t,end,x,y,opening = data
    # Clock eligibility is applied before both training and scoring.
    usable = np.isfinite(x[:,:8 if common else 6]).all(axis=1)
    target = (t>="2023-01-01") & usable
    base = [0,1,2,3,4]
    if common:
        specs = dict(S0820=[3,5],C0820=base+[5],S0850=[3,6],C0850=base+[6])
        pred = {name:[] for name in specs}
    else:
        specs = dict(gap=[5],S=[3],C=base,Sx=[3,5],Cx=base+[5])
        pred = {name:[] for name in ["U",*specs]}
    quarters = [f"{yr}-{m:02}-01" for yr in (2023,2024,2025,2026) for m in (1,4,7,10)]
    sizes = {}
    for q,stop in zip(quarters,quarters[1:]+["2027-01-01"]):
        train = (end<q)&usable
        test = (t>=q)&(t<stop)&target
        assert train.sum()>=500 and end[train][-1]<q<=t[test][0]
        sizes[q] = int(train.sum())
        if not common:
            pred["U"].extend([y[train].mean()]*int(test.sum()))
        for name,cols in specs.items():
            pred[name].extend(predict(x[train][:,cols], y[train], x[test][:,cols]))
    path = Path(".local/review382-common.csv" if common else ".local/review382.csv")
    with path.open("w",encoding="utf8",newline="") as fp:
        w = csv.writer(fp,lineterminator="\n")
        w.writerow(["day","y",*pred])
        w.writerows(zip(t[target],y[target],*pred.values(),strict=True))
    loss = {k:np.square(v-y[target]) for k,v in pred.items()}
    return t[target], end[target], y[target], opening[target], loss, sizes


def assess(data,common):
    t,end,y,opening,loss,sizes = replay(data,common)
    scores = {k:v.mean() for k,v in loss.items()}
    years = np.array([d[:4] for d in t])
    sep,limit = [],""
    for d,stop,z in zip(t,end,y,strict=True):
        if d>limit:
            sep.append(z)
            limit=stop
    tests = {}
    for label in ("S","C"):
        base,extra = (label+"0820",label+"0850") if common else (label,label+"x")
        a,b = loss[base],loss[extra]
        delta = a-b
        def gain(mask):
            return 1-b[mask].sum()/a[mask].sum()
        skill = gain(slice(None))
        annual = {k:gain(years==k) for k in sorted(set(years))}
        omit = {k:gain(years!=k) for k in sorted(set(years))}
        sums = [delta[i:i+28].sum() for i in range(len(t)-27)]
        pairs = ((i,j) for j in range(28,len(sums)) for i in range(j-27))
        i,j = max(pairs,key=lambda ij:sums[ij[0]]+sums[ij[1]])
        keep = np.ones(len(t),dtype=bool)
        keep[i:i+28] = keep[j:j+28] = False
        checks = dict(skill=skill>=.01,annual=min(annual.values())>0,min_year=min(omit.values())>0,
                      omit2=gain(keep)>0,no_open=gain(~opening)>0)
        if not common:
            checks.update(U=b.mean()<scores["U"],gap=b.mean()<scores["gap"])
        for size in (28,84):
            res = bootstrap(delta,size)
            res["adjusted"] = min(1.,12*res["p"])
            checks["p"] = res["adjusted"]<=.05
            tests[f"{label}_{size}"] = dict(base=base,extension=extra,skill=skill,annual=annual,
                min_year=min(omit.values()),omit_year=omit,omit2=gain(keep),starts=[t[i],t[j]],
                no_open=gain(~opening),failed=[k for k,v in checks.items() if not v],**res)
    result = dict(n=len(t),first=t[0],last=t[-1],events=int(y.sum()),separated=len(sep),
                  separated_events=int(sum(sep)),open_hits=int(opening.sum()),tests=tests,training=sizes,loss=scores)
    if not common:
        failed = any(v["failed"] for v in tests.values()) or len(sep)<100 or sum(sep)<30
        result["status"] = "REJECTED" if failed else "HISTORICAL_UPDATE_ONLY"
    return result


def audit():
    for src in ("freeze382.md","design379.md","timing381.py","freeze295.md","freeze235.md","screen.py",
                "review23.py","review70.py","review102.py"):
        frozen(src)
    data = panel()
    result = assess(data,False)
    common = assess(data,True)
    result.update(freeze=LOCK,common=common,
                  method="Independent Agent. Raw 15-minute SIP by NY time, direct five-session paths, "
                         "separate single and common clock training, BFGS and direct circular block sampling.",
                  environment=dict(python=sys.version,executable=sys.executable,numpy=np.__version__,
                    scipy=scipy.__version__,duckdb=duckdb.__version__,OPENBLAS_NUM_THREADS=os.getenv("OPENBLAS_NUM_THREADS"),
                    invocation="python -B review382.py"))
    assert common["n"]<=result["n"]
    assert all(common["training"][q]<=n for q,n in result["training"].items())
    Path("r382").mkdir(exist_ok=True)
    Path("r382/independent.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    for r in (result,common):
        print({k:v for k,v in r.items() if k not in ("tests","common","method","environment")})
        print({k:(v["skill"],v["p"],v["adjusted"],v["failed"],v["no_open"]) for k,v in r["tests"].items()})


if __name__=="__main__":
    audit()
