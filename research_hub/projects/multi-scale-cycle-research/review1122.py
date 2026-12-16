"""MACRO-SPOT-RISK 1.1 independent review at 5dcaf0843db16b24200ba299a8fca89d53ce6736."""
import csv
import hashlib
import json
import math
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parent
RAW = ROOT / ".local"
UTC = timezone.utc
NY = ZoneInfo("America/New_York")
FIRST = date(2017, 8, 17)
FINAL = date(2026, 2, 19)
ZERO = datetime(2017, 8, 1, tzinfo=UTC)
STEP = timedelta(minutes=5)
DAYS = 288
SOURCE = ("US_CPI", "JOBS", "MBOS")
CASES = [("JOBS", "BTCUSDT", 30), ("JOBS", "ETHUSDT", 30), ("JOBS", "ETHUSDT", 60),
         ("JOBS", "ETH_BTC", 30), ("JOBS", "ETH_BTC", 60), ("JOBS", "ETH_BTC", 360),
         ("US_CPI", "ETH_BTC", 60)]


def records(filename, sha):
    b = (ROOT / filename).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(b).hexdigest() != sha:
        raise ValueError(filename)
    return csv.DictReader(b.decode("utf8").splitlines())


def flags():
    events = {s: set() for s in SOURCE}
    for r in records("r156/releases.csv", "aea202c960cb85b7bc0d86af19ac7253c2f8beb65bfb802fb7957b2695a3824c"):
        if r["name"] in ("cpi", "jobs") and r["verified"] == "True":
            events["US_CPI" if r["name"] == "cpi" else "JOBS"].add(date.fromisoformat(r["day"]))
    for r in records("r949/events.csv", "3b60d2d7bdf2aa5cf98354a68957b91eb915158fe240f430e5d6340e8b86c6f5"):
        if r["event"] == "MBOS" and r["timing"] == "timestamp":
            public = datetime.fromisoformat(r["ready"]).astimezone(NY)
            assert public.time() == time(8, 30)
            events["MBOS"].add(public.date())
    readings = []
    for i in range((FINAL-FIRST).days+1):
        d = FIRST + timedelta(days=i)
        if d.weekday() < 5:
            local = datetime.combine(d, time(8, 30), NY)
            readings.append((local.astimezone(UTC), d.weekday(), int(bool(local.dst())),
                             [int(d in events[k]) for k in SOURCE]))
    return readings


def archive(row, folders):
    name = row["url"].split("/")[-1]
    assert name == f"{row['symbol']}-5m-{row['month']}.zip"
    for folder in ("spot1108", "spot223", "spot270"):
        path = RAW / folder / name
        if not path.exists():
            continue
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != row["sha256"]:
            continue
        folders[folder] += 1
        with ZipFile(BytesIO(data)) as z:
            member, = z.namelist()
            body = z.read(member)
        lines = body.splitlines()
        values = np.fromstring(b",".join(lines), dtype=float, sep=",")
        assert values.size == len(lines)*12
        return values.reshape(-1, 12)
    raise ValueError(name)


def markets():
    registry = list(records("r1108/inputs.csv", "59532bb6c974d7234cfcfc08a698f572b38a63e70aac8f24703a187a624885e8"))
    months = {f"{t//12:04d}-{t%12+1:02d}" for t in range(2017*12+7, 2026*12+11)}
    prices, stats, folders = {}, {}, Counter()
    length = (datetime(2026, 12, 1, tzinfo=UTC) - ZERO) // STEP + 1
    for asset in ("BTCUSDT", "ETHUSDT"):
        rows = [r for r in registry if r["symbol"] == asset]
        assert len(rows) == len(months) and {r["month"] for r in rows} == months
        seen = np.zeros(length, dtype=int)
        out = np.full(length, np.nan)
        invalid = 0
        for r in rows:
            matrix = archive(r, folders)
            tick = 1000 if r["month"] < "2025-01" else 1000000
            start = matrix[:, 0].astype(np.int64)
            close = matrix[:, 6].astype(np.int64)
            width = 300*tick
            op, hi, lo, final, volume = matrix[:, 1:6].T
            idx = (start - int(ZERO.timestamp())*tick)//width + 1
            assert min(idx) > 0 and max(idx) < length
            valid = ((start % width == 0) & (close == start + width - 1) & (lo > 0) &
                     (op >= lo) & (op <= hi) & (final >= lo) & (final <= hi) &
                     (volume >= 0) & np.isfinite(matrix[:, :7]).all(axis=1))
            invalid += int((~valid).sum())
            np.add.at(seen, idx, 1)
            out[idx[valid]] = 100 * np.log(final[valid])
        out[seen != 1] = np.nan
        # Prices are indexed by the exclusive end. Exclude every bar opened on the UTC outage date.
        skip = (datetime(2018, 2, 8, tzinfo=UTC) - ZERO)//STEP + 1
        out[skip:skip+DAYS] = np.nan
        stats[asset] = dict(records=int(seen.sum()), invalid=invalid, duplicates=int((seen > 1).sum()),
                            usable=int(np.isfinite(out).sum()))
        prices[asset] = out
    prices["ETH_BTC"] = prices["ETHUSDT"] - prices["BTCUSDT"]
    return prices, dict(files=dict(folders), series=stats)


