"""POST-RELEASE 1.1 independent historical audit at aaf0f94e0595b8dde3b63253c6235a6d6071de6c."""
import csv
import json
import math
from bisect import bisect_right
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import exchange_calendars as xc
import numpy as np

from review431 import ROOT, RAW, bootstrap, estimate
from review478 import manifest, checked


UTC = timezone.utc
NEW_YORK = ZoneInfo("America/New_York")
DATES = ("2016-10-01", "2026-10-21")
TICKERS = ("SOXX", "SPY", "GLD", "HYG")


def events():
    cpi = manifest("r853/times.csv", "62d7bff1c05e7fc04ee4ba677a7bf9c82e4d79def10ccae699d0df4a7c7faccd")
    mbos = manifest("r776/first.csv", "c1d5e89790d0287aa2cf0b34c917791138632a33756686373ce5f9d00fdcfcb4")
    releases = {"US_CPI": [], "MBOS": []}
    for row in csv.DictReader(cpi.splitlines()):
        release = datetime.fromisoformat(row["release"]).astimezone(UTC)
        local = release.astimezone(NEW_YORK)
        assert row["matched"] == "True" and row["late_date"] < row["day"] == str(local.date())
        assert local.time() == time(8, 30)
        signals = [float(row[k]) for k in ("headline", "core")]
        releases["US_CPI"].append((row["t"], release, signals))
    for row in csv.DictReader(mbos.splitlines()):
        period = row["t"]
        if period < "2016-10":
            continue
        assert row["status"] == "OK" and row["release"].startswith(period)
        day = date.fromisoformat(row["release"])
        if period >= "2026-03":
            local = datetime.combine(day + timedelta(days=1), time.min, NEW_YORK)
        else:
            local = datetime.combine(day, time(8, 30), NEW_YORK)
        current = float(row["NOC"])
        signals = [current, round(current - float(row["NOold"]), 10)]
        releases["MBOS"].append((period, local.astimezone(UTC), signals))
    for values in releases.values():
        assert all(a[0] < b[0] and a[1] < b[1] for a, b in zip(values, values[1:]))
    return releases


def prices():
    root = Path("H:/Quant/data/local/data_center")
    snap = json.loads(manifest("snapshot.json", "4caf06833aa3fad851f024bd0fdaef1ee9934552aaeaea40aadf3950cd6d3706"))
    index = json.loads(checked((root / "normalized/manifest.json").read_bytes(), snap["manifest_sha256"]))
    files = [str(root / f) for f in index["files"]["bars"]]
    with duckdb.connect(":memory:") as db:
        bars = db.execute("""
            SELECT symbol,session,open,high,low,close,volume,quality,close_time,available_at
            FROM read_parquet(?) WHERE source='alpaca' AND market='us_equity'
              AND interval='1d' AND adjustment='split' AND symbol IN ('SOXX','SPY','HYG','GLD')
        """, [files]).fetchall()
    calendar = xc.get_calendar("XNYS").schedule.loc[DATES[0]:DATES[1]]
    times = [ts.to_pydatetime().astimezone(UTC) for ts in calendar["close"]]
    locations = {str(t.date()): i for i, t in enumerate(times)}
    records = defaultdict(set)
    available = []
    for asset, session, op, hi, lo, px, volume, quality, close, saved in bars:
        i = locations[session]
        assert times[i] == datetime.fromtimestamp(close / 1000, UTC)
        available.append(saved)
        records[asset, i].add((op, hi, lo, px, volume, quality))
    log_price, metadata = {}, {}
    for asset in TICKERS:
        log_price[asset] = np.full(len(times), np.nan)
        conflicts, invalid = [], []
        for i, ts in enumerate(times):
            candidates = records.get((asset, i))
            if not candidates:
                continue
            if len(candidates) > 1:
                conflicts.append(str(ts.date()))
                continue
            op, hi, lo, close, volume, quality = next(iter(candidates))
            if (quality != "PASS" or not np.isfinite([op, hi, lo, close, volume]).all()
                    or not (0 < lo <= min(op, close) <= max(op, close) <= hi and volume >= 0)):
                invalid.append(str(ts.date()))
                continue
            log_price[asset][i] = math.log(close)
        valid = np.flatnonzero(np.isfinite(log_price[asset]))
        first, last = valid[0], valid[-1]
        metadata[asset] = dict(first=str(times[first].date()), last=str(times[last].date()),
                               valid=len(valid), conflicts=conflicts, invalid=invalid,
                               missing_within=int(last-first+1-len(valid)-len(conflicts)-len(invalid)))
    metadata["available_at_utc_range"] = [str(datetime.fromtimestamp(v/1000, UTC)) for v in (min(available), max(available))]
    return times, log_price, metadata


