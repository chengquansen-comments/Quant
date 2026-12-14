"""Independent R74 audit. Run from project directory as for review23.py.
Reviewer's BFGS solver and direct block resampling reused. No main model imports.
"""
import csv
import json
import subprocess
from datetime import date
from pathlib import Path

import numpy as np
from review23 import predict
from review70 import checked, bootstrap

LOCK = "c77a72f3da88fe409a50e61b20cad6742b829e8f"
SPLIT = "2023-01-01"


def frozen(path):
    blob = subprocess.check_output(["git", "show", LOCK + ":./" + path])
    assert blob.replace(b"\r\n", b"\n") == Path(path).read_bytes().replace(b"\r\n", b"\n")
    return blob


def load():
    for name in ("freeze74.md", "design72.md", "barrier73.py", "screen.py", "validate30.py",
                 "conditional23.py", "review23.py", "review70.py"):
        frozen(name)
    daily = checked(Path(".local/soxs.csv"), frozen("soxs.sha256").decode().strip())
    rows = list(csv.DictReader(daily.decode().splitlines()))
    raw = checked(Path(".local/bars.csv"), json.loads(frozen("snapshot.json"))["inputs"]["bars"])
    reference = [r for r in csv.DictReader(raw.decode().splitlines()) if r["symbol"] == "SOXS"]
    for a, b in zip(rows, reference, strict=True):
        assert a["day"] == b["day"] and float(a["close"]) == float(b["close"]) and b["quality"] == "PASS"
    days = np.array([r["day"] for r in rows])
    assert list(days) == sorted(set(days)) and days[-1] == "2026-10-21"
    dates = [date.fromisoformat(t) for t in days]
    high = np.array([float(r["high"]) for r in rows])
    close = np.array([float(r["close"]) for r in rows])
    fee = np.array([0.] + [close[i-1]*(dates[i]-dates[i-1]).days*.05/365 for i in range(1, len(days))])
    # The inverse-price baseline uses every daily close, including already-hit windows.
    r = np.diff(-np.log(close), prepend=np.nan)
    ew = r[1]**2
    features = {}
    for t in range(1, len(days)):
        ew = .94*ew+.06*r[t]**2
        if t >= 62:
            features[t] = [np.log(close[t-21]/close[t]), np.log(min(close[t-62:t+1])/close[t]),
                           r[t-20:t+1].std(ddof=1), np.linalg.norm(np.minimum(0, r[t-29:t+1]))/np.sqrt(30),
                           np.sqrt(ew)]
    return days, high, close, fee, features


def panel(inputs, age, benchmark):
    days, high, close, fee, features = inputs
    x, origins, y = [], [], []
    alive, future, reset, false, missed = 0, 0, 0, 0, 0
    for i in range(len(days)-5):
        t = i+age
        level = 1.15*close[i]
        paid = 0.
        for k in range(i+1, t+1):
            paid += fee[k]
            if high[k]*1.00036 + paid >= level:
                break
        else:
            alive += 1
            d = np.log((level-paid)/(1.00036*close[t]))
            assert d > 0
            fixed_hit, reset_hit, cost = False, False, 0.
            for k in range(t+1, i+6):
                cost += fee[k]
                exposure = high[k]*1.00036 + cost
                fixed_hit |= bool(exposure+paid >= level)
                reset_hit |= bool(exposure >= close[t]*1.15)
            future += fixed_hit
            reset += reset_hit
            missed += fixed_hit and not reset_hit
            false += reset_hit and not fixed_hit
            if t in features:
                b = features[t]
                x.append(b + [d, d/(b[2]*np.sqrt(5-age)), d*d])
                y.append(float(fixed_hit))
                origins.append(i)
    counts = dict(age=age, sessions_left=5-age, alive=alive, prior_hits=len(days)-5-alive,
                  future=future, reset=reset, missed=missed, false=false)
    assert counts == {k: int(v) for k, v in benchmark.items()}
    return np.array(origins), np.array(x), np.array(y), counts


def separation(ids, y):
    next_origin, labels = 0, []
    for i, value in zip(ids, y, strict=True):
        if i >= next_origin:
            labels.append(value)
            next_origin = i+5
    return dict(n=len(y), events=int(y.sum()), separated=len(labels), separated_events=int(sum(labels)))


