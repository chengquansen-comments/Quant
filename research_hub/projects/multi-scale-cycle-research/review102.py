"""PRE-UPDATE 1.0 independent historical replication. Run as for review23.py.
BFGS and explicit resampling from prior independent reviews, no main fit or score imports.
"""
import csv
from datetime import date, datetime, timedelta
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
from review23 import predict
from review70 import checked, bootstrap

LOCK = "587886967dba8e8dbf08cd5db5d0996a7dbeb02c"
DATA = Path("H:/Quant/data/local/data_center")
SIP = DATA.parent / "soxs_template/refill_intraday_inputs/20261107T140253_663650Z"


def frozen(name):
    raw = subprocess.check_output(["git", "show", LOCK + ":./" + name])
    assert raw.replace(b"\r\n", b"\n") == Path(name).read_bytes().replace(b"\r\n", b"\n")
    return raw


def daily():
    info = json.loads(frozen("snapshot.json"))
    manifest = json.loads(checked(DATA/"normalized/manifest.json", info["manifest_sha256"]))
    db = duckdb.connect(config={"threads": 3})
    db.read_parquet([str(DATA / name) for name in manifest["files"]["bars"]]).create_view("bars")
    rows = db.execute("""SELECT DISTINCT session,open,high,close,low FROM bars
        WHERE source='alpaca' AND symbol='SOXS' AND interval='1d'
        AND adjustment='split' AND market='us_equity' AND quality='PASS'
        ORDER BY session""").fetchall()
    db.close()
    for ref, header, fields in [("r29","day,open,high,close",(0,1,2,3)),
                                ("r100","day,high,low,close",(0,2,4,3))]:
        text = io.StringIO()
        w = csv.writer(text, lineterminator="\n")
        w.writerow(header.split(","))
        w.writerows([r[i] for i in fields] for r in rows)
        assert sha256(text.getvalue().encode()).hexdigest() == json.loads(frozen(ref+"/input.json"))["sha256"]
    assert all(min(r[1:]) > 0 and r[2] >= r[1] for r in rows)
    days = np.array([r[0] for r in rows])
    assert list(days) == sorted(set(days)) and days[-1] == "2026-10-21"
    return days, *(np.array([r[i] for r in rows]) for i in (1,2,3))


def premarket(days):
    meta = json.loads(frozen("r66/checks.json"))
    manifest = json.loads(checked(SIP/"manifest.json", meta["manifest"]))
    assert [manifest[k] for k in ("symbol","adjustment","feed","timeframe")] == ["SOXS","split","sip","15Min"]
    ny = ZoneInfo("America/New_York")
    valid = {}
    for p in manifest["pages"]:
        raw = json.loads(checked(SIP/p["path"], p["sha256"]))["bars"]
        assert list(raw) == ["SOXS"] and len(raw["SOXS"]) == p["rows"]
        for r in raw["SOXS"]:
            t = datetime.fromisoformat(r["t"]).astimezone(ny)
            if (t.hour, t.minute) != (9, 0):
                continue
            assert t.second == 0 and t.microsecond == 0
            cutoff = t.replace(minute=20)
            assert t+timedelta(minutes=15) <= cutoff < t+timedelta(minutes=30)
            key = str(t.date())
            if key in valid:
                assert r == valid[key]
            elif r["n"] > 0 and 0 < r["l"] <= r["c"] <= r["h"]:
                valid[key] = r
    for row in csv.DictReader(frozen("r99/quality.csv").decode().splitlines()):
        sessions = [d for d in days if d >= manifest["start"] and d.startswith(row["year"])]
        hits = [valid[d] for d in sessions if d in valid]
        assert len(sessions) == int(row["sessions"]) and len(hits) == int(row["records"])
        assert sum(q["v"] == 0 for q in hits) == int(row["zero_volume"])
    return {d:r["c"] for d,r in valid.items() if d >= manifest["start"]}


def build():
    days, opens, high, close = daily()
    pre = premarket(days)
    dates = list(map(date.fromisoformat, days))
    ret = np.diff(-np.log(close), prepend=np.nan)
    ew = ret[1]**2
    ids, features, labels, at_open = [], [], [], []
    for prev in range(1, len(days)-5):
        ew = .94*ew + .06*ret[prev]**2
        i = prev+1
        if prev < 62 or days[i] not in pre:
            continue
        price = close[prev]
        features.append([np.log(close[prev-21]/price), np.log(min(close[prev-62:i])/price),
                         ret[prev-20:i].std(ddof=1), np.linalg.norm(np.minimum(ret[prev-29:i], 0))/np.sqrt(30),
                         np.sqrt(ew), np.log(pre[days[i]]/price)])
        ids.append(i)
        # Current regular-session prices appear only in labels and ex-post attribution.
        carry = 0.
        hit = False
        for k in range(i, i+5):
            carry += close[k-1]*.05*(dates[k]-dates[k-1]).days/365
            if k == i:
                at_open.append(opens[k]*1.00036+carry >= price*1.15)
            if high[k]*1.00036+carry >= price*1.15:
                hit = True
                break
        labels.append(float(hit))
    ids = np.array(ids)
    assert np.all(np.array(labels)[at_open] == 1)
    return days[ids], days[ids+4], np.array(features), np.array(labels), np.array(at_open)