def risk(delta):
    return math.log(math.sqrt(float(delta @ delta) / len(delta)))


def features(p, meetings, horizon, delayed):
    # Maintain histories before eligibility filtering. An otherwise valid date can support a later same-weekday control.
    pool = [[] for _ in range(5)]
    result = []
    for t, weekday, dst, event in meetings:
        k = (t - ZERO) // STEP
        origin = t + (1 + int(delayed))*STEP
        end = origin + timedelta(minutes=horizon)
        i, j = (origin-ZERO)//STEP, (end-ZERO)//STEP
        assert ZERO+k*STEP == t and j-i == horizon//5
        if not np.isfinite(p[k-7*DAYS:j+1]).all():
            continue
        prev = np.diff(p[k-7*DAYS:k+1])
        future = np.diff(p[i:j+1])
        if not np.any(prev[-12:]) or not np.any(future):
            continue
        mature = datetime.combine((end-timedelta(microseconds=1)).date(), time.min, UTC) + timedelta(days=3)
        y = risk(future)
        history = [value for stamp, value in pool[weekday] if stamp < origin]
        pool[weekday].append((mature, y))
        if len(history) < 4:
            continue
        jump = p[k+1] - p[k]
        hold = risk(prev[-DAYS:])
        simple = [int(weekday == d) for d in range(1, 5)] + [hold, abs(jump)]
        full = simple + [risk(prev[-12:]), risk(prev), jump, p[k]-p[k-DAYS], dst, sum(history[-4:])/4]
        result.append((origin, end, mature, y, hold, full + event))
    return result


def forecasts(panel, event, asset, minutes, mode):
    x = np.array([r[-1] for r in panel])
    y = np.array([r[3] for r in panel])
    releases = [r[2] for r in panel]
    assert all(a < b for a, b in zip(releases, releases[1:]))
    own = 12 + SOURCE.index(event)
    others = [k for k in (12, 13, 14) if k != own]
    cols = dict(S=list(range(6))+others, C=list(range(12))+others,
                Sx=list(range(6))+[12, 13, 14], Cx=list(range(15)))
    for index, (origin, end, mature, truth, hold, _) in enumerate(panel):
        if not x[index, own]:
            continue
        n = sum(r < origin for r in releases)
        if n < 252 or x[:n, own].sum() < 10:
            continue
        assert releases[n-1] < origin <= releases[n] <= mature
        row = dict(event=event, asset=asset, minutes=minutes, mode=mode, origin=str(origin), end=str(end),
                   mature=str(mature), last=str(releases[n-1]), n_train=n, truth=truth, U=float(y[:n].mean()), hold=hold)
        center = x[:n].mean(axis=0)
        scale = x[:n].std(axis=0)
        scale[scale < 1e-12] = 1
        z = (x[:n]-center)/scale
        query = (x[index]-center)/scale
        gram = z.T @ z + 4*np.eye(z.shape[1])
        rhs = z.T @ (y[:n] - row["U"])
        for model, keys in cols.items():
            coef = np.linalg.solve(gram[np.ix_(keys, keys)], rhs[keys])
            row[model] = float(row["U"] + query[keys] @ coef)
            if n % 13 == 0:
                matrix = np.vstack([z[:, keys], 2*np.eye(len(keys))])
                target = np.r_[y[:n]-row["U"], np.zeros(len(keys))]
                other = np.linalg.lstsq(matrix, target, rcond=None)[0]
                assert abs(row[model] - row["U"] - query[keys] @ other) < 1e-10
        yield row