def replay(days, age, ids, x, y, discovery_ref):
    update, end = days[ids+age], days[ids+5]
    test = days[ids] >= SPLIT
    columns = dict(B=[0,1,2,3,4], S=[5], C=[0,1,2,3,4,5], Splus=[5,6],
                   Cplus=[0,1,2,3,4,5,6], curve=[0,1,2,3,4,5,7], Down=[3], EWMA=[4])
    predictions = {k: [] for k in [*columns, "U"]}
    starts = [f"{yr}-{m:02}-01" for yr in range(2016, 2027) for m in (1,4,7,10)]
    discovery = np.zeros(len(ids), dtype=bool)
    sizes = {}
    for begin, stop in zip(starts, starts[1:]+["2027-01-01"]):
        train = end < begin
        q = (update >= begin) & (update < stop)
        valid = q & test
        if train.sum() < 500:
            assert not valid.any()
            continue
        discovery |= q & (end < SPLIT)
        if not valid.any():
            continue
        assert end[train][-1] < begin <= update[valid][0]
        sizes[begin] = int(train.sum())
        predictions["U"].extend([y[train].mean()]*int(valid.sum()))
        for k, cols in columns.items():
            predictions[k].extend(predict(x[train][:, cols], y[train], x[valid][:, cols]))
    prior = separation(ids[discovery], y[discovery])
    for k, v in prior.items():
        assert int(discovery_ref[k]) == v
    with Path(f".local/review74-{age}.csv").open("w", encoding="utf8", newline="") as fp:
        writer = csv.writer(fp, lineterminator="\n")
        writer.writerow(["day","y",*predictions,"origin","end"])
        writer.writerows(zip(update[test], y[test], *predictions.values(), days[ids[test]], end[test], strict=True))
    loss = {k: np.square(np.array(v)-y[test]) for k, v in predictions.items()}
    return update[test], loss, sizes, prior, separation(ids[test], y[test])


def paired(t, loss, key):
    a, b = loss[key], loss[key+"plus"]
    delta = a-b
    def skill(mask):
        return 1-b[mask].sum()/a[mask].sum()
    score = skill(slice(None))
    years = np.array([d[:4] for d in t])
    annual = {yr: skill(years == yr) for yr in sorted(set(years))}
    omit = {yr: skill(years != yr) for yr in annual}
    sums = np.array([delta[i:i+28].sum() for i in range(len(t)-27)])
    choices = ((i, j) for j in range(28, len(sums)) for i in range(j-27))
    i, j = max(choices, key=lambda p: sums[p[0]] + sums[p[1]])
    keep = np.ones(len(t), dtype=bool)
    keep[i:i+28] = keep[j:j+28] = False
    boot = {str(k): bootstrap(delta, k) for k in (28,84)}
    for entry in boot.values():
        entry["adjusted"] = min(1., 16*entry["p"])
    gates = dict(skill=score >= .01, annual=sum(s > 0 for s in annual.values()) >= 3,
                 omit_year=min(omit.values()) > 0, omit2=skill(keep) > 0)
    for other in ("B", "U", "Down", "EWMA"):
        gates[other] = b.mean() < loss[other].mean()
    if key == "C":
        gates["curve"] = b.mean() < loss["curve"].mean()
    for k, entry in boot.items():
        gates["p"+k] = entry["adjusted"] <= .05
    return dict(skill=score, annual=annual, omit_year=omit, omit2=skill(keep),
                starts=[t[i],t[j]], bootstrap=boot, failed=[k for k, good in gates.items() if not good])


def audit():
    data = load()
    reset = list(csv.DictReader(frozen("r72/reset.csv").decode().splitlines()))
    prior = list(csv.DictReader(frozen("r73/scores.csv").decode().splitlines()))
    out = {}
    for age in (1,2,3,4):
        ids, f, y, counts = panel(data, age, reset[age-1])
        t, loss, sizes, early, late = replay(data[0], age, ids, f, y, prior[age-1])
        brier = {k: v.mean() for k, v in loss.items()}
        tests = {k: paired(t, loss, k) for k in ("S", "C")}
        deficient = any(a["separated"] < 100 or a["separated_events"] < 30 for a in (early, late))
        failed = [k+"."+s for k, test in tests.items() for s in test["failed"]]
        status = "BLOCKED" if deficient else ("REJECTED" if failed else "HISTORICAL_PREDICTIVE")
        out[f"age{age}"] = dict(freeze=LOCK, status=status, **late, first=t[0], last=t[-1],
            method="Independent Agent. Explicit survival and reset paths, BFGS, exhaustive disjoint pairs, direct circular sampling.",
            distance_gain=1-brier["C"]/brier["B"], **brier, tests=tests, failed=failed, discovery=early,
            reset_check=counts, training=sizes)
        print(age, status, late, 1-brier["C"]/brier["B"], [(k, r["skill"], [z["p"] for z in r["bootstrap"].values()]) for k, r in tests.items()])
    Path("r74").mkdir(exist_ok=True)
    Path("r74/independent.json").write_text(json.dumps(out, indent=2, allow_nan=False)+"\n", encoding="utf8")


if __name__ == "__main__":
    audit()
