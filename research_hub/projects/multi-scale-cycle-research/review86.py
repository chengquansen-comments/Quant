"""R86 independent audit. Run as for review23.py.
The reviewer's solver and direct circular resampler are reused, no main fits or scores.
"""
import csv
import json
from pathlib import Path
import subprocess

import numpy as np
from review23 import predict
from review70 import checked, bootstrap

LOCK = "5b38341b08bb63f842b162f967f047f56374c423"


def frozen(name):
    source = subprocess.check_output(["git", "show", LOCK + ":./" + name])
    assert source.replace(b"\r\n", b"\n") == Path(name).read_bytes().replace(b"\r\n", b"\n")
    return source


def panel(asset, rows, horizon):
    rows = [r for r in rows if r["symbol"] == asset]
    days = np.array([r["day"] for r in rows])
    assert list(days) == sorted(set(days)) and days[-1] == "2026-10-21"
    c = np.array([float(r["close"]) if r["quality"] == "PASS" else np.nan for r in rows])
    assert list(days[~np.isfinite(c)]) == (["2018-02-08"] if asset == "BTCUSDT" else [])
    if asset == "BTCUSDT":
        assert (np.diff(days.astype("datetime64[D]")).astype(int) == 1).all()
    ret = np.diff(np.log(c), prepend=np.nan)
    ew, last = None, None
    ids, labels, adverse, x = [], [], [], []
    for i in range(1, len(c)-horizon):
        if np.isfinite(ret[i]):
            if last is None:
                ew = ret[i]**2
            else:
                # adjust=False, ignore_na=False. BTC Feb 10 resumes after two missing returns.
                weight = .94**(i-last)
                if days[i] == "2018-02-10":
                    assert i-last == 3
                ew = (weight*ew + .06*ret[i]**2)/(weight+.06)
            last = i
        if i < 62 or not np.all(c[i-62:i+horizon+1] > 0):
            continue
        assert last == i
        future = [c[i+j]/c[i] for j in range(1, horizon+1)]
        low = 1-horizon/100
        hit = any(z <= low for z in future)
        extent = max(-np.log(z) for z in future)
        assert bool(extent >= -np.log(low)) == hit
        v = np.sqrt(ew)
        ids.append(i)
        labels.append(float(hit))
        adverse.append(extent/v)
        x.append([np.log(c[i]/c[i-21]), np.log(c[i]/max(c[i-62:i+1])), ret[i-20:i+1].std(ddof=1),
                  np.linalg.norm(np.minimum(0., ret[i-29:i+1]))/np.sqrt(30), v])
    return days, np.array(ids), np.array(labels), np.array(adverse), np.array(x)


def replay(asset, rows, h):
    days, idx, labels, adverse, x = panel(asset, rows, h)
    t, end = days[idx], days[idx+h]
    starts = [f"{y}-{m:02}-01" for y in (2024,2025,2026) for m in (1,4,7,10)]
    test = t >= starts[0]
    cols = dict(B=[0,1,2,3,4], Down=[3], EWMA=[4], T=[0], TD=[0,1], TDV=[0,1,2])
    pred = {k: [] for k in ("B", "shape", "Down", "EWMA", "U", "T", "TD", "TDV")}
    sizes, stress = {}, []
    for q, nextq in zip(starts, starts[1:]+["2027-01-01"]):
        tr = end < q
        use = (t >= q) & (t < nextq)
        assert tr.sum() >= 500 and end[tr][-1] < q <= t[use][0]
        sizes[q] = int(tr.sum())
        cut = np.quantile(x[tr, 2], .75)
        assert not np.any(x[use, 2] == cut)
        stress.extend(x[use, 2] > cut)
        pred["U"].extend([labels[tr].mean()]*int(use.sum()))
        for k, c in cols.items():
            pred[k].extend(predict(x[tr][:, c], labels[tr], x[use][:, c]))
        sample = adverse[tr]
        for sigma in x[use, 4]:
            # Direct exceedance count, including equality. No sort/search or forward values.
            pred["shape"].append(np.mean(sample*sigma >= -np.log(1-h/100)))
    with Path(f".local/review86-{asset}.csv").open("w", encoding="utf8", newline="") as fp:
        w = csv.writer(fp, lineterminator="\n")
        w.writerow(["day","y",*pred])
        w.writerows(zip(t[test], labels[test], *pred.values(), strict=True))
    loss = {k: np.square(np.array(v)-labels[test]) for k,v in pred.items()}
    return t[test], idx[test], labels[test], loss, np.array(stress), sizes


