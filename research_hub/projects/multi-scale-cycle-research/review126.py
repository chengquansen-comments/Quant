"""R126 independent audit. Run as for review23.py.
Raw readers, optimizer and direct bootstrap from prior independent reviews.
"""
import csv
from datetime import date
import json
from pathlib import Path
import subprocess

import numpy as np
from review23 import predict
from review70 import bootstrap
from review102 import daily, premarket

LOCK = "c1412b47f85b0d9499ac2315b0f61e9357c5a17f"


def frozen(path):
    raw = subprocess.check_output(["git","show",LOCK+":./"+path])
    assert raw.replace(b"\r\n", b"\n") == Path(path).read_bytes().replace(b"\r\n", b"\n")
    return raw


def panel():
    days, _, high, close = daily()
    pre = premarket(days)
    dates = list(map(date.fromisoformat, days))
    ret = np.diff(-np.log(close), prepend=np.nan)
    ew = ret[1]**2
    alive = 0
    ids, x, y = [], [], []
    for i in range(len(days)-5):
        prev, morning = i+1, i+2
        ew = .94*ew+.06*ret[prev]**2
        threshold = 1.15*close[i]
        accrued = (dates[prev]-dates[i]).days*close[i]*.05/365
        if high[prev]*1.00036+accrued >= threshold:
            continue
        alive += 1
        if prev < 62 or days[morning] not in pre:
            continue
        m = pre[days[morning]]
        previous_distance = np.log((threshold-accrued)/(1.00036*close[prev]))
        assert previous_distance > 0
        current_fee = (dates[morning]-dates[prev]).days*close[prev]*.05/365
        now = np.log((threshold-accrued-current_fee)/(1.00036*m))
        vol = ret[prev-20:morning].std(ddof=1)
        x.append([np.log(close[prev-21]/close[prev]), np.log(min(close[prev-62:morning])/close[prev]),
                  vol, np.linalg.norm(np.minimum(0, ret[prev-29:morning]))/np.sqrt(30), np.sqrt(ew),
                  previous_distance, previous_distance/(vol*2), np.log(m/close[prev]),
                  now, now/(vol*2)])
        # A premarket breach is diagnostic only. Use regular-session highs for the outcome.
        hit = False
        for k in range(morning,i+6):
            accrued += (dates[k]-dates[k-1]).days*close[k-1]*.05/365
            if high[k]*1.00036+accrued >= threshold:
                hit = True
                break
        ids.append(i)
        y.append(float(hit))
    ids, x, y = np.array(ids), np.array(x), np.array(y)
    breached = x[:,8] <= 0
    row = next(csv.DictReader(frozen("r124/coverage.csv").decode().splitlines()))
    coverage = dict(age=1, original_alive=alive, available=len(ids), past=int(breached.sum()),
                    past_and_hit=int(y[breached].sum()), event_without_premarket_breach=int(y[~breached].sum()))
    assert coverage == {k:int(v) for k,v in row.items()}
    return days, ids, x, y, breached, coverage


def separated(ids, labels):
    start, g = 0, []
    for i, y in zip(ids,labels,strict=True):
        if i >= start:
            g.append(y)
            start = i+5
    return dict(n=len(ids), events=int(labels.sum()), separated=len(g), separated_events=int(sum(g)))


def replay():
    days, ids, x, y, breached, coverage = panel()
    t, end = days[ids+2], days[ids+5]
    test = days[ids] >= "2023-01-01"
    assert days[ids[test][0]] >= "2023-01-01" and end[test][-1] == "2026-10-21"
    starts = [f"{yr}-{m:02}-01" for yr in range(2017,2027) for m in (1,4,7,10)]
    cols = dict(S=[5,6], C=list(range(7)), SG=[5,6,7], CG=list(range(8)), P=[8], PZ=[8,9])
    pred = {k:[] for k in [*cols,"U"]}
    sizes, early = {}, np.zeros(len(y),dtype=bool)
    for q, stop in zip(starts, starts[1:]+["2027-01-01"]):
        tr = end < q
        quarter = (t >= q) & (t < stop)
        use = test & quarter
        if tr.sum() < 500:
            assert not use.any()
            continue
        early |= quarter & (end < "2023-01-01")
        if not use.any():
            continue
        assert end[tr][-1] < q <= t[use][0]
        sizes[q] = int(tr.sum())
        for k, fields in cols.items():
            pred[k].extend(predict(x[tr][:,fields], y[tr], x[use][:,fields]))
        pred["U"].extend([y[tr].mean()]*int(use.sum()))
    prior = separated(ids[early], y[early])
    expected = next(csv.DictReader(frozen("r125/scores.csv").decode().splitlines()))
    assert all(prior[k] == int(expected[k]) for k in prior)
    with Path(".local/review126.csv").open("w", encoding="utf8", newline="") as fp:
        w = csv.writer(fp, lineterminator="\n")
        w.writerow(["day","y",*pred])
        w.writerows(zip(t[test],y[test],*pred.values(),strict=True))
    losses = {k:np.square(y[test]-v) for k,v in pred.items()}
    return t[test], ids[test], y[test], breached[test], losses, sizes, prior, coverage


