"""Independent R70 historical replication. Run as for review23.py.
The only model code reused is the reviewer's BFGS solver from R23.
"""
import csv
import json
import subprocess
from collections import defaultdict
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
from review23 import predict

LOCK = "5906c6d94157e247675318b66e0f6b4d079b710f"
ROOT = Path("H:/Quant/data/local/soxs_template/refill_intraday_inputs/20261107T140253_663650Z")
SHORT = set("""2017-07-03 2017-11-24 2018-07-03 2018-11-23 2018-12-24
2019-07-03 2019-11-29 2019-12-24 2020-11-27 2020-12-24 2021-11-26
2022-11-25 2023-07-03 2023-11-24 2024-07-03 2024-11-29 2024-12-24
2025-07-03 2025-11-28 2025-12-24""".split())


def locked(path):
    raw = subprocess.check_output(["git", "show", LOCK + ":./" + path])
    assert raw.replace(b"\r\n", b"\n") == Path(path).read_bytes().replace(b"\r\n", b"\n")
    return raw


def checked(path, digest):
    blob = path.read_bytes()
    assert sha256(blob).hexdigest() == digest
    return blob


def inputs():
    for path in ("freeze70.md", "design66.md", "design68.md", "sip67.py", "anchor69.py",
                 "direct.py", "screen.py", "signals21.py", "validate30.py", "conditional23.py", "review23.py"):
        locked(path)
    spec = json.loads(locked("snapshot.json"))
    daily = checked(Path(".local/soxs.csv"), locked("soxs.sha256").decode().strip())
    bars = checked(Path(".local/bars.csv"), spec["inputs"]["bars"])
    data = list(csv.DictReader(daily.decode().splitlines()))
    alt = [r for r in csv.DictReader(bars.decode().splitlines()) if r["symbol"] == "SOXS"]
    for u, v in zip(data, alt, strict=True):
        assert u["day"] == v["day"] and v["quality"] == "PASS"
        assert float(u["close"]) == float(v["close"])
    days = [r["day"] for r in data]
    assert sorted(set(days)) == days and SHORT.issubset(days)
    checks = json.loads(locked("r66/checks.json"))
    m = json.loads(checked(ROOT / "manifest.json", checks["manifest"]))
    assert [m[k] for k in ("feed", "timeframe", "symbol", "adjustment")] == ["sip", "15Min", "SOXS", "split"]
    assert len(m["pages"]) == checks["pages"]
    by_day = defaultdict(dict)
    ny = ZoneInfo("America/New_York")
    unique, total = {}, 0
    for page in m["pages"]:
        src = json.loads(checked(ROOT / page["path"], page["sha256"]))["bars"]
        assert list(src) == ["SOXS"] and len(src["SOXS"]) == page["rows"]
        for row in src["SOXS"]:
            total += 1
            stamp = datetime.fromisoformat(row["t"]).astimezone(ny)
            assert stamp.second == stamp.microsecond == stamp.minute % 15 == 0
            if stamp in unique:
                assert row == unique[stamp]
                continue
            unique[stamp] = row
            minute = stamp.hour*60+stamp.minute
            if 570 <= minute < 960:
                by_day[str(stamp.date())][minute] = row
    assert total == checks["n"] and total-len(unique) == checks["duplicates"]
    values = {}
    for t in days:
        if t in SHORT or len(by_day[t]) != 26:
            continue
        a = [by_day[t][i] for i in range(570, 960, 15)]
        seq = np.array([a[0]["o"]] + [b["c"] for b in a])
        assert all(0 < b["l"] <= min(b["o"], b["c"]) <= max(b["o"], b["c"]) <= b["h"] for b in a)
        span = max(b["h"] for b in a)/min(b["l"] for b in a)
        values[t] = (np.linalg.norm(np.log(seq[1:]/seq[:-1])), np.log(span))
    assert len(values) == checks["full"]
    return days, np.array([float(r["high"]) for r in data]), np.array([float(r["close"]) for r in data]), values


def features():
    days, high, close, values = inputs()
    dates = list(map(date.fromisoformat, days))
    ret = np.diff(-np.log(close), prepend=np.nan)
    ew = ret[1]**2
    rows, ids = [], []
    for i in range(1, len(days)-5):
        ew = .94*ew + .06*ret[i]**2
        if i < 62 or days[i] not in values:
            continue
        rv, span = values[days[i]]
        rows.append([np.log(close[i-21]/close[i]), np.log(min(close[i-62:i+1])/close[i]),
                     np.std(ret[i-20:i+1], ddof=1), np.linalg.norm(np.minimum(ret[i-29:i+1], 0))/np.sqrt(30),
                     np.sqrt(ew), rv, np.linalg.norm(ret[i-4:i+1])/np.sqrt(5), span])
        ids.append(i)
    labels = {}
    for ref in json.loads(locked("r06/labels.json")):
        apr = ref["apr"]
        hits = []
        for i in range(len(days)-5):
            fee, hit = 0., False
            for j in range(i+1, i+6):
                fee += close[j-1]*apr*(dates[j]-dates[j-1]).days/365.
                if high[j]*1.00036 + fee >= 1.15*close[i]:
                    hit = True
                    break
            hits.append(hit)
        assert sum(hits) == ref["events"] and len(hits) == ref["n"]
        labels[apr] = np.array(hits, dtype=float)[ids]
    return np.array(days), np.array(ids), np.array(rows), labels