def observations(releases, times, prices, asset, h, measure):
    legs = ["SOXX", "SPY"] if asset == "SOXX_SPY" else [asset]
    series = [prices[k] for k in legs]
    for period, public, signals in releases:
        i = bisect_right(times, public)
        j = i + h
        if i < 64 or j >= len(times):
            continue
        if any(not np.isfinite(p[i-64:j+1]).all() for p in series):
            continue
        assert times[i-1] <= public < times[i]

        def ret(a, b):
            change = series[0][b] - series[0][a]
            if len(series) == 2:
                change -= series[1][b] - series[1][a]
            return 100 * change

        def rms(a, b):
            return math.sqrt(sum(ret(k-1, k)**2 for k in range(a+1, b+1)) / (b-a))

        recent = rms(i-22, i-1)
        features = [ret(i-22, i-1), recent, ret(i-6, i-1), ret(i-64, i-1),
                    ret(i-1, i), rms(i-6, i-1), *signals]
        if measure == "risk":
            truth, hold = math.log(rms(i, j)), math.log(recent)
        elif measure == "direction":
            truth, hold = int(ret(i, j) > 0), .5
        else:
            truth, hold = ret(i, j), 0.
        mature = datetime.combine(times[j].date() + timedelta(days=3), time.min, UTC)
        yield period, times[i], times[j], mature, truth, hold, features


def forecasts(data, event, asset, h, measure):
    labels = np.array([r[4] for r in data])
    x = np.array([r[6] for r in data])
    ends = [r[3] for r in data]
    assert all(a < b for a, b in zip(ends, ends[1:]))
    separate_end = None
    binary = measure == "direction"
    indices = dict(S=[0, 1], C=list(range(6)), Sx=[0, 1, 6, 7], Cx=list(range(8)))
    for i, (period, origin, end, mature, truth, hold, _) in enumerate(data):
        n = sum(t < origin for t in ends)
        y = labels[:n]
        if n < 30 or (binary and min(y.sum(), n - y.sum()) < 3):
            continue
        assert ends[n-1] < origin <= ends[n] and origin < end < mature
        separate = separate_end is None or origin >= separate_end
        if separate:
            separate_end = end
        row = dict(event=event, asset=asset, h=h, measure=measure, period=period,
                   origin=str(origin), end=str(end), mature=str(mature), last=str(ends[n-1]),
                   n_train=n, truth=truth, U=float(y.mean()), hold=hold)
        for model, cols in indices.items():
            row[model] = estimate(x[:n, cols], y, x[i, cols], binary)
        yield dict(**row, separate=separate)


def summarize(rows):
    truth = np.array([r["truth"] for r in rows])
    pred = {k: np.array([r[k] for r in rows]) for k in ("S", "C", "Sx", "Cx", "U", "hold")}
    losses = {k: (v - truth)**2 for k, v in pred.items()}
    mse = {k: float(v.mean()) for k, v in losses.items()}
    summary = {k: rows[0][k] for k in ("event", "asset", "h", "measure")}
    summary.update(n=len(rows), independent=sum(r["separate"] for r in rows), **mse,
                   S_gain=1 - mse["Sx"]/mse["S"], C_gain=1 - mse["Cx"]/mse["C"])
    if summary["measure"] == "direction":
        summary["Cx_accuracy"] = float(np.mean((pred["Cx"] >= 0.5) == truth))
        summary["Cx_ties"] = int((pred["Cx"] == 0.5).sum())
    tests = {}
    if summary["asset"] in ("GLD", "HYG"):
        for model in ("Sx", "Cx"):
            for base in (model[0], "U", "hold"):
                delta = losses[base] - losses[model]
                p3, p6 = (bootstrap(delta, k) for k in (3, 6))
                key = f"{summary['asset']}-{model}-{base}"
                tests[key] = dict(p3=p3, p6=p6, adj3=min(1., 47520*p3), adj6=min(1., 47520*p6))
    return summary, tests


def run():
    releases = events()
    times, series, integrity = prices()
    cases = [("US_CPI", "SOXX_SPY", h, measure) for h in (1, 5, 21, 63, 126, 252)
             for measure in ("return", "direction")]
    cases += [("US_CPI", "GLD", 63, "direction"), ("MBOS", "HYG", 5, "risk")]
    all_rows, summaries, tests = [], [], {}
    for event, asset, h, measure in cases:
        data = list(observations(releases[event], times, series, asset, h, measure))
        rows = list(forecasts(data, event, asset, h, measure))
        summary, comparisons = summarize(rows)
        all_rows.extend(rows)
        summaries.append(summary)
        tests.update(comparisons)
    return all_rows, dict(summaries=summaries, tests=tests, integrity=integrity,
                          releases={k: len(v) for k, v in releases.items()}, minimum_raw_p=1/20000,
                          minimum_before_cap=47520/20000, minimum_adjusted_p=min(1.,47520/20000))


if __name__ == "__main__":
    rows, audit = run()
    with (RAW / "review961.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    folder = ROOT / "r961"
    folder.mkdir(exist_ok=True)
    (folder / "independent.json").write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(len(rows), audit["integrity"])
    for r in audit["summaries"]:
        print(r["asset"], r["h"], r["measure"], r["n"], r["independent"], r["S_gain"], r["C_gain"], r.get("Cx_accuracy"), r.get("Cx_ties"))
    print(audit["tests"])
