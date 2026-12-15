"""LONG-RELEASE 1.1 independent check at ca39cf0a14ad1620aece01df45badcd41f2fabe7."""
import csv
import hashlib
import json
import math
from bisect import bisect_right
from datetime import datetime, time, timedelta, timezone
from io import BytesIO
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import exchange_calendars as xc
import numpy as np

from review431 import ROOT, RAW, estimate

UTC = timezone.utc
ET = ZoneInfo("America/New_York")
LIMIT = datetime(2026, 12, 15, tzinfo=UTC)
RECENT = datetime(2016, 10, 1, tzinfo=UTC)
CORRECTION = 17496
PAIRINGS = [(ext, ref) for ext in ("Sx", "Cx") for ref in (ext[0], "U", "hold")]


def checked(path, sha):
    raw = path.read_bytes()
    if path.suffix == ".csv":
        raw = raw.replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError(path)
    return raw


def events():
    a = checked(ROOT / "r690/actions.csv", "e53bda4ef153e79cb080b71b2e42667cbc2599fd92e8b7383fc6de61d22c4662")
    c = checked(ROOT / "r289/clock.csv", "b013c21e0f3a94dae3b4929ff7513f934b6b0420b2cbc92418c5b18d3292004c")
    actions = {}
    for row in csv.DictReader(a.decode().splitlines()):
        assert row["date"] not in actions
        actions[row["date"]] = 100 * float(row["delta"])
    for row in csv.DictReader(c.decode().splitlines()):
        if row["Unscheduled"] == "0" and "1994-02" <= row["Date"][:7] <= "2026-09":
            local = datetime.fromisoformat(row["date_time"]).replace(tzinfo=ET)
            assert row["Date"] == str(local.date())
            yield local, actions.get(row["Date"], 0.)


def french(filename, industry):
    digest = json.loads((ROOT / "r977/inputs.json").read_bytes())[filename]
    blob = checked(RAW / "spf426" / filename, digest)
    with ZipFile(BytesIO(blob)) as archive:
        member, = archive.namelist()
        lines = archive.read(member).decode("latin1").splitlines()
    header = next(i for i, line in enumerate(lines) if line.startswith(","))
    if industry:
        assert "Value Weighted Returns -- Daily" in lines[header-1]
    names = [x.strip() for x in lines[header].split(",")]
    series = {}
    for row in csv.reader(lines[header+1:]):
        if not row or not row[0].isdigit():
            break
        if row[0] < "19920101":
            continue
        d = datetime.strptime(row[0], "%Y%m%d").date()
        assert d not in series
        fields = ("Banks",) if industry else ("Mkt-RF", "RF")
        values = [float(row[names.index(k)]) for k in fields]
        assert min(values) > -99.99 and all(map(math.isfinite, values))
        series[d] = 100 * math.log1p(sum(values)/100)
    return series


def data():
    calendar = xc.get_calendar("XNYS", start="1992-01-01", end="2026-10-31")
    times = [t.to_pydatetime().astimezone(UTC) for t in calendar.schedule["close"]]
    dates = [t.date() for t in times]
    market = french("daily498.zip", False)
    banks = french("industries976.zip", True)
    assert list(market) == list(banks) == dates
    return times, dates, dict(Market=np.array(list(market.values())), Banks=np.array(list(banks.values())))


def rms(x):
    return float(np.sqrt(np.mean(x**2)))


def windows(meetings, times, dates, returns, mode):
    delay = 93 if mode == "slow" else 1
    for local, bps in meetings:
        release = local.astimezone(UTC)
        i = bisect_right(times, release)
        j = i + 252
        if j >= len(times):
            continue
        mature = datetime.combine(dates[j] + timedelta(days=94), time.min, UTC)
        if mature >= LIMIT:
            continue
        stop = local.date() - timedelta(days=delay)
        k = bisect_right(dates, stop)
        assert times[i-1] <= release < times[i] and 63 <= k <= i and dates[k-1] <= stop < dates[k]
        short, medium, long = (returns[k-n:k] for n in (5, 21, 63))
        features = [medium.sum(), rms(medium), short.sum(), long.sum(), rms(long), rms(short), bps, 0.]
        future = returns[i+1:j+1]
        assert len(future) == 252
        yield dict(period=str(local.date()), release=str(release), control=str(dates[k-1]), origin=times[i],
                   end=times[j], mature=mature, truth=math.log(rms(future)), positive=round(float(future.sum()), 10) > 0,
                   hold=math.log(features[1]), x=features)