def replay():
    days, ids, f, y = features()
    t, end = days[ids], days[ids+5]
    starts = [f"{yr}-{mo:02}-01" for yr in range(2023, 2027) for mo in (1, 4, 7, 10)]
    target = t >= starts[0]
    assert t[target][-1] == "2026-10-14" and end[target][-1] == "2026-10-21"
    cols = dict(B=[0,1,2,3,4], X=[0,1,2,3,4,5], T=[0], TD=[0,1], TDV=[0,1,2],
                Down=[3], EWMA=[4], fast=[0,1,2,3,4,6], control=[0,1,2,3,4,7])
    output, sizes, stress = defaultdict(list), {}, []
    for q, stop in zip(starts, starts[1:]+["2027-01-01"]):
        train, test = end < q, (t >= q) & (t < stop)
        assert train.sum() >= 500 and end[train][-1] < t[test][0]
        sizes[q] = int(train.sum())
        threshold = np.quantile(f[train, 2], .75)
        assert not np.any(f[test, 2] == threshold)
        stress.extend(f[test, 2] > threshold)
        output["U"].extend([y[.05][train].mean()] * int(test.sum()))
        for apr, suffix in ((.05, ""), (0, "0"), (.1, "10")):
            output["y"+suffix].extend(y[apr][test])
            for k, c in cols.items():
                if suffix and k not in ("B", "X"):
                    continue
                output[k+suffix].extend(predict(f[train][:, c], y[apr][train], f[test][:, c]))
    dates = t[target]
    output = {k: np.array(v) for k, v in output.items()}
    keys = ["y", "B", "X"] + [k for k in output if k not in ("y", "B", "X")]
    with Path(".local/review70.csv").open("w", encoding="utf8", newline="") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(["day"]+keys)
        w.writerows(zip(dates, *(output[k] for k in keys), strict=True))
    separate, next_id = [], 0
    for i, pos in enumerate(ids[target]):
        if pos >= next_id:
            separate.append(i)
            next_id = pos+5
    return dates, output, np.array(stress), sizes, separate


def bootstrap(d, block):
    rng = np.random.default_rng(20261214)
    n = len(d)
    indices = rng.integers(n, size=(19999, (n+block-1)//block))
    sims = []
    for origins in np.array_split(indices, 50):
        idx = (origins[:, :, None]+np.arange(block)) % n
        sims.extend(d[idx.reshape(len(origins), -1)[:, :n]].mean(axis=1))
    p = (1+int(np.sum(np.array(sims) >= 2*d.mean())))/20000
    return dict(p=p, adjusted=min(1., 8*p), delta=d.mean(), ci=np.quantile(sims, [.025, .975]).tolist())


def audit():
    t, z, stress, sizes, separate = replay()
    def loss(k, suffix=""):
        return np.square(z[k+suffix]-z["y"+suffix])
    def skill(index=slice(None), suffix=""):
        return 1-loss("X", suffix)[index].sum()/loss("B", suffix)[index].sum()
    d = loss("B")-loss("X")
    sums = np.array([d[i:i+28].sum() for i in range(len(t)-27)])
    pairs = [(i, j) for j in range(28, len(sums)) for i in range(j-27)]
    a, b = max(pairs, key=lambda ij: sums[ij[0]]+sums[ij[1]])
    keep = np.ones(len(t), dtype=bool)
    keep[a:a+28] = keep[b:b+28] = False
    years = np.array([day[:4] for day in t])
    annual = {yr: skill(years == yr) for yr in sorted(set(years))}
    omit = {yr: skill(years != yr) for yr in annual}
    alt = {key: loss(key).mean() for key in ("U", "T", "TD", "TDV", "Down", "EWMA", "fast", "control")}
    apr = {k: dict(skill=skill(suffix=k), n=len(t), events=int(z["y"+k].sum()), B=loss("B", k).mean(),
                   X=loss("X", k).mean()) for k in ("0", "10")}
    boot = {str(k): bootstrap(d, k) for k in (28, 84)}
    npos = int(z["y"][separate].sum())
    tests = dict(skill=skill() >= .01, annual=sum(x > 0 for x in annual.values()) >= 3,
                 omit_year=min(omit.values()) > 0, omit2=skill(keep) > 0,
                 stress=skill(stress) >= -.01, calm=skill(~stress) >= -.01)
    tests.update({k: loss("X").mean() < v for k, v in alt.items()})
    tests.update({"apr"+k: v["skill"] > 0 for k, v in apr.items()})
    tests.update({"block"+k: v["adjusted"] <= .05 for k, v in boot.items()})
    failed = [k for k in tests if not tests[k]]
    status = "BLOCKED" if len(separate) < 100 or npos < 30 else ("REJECTED" if failed else "HISTORICAL_PREDICTIVE")
    result = dict(status=status, freeze=LOCK, n=len(t), events=int(z["y"].sum()), separated=len(separate),
                  separated_events=npos, first=t[0], last=t[-1], skill=skill(),
                  method="Independent Agent. Raw SIP slots in New York local time, explicit daily high labels, "
                         "BFGS, exhaustive disjoint pairs and explicit circular resampling.",
                  B=loss("B").mean(), X=loss("X").mean(), alternatives=alt, annual=annual,
                  omit_year=omit, omit2=skill(keep), starts=[t[a], t[b]], stress_n=int(stress.sum()),
                  stress=skill(stress), calm=skill(~stress), costs=apr, bootstrap=boot, training=sizes, failed=failed)
    Path("r70").mkdir(exist_ok=True)
    Path("r70/independent.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf8")
    print(json.dumps(result))


if __name__ == "__main__":
    audit()