def replay():
    t, end, x, y, opening = build()
    starts = [f"{yr}-{m:02}-01" for yr in (2023,2024,2025,2026) for m in (1,4,7,10)]
    test = t >= starts[0]
    cols = dict(gap=[5], B=[0,1,2,3,4], BG=[0,1,2,3,4,5], Down=[3], DG=[3,5])
    outputs = {name:[] for name in ["U",*cols]}
    training = {}
    for q, stop in zip(starts, starts[1:]+["2027-01-01"]):
        tr, use = end < q, (t >= q) & (t < stop)
        assert tr.sum() >= 500 and end[tr][-1] < q <= t[use][0]
        training[q] = int(tr.sum())
        outputs["U"].extend([y[tr].mean()]*int(use.sum()))
        for k, fields in cols.items():
            outputs[k].extend(predict(x[tr][:, fields], y[tr], x[use][:, fields]))
    with Path(".local/review102.csv").open("w", encoding="utf8", newline="") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(["day","y",*outputs])
        w.writerows(zip(t[test], y[test], *outputs.values(), strict=True))
    separated, cutoff = [], ""
    for iday, last, hit in zip(t[test], end[test], y[test], strict=True):
        if iday > cutoff:
            separated.append(hit)
            cutoff = last
    loss = {k:np.square(y[test]-v) for k,v in outputs.items()}
    return t[test], y[test], opening[test], loss, separated, training


def compare(t, opening, loss, name, new):
    a, b = loss[name], loss[new]
    delta = a-b
    def gain(mask):
        return 1-b[mask].sum()/a[mask].sum()
    years = np.array([d[:4] for d in t])
    annual = {k:gain(years == k) for k in sorted(set(years))}
    sums = [delta[i:i+28].sum() for i in range(len(t)-27)]
    pairs = ((i,j) for j in range(28, len(sums)) for i in range(j-27))
    i, j = max(pairs, key=lambda p: sums[p[0]]+sums[p[1]])
    keep = np.ones(len(t), dtype=bool)
    keep[i:i+28] = keep[j:j+28] = False
    boot = {str(k):bootstrap(delta, k) for k in (28,84)}
    for res in boot.values():
        res["adjusted"] = min(1., 4*res["p"])
    skill = gain(slice(None))
    tests = dict(skill=skill >= .01, annual=min(annual.values()) > 0, omit2=gain(keep) > 0,
                 U=b.mean() < loss["U"].mean(), gap=b.mean() < loss["gap"].mean())
    tests.update({"p"+k:v["adjusted"] <= .05 for k,v in boot.items()})
    parts = {}
    for label, mask in (("open_hit", opening), ("not_open_hit", ~opening)):
        parts[label] = dict(n=int(mask.sum()), loss_diff_sum=delta[mask].sum(),
                            contribution=delta[mask].sum()/len(t), fraction=delta[mask].sum()/delta.sum(),
                            base=a[mask].mean(), updated=b[mask].mean(), skill=gain(mask))
    return dict(skill=skill, annual=annual, omit2=gain(keep), starts=[t[i],t[j]], bootstrap=boot,
                attribution=parts, failed=[k for k,v in tests.items() if not v])


def audit():
    for path in ("freeze102.md","design99.md","design100.md","premarket99.py","morning101.py",
                 "validate30.py","conditional23.py","screen.py","review23.py","review70.py"):
        frozen(path)
    t, y, opening, loss, sep, sizes = replay()
    tests = {k:compare(t, opening, loss, k, v) for k,v in [("B","BG"),("Down","DG")]}
    failed = [k+"."+bad for k,v in tests.items() for bad in v["failed"]]
    blocked = len(sep) < 100 or sum(sep) < 30
    status = "BLOCKED" if blocked else ("REJECTED" if failed else "HISTORICAL_UPDATE_ONLY")
    result = dict(freeze=LOCK, status=status, n=len(t), first=t[0], last=t[-1], events=int(y.sum()),
                  method="Independent Agent. 09:00 New York SIP only, row-wise ACT/365 daily paths, "
                         "R29 open ex post, BFGS, exhaustive pair trimming, explicit circular resampling.",
                  separated=len(sep), separated_events=int(sum(sep)), open_hits=int(opening.sum()),
                  **{k:v.mean() for k,v in loss.items()}, training=sizes,
                  ranking=sorted(["BG","DG"], key=lambda k: loss[k].mean()), tests=tests, failed=failed)
    Path("r102").mkdir(exist_ok=True)
    Path("r102/independent.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf8")
    print(json.dumps(result))


if __name__ == "__main__":
    audit()