def bootstrap(delta, length):
    n = len(delta)
    count = math.ceil(n / length)
    tail = n - (count-1)*length
    ring = np.r_[delta, delta[:length]]
    sums = np.array([math.fsum(ring[i:i+length]) for i in range(n)])
    ends = np.array([math.fsum(ring[i:i+tail]) for i in range(n)])
    threshold = 2 * math.fsum(delta)
    rng = np.random.default_rng(20261216)
    exceed = 0
    for offset in range(0, 499999, 10000):
        batch = min(10000, 499999-offset)
        starts = rng.integers(n, size=(batch, count))
        total = sums[starts[:, :-1]].sum(axis=1) + ends[starts[:, -1]]
        assert np.all(abs(total-threshold) > 1e-11)
        exceed += int(np.count_nonzero(total >= threshold))
    return (1 + exceed)/500000


def compare(rows, event, asset, minutes, mode):
    recent = np.array([r["origin"][:10] >= "2023-01-01" for r in rows])
    summary = dict(event=event, asset=asset, minutes=minutes, mode=mode, n=len(rows),
                   recent_n=int(recent.sum()), first=rows[0]["origin"], final=rows[-1]["origin"])
    errors = {k: np.abs([r[k]-r["truth"] for r in rows]) for k in ("S", "Sx", "C", "Cx", "U", "hold")}
    tests, failed = [], []
    summary["gains"] = {}
    for model in ("Sx", "Cx"):
        for control in (model[0], "U", "hold"):
            a, b = errors[model], errors[control]
            key = model+"-"+control
            metrics = {}
            for name, power in (("mse", 2), ("mae", 1)):
                metrics[name] = float(1-np.sum(a**power)/np.sum(b**power))
                metrics["recent_"+name] = float(1-np.sum(a[recent]**power)/np.sum(b[recent]**power))
                if metrics["recent_"+name] <= 0:
                    failed.append(key+"-"+name)
            summary["gains"][key] = metrics
            if mode == "base":
                for length in (3, 6):
                    p = bootstrap(b**2 - a**2, length)
                    tests.append(dict(event=event, asset=asset, minutes=minutes, model=model, control=control,
                                      L=length, p=p, adjusted=min(1., 900*p)))
    summary["recent_failures"] = failed
    summary["recent_pass"] = not failed
    if mode == "base":
        summary["passed_tests"] = sum(item["adjusted"] <= .05 for item in tests)
    return summary, tests


def run():
    prices, coverage = markets()
    readings = flags()
    coverage["weekdays"] = len(readings)
    coverage["flags"] = {k: sum(r[-1][i] for r in readings) for i,k in enumerate(SOURCE)}
    collected, summaries, tests, outcomes = [], [], [], []
    for event, asset, minutes in CASES:
        groups = {}
        for mode in ("base", "delay"):
            data = features(prices[asset], readings, minutes, mode == "delay")
            rows = list(forecasts(data, event, asset, minutes, mode))
            summary, results = compare(rows, event, asset, minutes, mode)
            summary["complete"] = len(data)
            collected.extend(rows)
            summaries.append(summary)
            groups[mode] = summary
            tests.extend(results)
        accepted = groups["base"]["passed_tests"] == 12 and all(g["recent_pass"] for g in groups.values())
        outcomes.append(dict(event=event, asset=asset, minutes=minutes, status="REVIEW_ONLY" if accepted else "REJECTED"))
    assert len(tests) == 84
    return collected, dict(n=len(collected), coverage=coverage, summaries=summaries, tests=tests, outcomes=outcomes)


if __name__ == "__main__":
    rows, report = run()
    folder = ROOT / "r1122"
    folder.mkdir(exist_ok=True)
    with (folder / "independent.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (folder / "independent.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(len(rows), report["coverage"])
    for s in report["summaries"]:
        print(s["event"],s["asset"],s["minutes"],s["mode"],s["n"],s["recent_n"],
              s.get("passed_tests"),s["recent_failures"],s["gains"]["Sx-S"]["mse"],s["gains"]["Cx-C"]["mse"])
    print("pmin",min(report["tests"], key=lambda r:r["p"]))