def compare(t, loss, base, new):
    a, b = loss[base], loss[new]
    delta = a-b
    def gain(mask):
        return 1-b[mask].sum()/a[mask].sum()
    skill = gain(slice(None))
    years = np.array([d[:4] for d in t])
    annual = {yr:gain(years == yr) for yr in sorted(set(years))}
    omit = {yr:gain(years != yr) for yr in annual}
    sums = [delta[i:i+28].sum() for i in range(len(t)-27)]
    pairs = ((i,j) for j in range(28,len(sums)) for i in range(j-27))
    i, j = max(pairs, key=lambda ij:sums[ij[0]]+sums[ij[1]])
    keep = np.ones(len(t),dtype=bool)
    keep[i:i+28] = keep[j:j+28] = False
    boot = {str(k):bootstrap(delta,k) for k in (28,84)}
    for entry in boot.values():
        entry["adjusted"] = min(1.,16*entry["p"])
    gates = dict(skill=skill > .01 if base in ("P","PZ") else skill >= .01,
                 U=b.mean() < loss["U"].mean(), annual=sum(v>0 for v in annual.values()) >= 3,
                 omitted=min(omit.values()) > 0, omit2=gain(keep) > 0)
    gates.update({"p"+k:v["adjusted"] <= .05 for k,v in boot.items()})
    return dict(skill=skill, annual=annual, omit_year=omit, omit2=gain(keep), starts=[t[i],t[j]],
                bootstrap=boot, failed=[k for k,v in gates.items() if not v])


def audit():
    for path in ("freeze126.md","design124.md","survive125.py","barrier73.py","premarket99.py",
                 "validate30.py","conditional23.py","screen.py","review23.py","review70.py","review102.py"):
        frozen(path)
    t, ids, y, past, loss, sizes, prior, coverage = replay()
    stats = separated(ids,y)
    brier = {k:v.mean() for k,v in loss.items()}
    tests = {k:compare(t,loss,k,k+"G") for k in ("S","C")}
    same = {k+"_vs_"+b:compare(t,loss,b,k) for k in ("SG","CG") for b in ("P","PZ")}
    fail = [k+"."+s for k,v in tests.items() for s in v["failed"]]
    blocked = stats["separated"] < 100 or stats["separated_events"] < 30
    status = "BLOCKED" if blocked else ("REJECTED" if fail else "HISTORICAL_UPDATE_ONLY")
    diagnostic = {k:v[~past].mean() for k,v in loss.items()}
    surviving = dict(**separated(ids[~past],y[~past]), brier=diagnostic,
                     gain={k:1-diagnostic[k+"G"]/diagnostic[k] for k in ("S","C")},
                     same_clock={k+"_vs_"+b:1-diagnostic[k]/diagnostic[b] for k in ("SG","CG") for b in ("P","PZ")})
    result = dict(freeze=LOCK, status=status, **stats, first=t[0], last=t[-1],
                  method="Independent Agent. Explicit survival and accrued cost paths, SIP 09:00 New York, "
                         "BFGS, exhaustive block-pair deletion, direct circular resampling.",
                  **brier, training=sizes, discovery=prior, coverage=coverage, tests=tests, failed=fail,
                  same_clock=same, same_clock_pass=not blocked and all(not v["failed"] for v in same.values()),
                  premarket_breaches=int(past.sum()), breaches_and_hit=int(y[past].sum()), without_breach=surviving)
    Path("r126").mkdir(exist_ok=True)
    Path("r126/independent.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf8")
    print(json.dumps({k:v for k,v in result.items() if k!="same_clock"}))
    print({k:v["skill"] for k,v in same.items()})


if __name__ == "__main__":
    audit()