def audit(asset, rows, h):
    t, ix, y, loss, stress, sizes = replay(asset, rows, h)
    a, b = loss["B"], loss["shape"]
    def gain(mask):
        return 1-b[mask].sum()/a[mask].sum()
    skill = gain(slice(None))
    dist = (ix-ix[0]) % h
    phases = [gain(dist == j) for j in range(h)]
    independent, limit = [], 0
    for i, label in zip(ix, y, strict=True):
        if i >= limit:
            independent.append(label)
            limit = i+h
    years = np.array([s[:4] for s in t])
    annual = {k: gain(years == k) for k in sorted(set(years))}
    omit = {k: gain(years != k) for k in annual}
    d = a-b
    sums = [d[i:i+28].sum() for i in range(len(d)-27)]
    pairs = ((i,j) for j in range(28,len(sums)) for i in range(j-27))
    i, j = max(pairs, key=lambda pair: sums[pair[0]]+sums[pair[1]])
    keep = np.ones(len(t), dtype=bool)
    keep[i:i+28] = keep[j:j+28] = False
    boot = {str(k): bootstrap(d, k) for k in (28,84)}
    for entry in boot.values():
        entry["adjusted"] = min(1., 10*entry["p"])
    checks = dict(skill=skill >= .01, annual=len(annual)==3 and min(annual.values()) > 0,
                  omitted=min(omit.values()) > 0, omit2=gain(keep) > 0,
                  phases=sum(s>0 for s in phases) > h/2, stress=gain(stress) >= -.01, calm=gain(~stress) >= -.01)
    checks.update({k: b.mean() < loss[k].mean() for k in ("U","T","TD","TDV","Down","EWMA")})
    checks.update({"p"+k: v["adjusted"] <= .05 for k,v in boot.items()})
    failed = [k for k,v in checks.items() if not v]
    blocked = len(independent) < 100 or sum(independent) < 30
    status = "BLOCKED" if blocked else ("REJECTED" if failed else "HISTORICAL_PREDICTIVE")
    result = dict(freeze=LOCK, status=status, n=len(t), events=int(y.sum()), first=t[0], last=t[-1],
                  method="Independent Agent. Gap-decayed recursive EWMA, row-wise path and empirical counts, "
                         "BFGS, exhaustive disjoint pairs and explicit circular resampling.",
                  separated=len(independent), separated_events=int(sum(independent)), skill=skill,
                  **{k:v.mean() for k,v in loss.items()}, training=sizes, annual=annual, omit_year=omit,
                  omit2=gain(keep), starts=[t[i],t[j]], phases=phases, stress_n=int(stress.sum()),
                  stress=gain(stress), calm=gain(~stress), bootstrap=boot, failed=failed)
    print(json.dumps(result))
    return result


if __name__ == "__main__":
    for path in ("freeze86.md", "design84.md", "shape85.py", "screen.py", "validate30.py",
                 "conditional23.py", "review23.py", "review70.py"):
        frozen(path)
    raw = checked(Path(".local/bars.csv"), json.loads(frozen("snapshot.json"))["inputs"]["bars"])
    records = list(csv.DictReader(raw.decode().splitlines()))
    out = {asset:audit(asset, records, h) for asset,h in (("SMH",5), ("BTCUSDT",7))}
    Path("r86").mkdir(exist_ok=True)
    Path("r86/independent.json").write_text(json.dumps(out, indent=2, allow_nan=False)+"\n", encoding="utf8")
