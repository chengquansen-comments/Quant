"""R131 independent ETH TFF replay. Run as for review23.py.
Only reviewer's prior BFGS and explicit circular block sampler are imported.
"""
import csv
from datetime import date, timedelta
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess

import numpy as np
from review23 import predict
from review70 import checked, bootstrap

LOCK = "df44c066c705ab310352c64623f3f0a235394fdd"
INPUTS = dict(tff130="4f6f08af47501c947bccc62e55306810788ff785f518580a7e6c490b9d128261",
              eth131="fb2093ea758278e5d09c91b1ffe2d95dbee498bf7e22cf8e3618e6699a343c55")
PAUSE = date(2025,9,1)
RESTART = date(2026,1,1)
STOP = date(2026,10,21)
WEEK = timedelta(days=7)


def frozen(name):
    raw = subprocess.check_output(["git","show",LOCK+":./"+name])
    assert raw.replace(b"\r\n", b"\n") == Path(name).read_bytes().replace(b"\r\n", b"\n")
    return raw


def positions():
    info = json.loads(frozen("r129/ETHUSDT.json"))
    keys = list(info["valid"])
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["observed", *keys])
    seen, series, counters = set(), {}, {}
    for source, digest in INPUTS.items():
        raw = json.loads(checked(Path(f".local/{source}.json"), digest))
        rows = [r for r in raw if r["cftc_contract_market_code"]=="146021"]
        if source == "eth131":
            assert len(rows)==len(raw)
        kept = 0
        for row in rows:
            assert row["contract_market_name"] == "ETHER CASH SETTLED"
            ref = date.fromisoformat(row["report_date_as_yyyy_mm_dd"][:10])
            assert ref not in seen
            seen.add(ref)
            counts = [int(row[k]) for k in keys]
            if source == "tff130":
                assert ref < PAUSE
                writer.writerow([ref, *counts])
            else:
                assert RESTART <= ref <= STOP
            oi, al, ash, ll, ls, rl, rs, nl, ns = counts
            assert min(counts) >= 0 and oi > 0 and rl+nl == rs+ns == oi
            if ref.weekday()!=1 or date(2018,12,1)<=ref<date(2019,4,1) or date(2023,1,1)<=ref<date(2023,4,1):
                continue
            x, control = (ll-ls)/oi, (al-ash)/oi
            assert max(abs(x),abs(control))<=1.
            kept += 1
            known = ref+timedelta(days=10)
            assert known.weekday()==4
            for lag in range(7):
                origin = known+timedelta(days=lag)
                # Retain only original discovery rows and newly matured 2026 origins.
                if (source=="tff130" and origin+WEEK>=PAUSE) or origin+WEEK>STOP:
                    continue
                assert origin not in series
                series[origin] = (x, control, lag)
        counters[source] = dict(records=len(rows), tuesdays_after_exclusions=kept)
    assert sha256(buffer.getvalue().encode()).hexdigest() == info["sha256"]
    assert counters["tff130"]["tuesdays_after_exclusions"] == 216
    return series, counters


def panel():
    positions_by_day, counts = positions()
    blob = checked(Path(".local/bars.csv"), json.loads(frozen("snapshot.json"))["inputs"]["bars"])
    rows = [r for r in csv.DictReader(blob.decode().splitlines()) if r["symbol"] == "ETHUSDT"]
    days = [date.fromisoformat(r["day"]) for r in rows]
    prices = np.array([float(r["close"]) if r["quality"]=="PASS" else np.nan for r in rows])
    assert days[-1] == STOP and days == [days[0]+timedelta(days=i) for i in range(len(days))]
    assert [t for t,p in zip(days,prices) if not np.isfinite(p)] == [date(2018,2,8)]
    r = np.diff(np.log(prices), prepend=np.nan)
    ew, last = None, None
    labels, x, t, first = [], [], [], []
    for i in range(1,len(days)-7):
        if np.isfinite(r[i]):
            if ew is None:
                ew = r[i]**2
            else:
                weight = .94**(i-last)
                ew = (weight*ew+.06*r[i]**2)/(weight+.06)
            last = i
        if days[i] not in positions_by_day:
            continue
        lev, mgr, lag = positions_by_day[days[i]]
        assert i>=62 and np.all(prices[i-62:i+8]>0)
        x.append([np.log(prices[i]/prices[i-21]), np.log(prices[i]/max(prices[i-62:i+1])),
                  np.std(r[i-20:i+1], ddof=1), np.linalg.norm(np.minimum(0,r[i-29:i+1]))/np.sqrt(30),
                  np.sqrt(ew), lev, mgr, np.linalg.norm(r[i-4:i+1])/np.sqrt(5)])
        labels.append(float(any(prices[j]/prices[i]<=1-.07 for j in range(i+1,i+8))))
        t.append(days[i])
        first.append(lag==0)
    assert len(t)==len(positions_by_day)
    return np.array(t), np.array(x), np.array(labels), np.array(first), counts


