"""R119 independent historical audit. Run as for review23.py.
Use only the independent R102 source readers and R70 circular sampler.
"""
import csv
from datetime import date
import json
from pathlib import Path
import subprocess

import numpy as np
from review102 import daily, premarket
from review70 import bootstrap

LOCK = "76564077344fc2ef2fe8cc93b07861702f403baf"


def frozen(name):
    raw = subprocess.check_output(["git", "show", LOCK + ":./" + name])
    assert raw.replace(b"\r\n", b"\n") == Path(name).read_bytes().replace(b"\r\n", b"\n")
    return raw


def severity(days, high, close):
    dates = list(map(date.fromisoformat, days))
    losses = []
    for i in range(len(days)-5):
        paid, largest = 0., 0.
        for k in range(i+1, i+6):
            paid += .05*close[k-1]*(dates[k]-dates[k-1]).days/365
            outlay = high[k]*1.00036 + paid
            largest = max(largest, outlay/close[i]-1)
        losses.append(largest)
    v = np.array(losses)
    assert len(v) == 2514 and (v >= .15).sum() == 532
    labels = np.array([t[:4] for t in days[:-5]])
    groups = {"all":v, **{yr:v[labels == yr] for yr in sorted(set(labels))},
              **{f"phase{j}":v[j::5] for j in range(5)}}
    check = {}
    rows = list(csv.DictReader(frozen("r117/severity.csv").decode().splitlines()))
    assert {row["group"] for row in rows} == set(groups)
    max_error = 0.
    for row in rows:
        label = row["group"]
        a = groups[label]
        hit = a >= .15
        sorted_v = sorted(a)
        def quantile(p):
            loc = p*(len(a)-1)
            m = int(loc)
            return sorted_v[m]+(loc-m)*(sorted_v[m+1]-sorted_v[m])
        stats = dict(n=len(a), hits=int(hit.sum()), mean=a.mean(), p90=quantile(.90), p95=quantile(.95),
                     mean_if_hit=a[hit].mean(), mean_excess=np.maximum(0., a-.15).mean(),
                     share_below=a[~hit].sum()/a.sum(), share_if_hit=a[hit].sum()/a.sum(),
                     largest_three=sum(sorted_v[-3:])/a.sum())
        for k, value in stats.items():
            max_error = max(max_error, abs(value-float(row[k])))
        if label.startswith("phase") or label == "all":
            check[label] = stats
    assert max_error < 1e-8, max_error
    return v, dict(groups_checked=len(rows), max_absolute_error=max_error, **check)


def build():
    days, _, high, close = daily()
    y, check = severity(days, high, close)
    pre = premarket(days)
    ret = np.diff(-np.log(close), prepend=np.nan)
    ew = ret[1]**2
    ids, x = [], []
    for i in range(1, len(y)):
        ew = .94*ew+.06*ret[i]**2
        if i < 62 or days[i+1] not in pre:
            continue
        ids.append(i)
        x.append([np.log(close[i-21]/close[i]), np.log(min(close[i-62:i+1])/close[i]),
                  ret[i-20:i+1].std(ddof=1), np.linalg.norm(np.minimum(ret[i-29:i+1], 0))/np.sqrt(30),
                  np.sqrt(ew), np.log(pre[days[i+1]]/close[i])])
    ids = np.array(ids)
    return days[ids+1], days[ids+5], ids, np.array(x), y[ids], check


def ridge(a, y, b):
    # Augmented least-squares system with explicit unpenalized intercept.
    mu, std = np.mean(a, axis=0), np.std(a, axis=0)
    assert np.all(std > 0)
    def design(v):
        return np.column_stack((np.ones(len(v)), np.clip((v-mu)/std, -5, 5)))
    penalty = np.sqrt(10.)*np.eye(a.shape[1]+1)[1:]
    matrix = np.vstack((design(a), penalty))
    target = np.r_[y, np.zeros(a.shape[1])]
    coeff, _, rank, _ = np.linalg.lstsq(matrix, target, rcond=None)
    assert rank == matrix.shape[1]
    return design(b)@coeff