def predict(cases, asset, mode):
    x = np.array([r["x"] for r in cases])
    y = np.array([r["truth"] for r in cases])
    positive = np.array([r["positive"] for r in cases])
    mature = [r["mature"] for r in cases]
    assert all(t < u for t, u in zip(mature, mature[1:]))
    columns = dict(S=[0, 1], C=list(range(6)), Sx=[0, 1, 6, 7], Cx=list(range(8)))
    retained_until = None
    for i, row in enumerate(cases):
        n = sum(t < row["origin"] for t in mature)
        hits = int(positive[:n].sum())
        if n < 30 or min(hits, n-hits) < 3:
            continue
        assert mature[n-1] < row["origin"] <= mature[n] <= row["mature"]
        separate = retained_until is None or row["origin"] >= retained_until
        if separate:
            retained_until = row["end"]
        out = dict(asset=asset, mode=mode, period=row["period"], release=row["release"],
                   origin=str(row["origin"]), end=str(row["end"]), mature=str(row["mature"]),
                   last=str(mature[n-1]), n_train=n, truth=row["truth"], U=float(y[:n].mean()), hold=row["hold"])
        for label, indexes in columns.items():
            out[label] = estimate(x[:n, indexes], y[:n], x[i, indexes], binary=False)
        yield dict(**out, separate=separate, control=row["control"], train_positive=hits)


def bootstrap(delta, length):
    # Each draw concatenates ceil(n/L) circular blocks. The last contributes only its first r observations.
    n = len(delta)
    blocks = math.ceil(n / length)
    tail = n - (blocks - 1) * length
    full_sums = np.array([math.fsum(delta[(start+i) % n] for i in range(length)) for start in range(n)])
    tail_sums = np.array([math.fsum(delta[(start+i) % n] for i in range(tail)) for start in range(n)])
    rng = np.random.default_rng(20261216)
    cutoff = 2 * delta.sum()
    exceedances = 0
    for offset in range(0, 499999, 10000):
        batch = min(10000, 499999 - offset)
        starts = rng.integers(n, size=(batch, blocks))
        totals = full_sums[starts[:, :-1]].sum(axis=1) + tail_sums[starts[:, -1]]
        assert np.all(np.abs(totals - cutoff) > 1e-11)
        exceedances += int((totals >= cutoff).sum())
    return (1 + exceedances) / 500000


def audit_group(rows, asset, mode):
    dates = [datetime.fromisoformat(r["origin"]) for r in rows]
    ends = [datetime.fromisoformat(r["end"]) for r in rows]
    losses = {k: np.array([(r[k] - r["truth"])**2 for r in rows]) for k in ("S", "C", "U", "hold", "Sx", "Cx")}
    summary = dict(asset=asset, regime=mode, first=rows[0]["period"], final=rows[-1]["period"])
    tests = []
    for section, keep in [("all", np.ones(len(rows), dtype=bool)), ("recent", np.array([d >= RECENT for d in dates])),
                          ("early", np.array([end < RECENT for end in ends]))]:
        bound = None
        independent = 0
        for j in np.flatnonzero(keep):
            if bound is None or dates[j] >= bound:
                bound = ends[j]
                independent += 1
        mse = {k: float(v[keep].mean()) for k, v in losses.items()}
        gains = {a + "-" + b: 1 - mse[a] / mse[b] for a, b in PAIRINGS}
        summary[section] = dict(n=int(keep.sum()), independent=independent, mse=mse, gains=gains)
    assert summary["all"]["independent"] == sum(r["separate"] for r in rows)
    for model, control in PAIRINGS:
        delta = losses[control] - losses[model]
        for length in (8, 16):
            p = bootstrap(delta, length)
            tests.append(dict(asset=asset, regime=mode, model=model, control=control, L=length,
                              p=p, adjusted=min(1., CORRECTION*p)))
    summary["recent_pass"] = min(summary["recent"]["gains"].values()) > 0
    summary["adjusted_pass"] = max(test["adjusted"] for test in tests) <= .05
    return summary, tests


def run():
    times, dates, market = data()
    meetings = list(events())
    rows, summaries, tests = [], [], []
    for asset, series in market.items():
        for mode in ("slow", "fast"):
            cases = list(windows(meetings, times, dates, series, mode))
            scored = list(predict(cases, asset, mode))
            rows.extend(scored)
            summary, result = audit_group(scored, asset, mode)
            summary["eligible"] = len(cases)
            summaries.append(summary)
            tests.extend(result)
    outcomes = {asset: ("HISTORICAL_LIMITED" if all(s["recent_pass"] and s["adjusted_pass"]
                for s in summaries if s["asset"] == asset) else "REJECTED") for asset in market}
    return rows, dict(scheduled=len(meetings), xnys_sessions=len(dates), n=len(rows), summaries=summaries,
                      tests=tests, outcomes=outcomes, correction=CORRECTION, minimum_adjusted=CORRECTION/500000)


if __name__ == "__main__":
    rows, audit = run()
    folder = ROOT / "r981"
    folder.mkdir(exist_ok=True)
    with (folder / "independent.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (folder / "independent.json").write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(audit["n"], audit["outcomes"])
    for s in audit["summaries"]:
        print(s["asset"], s["regime"], s["all"], s["recent"])
    print(min(audit["tests"], key=lambda item: item["p"]))