def replay():
    t, x, y, first, counts = panel()
    columns = dict(B=[0,1,2,3,4], X=[0,1,2,3,4,5], control=[0,1,2,3,4,6], fast=[0,1,2,3,4,7],
                   T=[0], TD=[0,1], TDV=[0,1,2], Down=[3], EWMA=[4])
    pred = {k:np.full(len(t),np.nan) for k in ("B","X","control","fast","U","T","TD","TDV","Down","EWMA")}
    sizes = {}
    starts = [date(yr,m,1) for yr in range(2021,2027) for m in (1,4,7,10)]
    for q, stop in zip(starts, starts[1:]+[STOP]):
        train = t < q-WEEK
        test = first & (t>=q) & (t<stop)
        if train.sum()<500 or not test.any():
            continue
        assert t[train][-1]+WEEK < q <= t[test][0]
        sizes[str(q)] = int(train.sum())
        pred["U"][test] = y[train].mean()
        for k, fields in columns.items():
            pred[k][test] = predict(x[train][:,fields], y[train], x[test][:,fields])
    old = (t<PAUSE) & np.isfinite(pred["B"])
    ref = next(r for r in csv.DictReader(frozen("r130/scores.csv").decode().splitlines()) if r["id"]=="ETHUSDT")
    assert int(ref["n"])==old.sum() and int(ref["events"])==y[old].sum()
    difference = max(abs(np.mean((v[old]-y[old])**2)-float(ref[k])) for k,v in pred.items())
    assert difference < 1e-9
    test = first & (t>=RESTART)
    assert all(np.all(np.isfinite(v[test])) for v in pred.values())
    with Path(".local/review131.csv").open("w", encoding="utf8", newline="") as fp:
        w = csv.writer(fp,lineterminator="\n")
        w.writerow(["day","y",*pred])
        w.writerows(zip(t[test],y[test],*(v[test] for v in pred.values()),strict=True))
    loss = {k:np.square(v[test]-y[test]) for k,v in pred.items()}
    return t[test], y[test], loss, counts, sizes, difference


def audit():
    for path in ("freeze131.md","design129.md","tff130.py","participation24.py",
                 "signals21.py","screen.py","review23.py","review70.py"):
        frozen(path)
    t, y, loss, counts, sizes, diff = replay()
    a, b = loss["B"], loss["X"]
    delta = a-b
    def gain(mask):
        return 1-b[mask].sum()/a[mask].sum()
    skill = gain(slice(None))
    sep, limit = [], date.min
    for day, hit in zip(t,y,strict=True):
        if day >= limit:
            sep.append(hit)
            limit = day+WEEK
    quarters = np.array([(d.month-1)//3+1 for d in t])
    annual = {str(k):gain(quarters==k) for k in range(1,5)}
    best = max(range(len(t)-3),key=lambda i:delta[i:i+4].sum())
    keep = np.ones(len(t),dtype=bool)
    keep[best:best+4] = False
    scores = {k:v.mean() for k,v in loss.items()}
    boot = {str(k):bootstrap(delta,k) for k in (4,12)}
    for v in boot.values():
        v["adjusted"] = min(1.,6*v["p"])
    gates = dict(skill=skill>=.01, quarterly=min(annual.values())>0, omit4=gain(keep)>0)
    gates.update({k:scores["X"]<v for k,v in scores.items() if k!="X"})
    gates.update({"p"+k:v["adjusted"]<=.05 for k,v in boot.items()})
    result = dict(status="BLOCKED", freeze=LOCK, n=len(t), events=int(y.sum()), first=str(t[0]), last=str(t[-1]),
                  method="Independent Agent. UTC date arithmetic, raw TFF checks, direct paths, BFGS, explicit resampling.",
                  reasons=["No verified first releases","Under three years","Under 100 separated labels","Under 30 separated events"],
                  inputs=INPUTS, reports=counts, training=sizes, max_r130_brier_difference=diff,
                  separated=len(sep), separated_events=int(sum(sep)), skill=skill, **scores, quarterly=annual,
                  omit4=gain(keep), block_start=str(t[best]), bootstrap=boot, failed=[k for k,v in gates.items() if not v])
    assert len(sep)<100 and sum(sep)<30 and len(set(d.year for d in t))==1
    Path("r131").mkdir(exist_ok=True)
    Path("r131/independent.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(json.dumps(result))


if __name__=="__main__":
    audit()