def replay():
    t, end, ids, x, y, check = build()
    starts = [f"{yr}-{m:02}-01" for yr in range(2023,2027) for m in (1,4,7,10)]
    test = t >= starts[0]
    assert test.sum() == 950
    cols = dict(SG=[3,5], CG=[0,1,2,3,4,5], S=[3], C=[0,1,2,3,4], gap=[5])
    out = {k:[] for k in ("structural","SG","CG","U","S","C","scaled","gap")}
    sizes = {}
    for q, stop in zip(starts, starts[1:]+["2027-01-01"]):
        tr, use = end < q, (t >= q) & (t < stop)
        assert tr.sum() >= 500 and end[tr][-1] < q <= t[use][0]
        sizes[q] = int(tr.sum())
        factor = np.mean((1+y[tr])/np.exp(x[tr,5]))
        out["structural"].extend(factor*np.exp(x[use,5])-1)
        out["U"].extend([y[tr].mean()]*int(use.sum()))
        out["scaled"].extend(x[use,4]*np.mean(y[tr]/x[tr,4]))
        for model, fields in cols.items():
            out[model].extend(ridge(x[tr][:,fields], y[tr], x[use][:,fields]))
    negative = {k:int((np.array(v)<0).sum()) for k,v in out.items()}
    pred = {k:np.maximum(0.,v) for k,v in out.items()}
    with Path(".local/review119.csv").open("w", encoding="utf8", newline="") as fp:
        w = csv.writer(fp, lineterminator="\n")
        w.writerow(["day","y",*pred])
        w.writerows(zip(t[test], y[test], *pred.values(), strict=True))
    err = {k:np.abs(v-y[test]) for k,v in pred.items()}
    return t[test], ids[test], y[test], err, sizes, negative, check


def compare(t, ids, y, err, key):
    a, b = err[key], err["structural"]
    def gain(mask):
        return 1-b[mask].sum()/a[mask].sum()
    skill = gain(slice(None))
    mse_gain = 1-(b@b)/(a@a)
    delta = a-b
    years = np.array([d[:4] for d in t])
    annual = {k:gain(years == k) for k in sorted(set(years))}
    omitted = {k:gain(years != k) for k in annual}
    phases = [gain((ids-ids[0])%5 == i) for i in range(5)]
    sums = [delta[i:i+28].sum() for i in range(len(t)-27)]
    pairs = ((i,j) for j in range(28,len(sums)) for i in range(j-27))
    i, j = max(pairs, key=lambda p: sums[p[0]]+sums[p[1]])
    keep = np.ones(len(t), dtype=bool)
    keep[i:i+28] = keep[j:j+28] = False
    trimmed = np.ones(len(t), dtype=bool)
    trimmed[np.argsort(-y, kind="stable")[:3]] = False
    boot = {str(k):bootstrap(delta,k) for k in (28,84)}
    for res in boot.values():
        res["adjusted"] = min(1., 4*res["p"])
    gates = dict(skill=skill >= .01, mse_gain=mse_gain >= .01, annual=min(annual.values()) > 0,
                 omit_year=min(omitted.values()) > 0, omit2=gain(keep) > 0, trim=gain(trimmed) > 0)
    gates.update({"p"+k:v["adjusted"] <= .05 for k,v in boot.items()})
    return dict(skill=skill, mse_gain=mse_gain, annual=annual, omit_year=omitted, trim=gain(trimmed),
                phases=phases, omit2=gain(keep), starts=[t[i],t[j]], bootstrap=boot,
                failed=[k for k,v in gates.items() if not v])


def audit():
    for path in ("freeze119.md","design117.md","severity118.py","calendar28.py","morning101.py",
                 "conditional23.py","validate30.py","review23.py","review70.py","review102.py"):
        frozen(path)
    t, ids, y, err, sizes, negative, check = replay()
    tests = {k:compare(t, ids, y, err, k) for k in ("SG","CG")}
    mae = {k:v.mean() for k,v in err.items()}
    mse = {k:np.mean(v*v) for k,v in err.items()}
    failed = [k+"."+s for k,r in tests.items() for s in r["failed"]]
    failed.extend("mae."+k for k,v in mae.items() if k != "structural" and v <= mae["structural"])
    status = "BLOCKED" if len(t) < 500 else ("REJECTED" if failed else "HISTORICAL_UPDATE_ONLY")
    result = dict(freeze=LOCK, status=status, n=len(t), first=t[0], last=t[-1], tests=tests,
                  method="Independent Agent. Direct positive peak losses, interpolated quantiles, "
                         "09:00 SIP, augmented ridge least squares, exhaustive block pairs and direct resampling.",
                  mae=mae, mse=mse, clipped=negative, training=sizes, r117=check, failed=failed)
    Path("r119").mkdir(exist_ok=True)
    Path("r119/independent.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf8")
    print(json.dumps({k:v for k,v in result.items() if k!="r117"}))
    print(check["groups_checked"], check["max_absolute_error"])


if __name__ == "__main__":
    audit()
