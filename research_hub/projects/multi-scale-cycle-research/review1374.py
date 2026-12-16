"""PRE-RELEASE-CREDIT 1.1. Independent pre-announcement clock and price reconstruction."""
import csv
import hashlib
import json
import math
import sys
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import exchange_calendars as xc
import numpy as np
import pandas as pd

from review1361 import weekly, states


ROOT = Path(__file__).resolve().parent
UTC = timezone.utc
NY = ZoneInfo("America/New_York")
CUTOFF = datetime(2026,12,16,tzinfo=ZoneInfo("Asia/Shanghai")).astimezone(UTC)
PAIRS = (("Sx","S"), ("Cx","C"), ("Sx","U"), ("Cx","U"), ("Sx","hold"), ("Cx","hold"))


def announcements():
    data = (ROOT/"r949/events.csv").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == "3b60d2d7bdf2aa5cf98354a68957b91eb915158fe240f430e5d6340e8b86c6f5"
    for r in csv.DictReader(data.decode().splitlines()):
        if r["event"] == "US_CPI" and r["chosen"] == "True":
            first = datetime.fromisoformat(r["first"]).astimezone(UTC)
            assert r["timing"] == "timestamp" and first.astimezone(NY).time() == time(8,30)
            yield r["period"], first, float(r["v1"]), float(r["v2"])


def prices():
    # Rebuild the permitted R423 price input without invoking its output writer.
    center = Path(sys.executable).resolve().parents[2]
    snapshot = json.loads((ROOT/"snapshot.json").read_bytes())
    manifest = (center / "normalized/manifest.json").read_bytes()
    assert hashlib.sha256(manifest).hexdigest() == snapshot["manifest_sha256"]
    paths = [str(center / f) for f in json.loads(manifest)["files"]["bars"]]
    with duckdb.connect(":memory:") as db:
        records = db.execute("""
            SELECT symbol,session,open,high,low,close,volume,quality,close_time FROM read_parquet(?)
            WHERE interval='1d' AND ((source='alpaca' AND market='us_equity' AND adjustment='split'
            AND symbol IN ('SOXX','SPY')) OR (source='binance' AND market='spot' AND adjustment='raw'
            AND symbol='BTCUSDT'))
        """, [paths]).fetchall()
    groups = defaultdict(set)
    for symbol, session, *fields in records:
        groups[symbol,date.fromisoformat(session)].add(tuple(fields))
    stock = xc.get_calendar("XNYS").schedule.loc["2016-10-01":"2026-10-21"]
    stock_times = [d.to_pydatetime().astimezone(UTC) for d in stock["close"]]
    crypto_days = pd.date_range("2016-10-01","2026-10-21")
    crypto_times = [datetime.combine(d.date(), time(23,59,59,999000), UTC) for d in crypto_days]
    digests = {"SPY":"b83f57c513d417db928497b13160299ac60d27fb0cd6da888408e52f08f0dda0",
               "SOXX":"4c6b45f0efa3673a7a3ba356f8f6cbad8ac87ed2ffcaf12220635851843590fd",
               "BTCUSDT":"0227dbbe1dc85d5646e4479e318b291c685bfcd1940576465118cb02ffcfaf7a"}
    log = {}
    for symbol in digests:
        times = crypto_times if symbol=="BTCUSDT" else stock_times
        px = np.full(len(times), np.nan)
        for i, ts in enumerate(times):
            vals = groups[symbol, ts.date()]
            if len(vals) != 1:
                continue
            op, hi, lo, close, volume, quality, cutoff = next(iter(vals))
            if (quality!="PASS" or not np.isfinite([op,hi,lo,close,volume]).all()
                    or not (0 < lo <= min(op,close) <= max(op,close) <= hi and volume >= 0)):
                continue
            assert datetime.fromtimestamp(cutoff/1000, UTC) == ts
            px[i] = close
        # R423 serialized a date-indexed Series named close with a blank index name.
        ser = pd.Series(px, index=pd.DatetimeIndex([d.date() for d in times]), name="close")
        digest = hashlib.sha256(ser.to_csv(lineterminator="\n").encode()).hexdigest()
        assert digest == digests[symbol], (symbol, digest)
        log[symbol] = np.log(px)
    return {"SOXX_SPY": (stock_times, 100*(log["SOXX"]-log["SPY"])),
            "BTC_spot": (crypto_times, 100*log["BTCUSDT"])}


def rms(v):
    return math.sqrt(float(v@v)/len(v))


def observations(events, history, times, p, h, scenario, risk_label):
    calendar = sorted(history)
    for period, first, v1, v2 in events:
        t = first.astimezone(NY).date()
        before = t - timedelta(days=7 if scenario=="lag" else 0)
        eligible = bisect_left(calendar, before)
        if not eligible:
            continue
        version = calendar[eligible-1]
        assert version < before
        phase, _, since, c13, credit, _, risk, r13 = history[version]
        i = bisect_right(times, first)
        entry = i + int(scenario=="late")
        end = entry+h
        if i < 64 or end >= len(times) or not np.isfinite(p[i-64:end+1]).all():
            continue
        assert times[i-1] <= first < times[i]
        mature = datetime.combine(times[end].date(), time.min, UTC)+timedelta(days=3)
        if mature >= CUTOFF:
            continue
        # Delay affects the response interval only. All predictors still finish at the initial close.
        risk21 = rms(np.diff(p[i-22:i]))
        risk5 = rms(np.diff(p[i-6:i]))
        x = [p[i-1]-p[i-22], risk21, v1, v2, phase, p[i-1]-p[i-6], p[i-1]-p[i-64],
             risk5, p[i]-p[i-1], credit, risk, c13, r13, v1*phase]
        if risk_label:
            truth = math.log(rms(np.diff(p[entry:end+1])))
            hold = math.log(risk21)
        else:
            truth = p[end] - p[entry]
            hold = 0.
        yield dict(period=period, version=version, phase=phase, origin=times[entry], end=times[end],
                   mature=mature, truth=truth, hold=hold, x=x, since=since)


def predict(asset, scenario, data):
    y = np.array([r["truth"] for r in data])
    x = np.array([r["x"] for r in data])
    maturity = [r["mature"] for r in data]
    assert maturity == sorted(maturity)
    designs = dict(S=list(range(5)), C=list(range(13)), Sx=[*range(5),13], Cx=list(range(14)))
    for i, r in enumerate(data):
        n = bisect_left(maturity, r["origin"])
        if n < 30:
            continue
        assert maturity[n-1] < r["origin"] <= maturity[n]
        row = dict(asset=asset, scenario=scenario, period=r["period"], version=str(r["version"]), phase=r["phase"],
                   origin=str(r["origin"]), end=str(r["end"]), mature=str(r["mature"]), last=str(maturity[n-1]),
                   n_train=n, truth=r["truth"], hold=r["hold"], U=float(y[:n].mean()))
        for k, idx in designs.items():
            train = x[:n,idx]
            center, sd = train.mean(axis=0), train.std(axis=0)
            sd[sd < 1e-12] = 1
            z = (train-center)/sd
            design = np.vstack([z, 2*np.eye(len(idx))])
            target = np.r_[y[:n]-row["U"], np.zeros(len(idx))]
            beta = np.linalg.lstsq(design, target, rcond=None)[0]
            row[k] = float(row["U"]+(x[i,idx]-center)/sd @ beta)
        yield row


def bootstrap(delta, length):
    n = len(delta)
    rng = np.random.default_rng(20261216)
    count = 0
    for first in range(0,99999,2500):
        batch = min(2500,99999-first)
        starts = rng.integers(n, size=(batch, math.ceil(n/length)))
        idx = (starts[:,:,None]+np.arange(length)) % n
        sample = delta[idx.reshape(batch,-1)[:,:n]]
        count += int(np.count_nonzero(sample.mean(axis=1) >= 2*delta.mean()))
    return (count+1)/100000


def evaluate(rows, cases):
    asset, scenario = rows[0]["asset"], rows[0]["scenario"]
    archive = {r["period"]:r for r in cases}
    grouped = Counter((r["phase"], int(np.sign(archive[r["period"]]["x"][2]))) for r in rows)
    spells = [(r["phase"],archive[r["period"]]["since"]) for r in rows]
    phases = Counter(side for side, since in set(spells))
    distinct = []
    for i,r in enumerate(rows):
        if not distinct or rows[distinct[-1]]["end"] <= r["origin"]:
            distinct.append(i)
    print(asset, scenario, "n",len(rows),"independent",len(distinct),"combinations",grouped,"runs",phases)
    for model,ref in PAIRS:
        a, b = (np.abs([r[key]-r["truth"] for r in rows]) for key in (model,ref))
        delta = b**2 - a**2
        def gain(idx):
            return float(delta[idx].sum() / np.sum(b[idx]**2))
        if scenario=="main":
            worst = min(gain(np.array([v != span for v in spells])) for span in set(spells))
            print(model,ref,"MSE and MAE gain",gain(slice(None)),1-a.sum()/b.sum(),
                  "separate",gain(distinct),"least after phase removal",worst)
            for length in (3,12):
                p = bootstrap(delta, length)
                yield dict(asset=asset, model=model, ref=ref, block=length, n=len(rows), p=p)
        elif ref in ("S","C"):
            print(model,ref,"MSE gain",gain(slice(None)))


def save(name, rows):
    folder = ROOT / "r1374"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w", encoding="utf8", newline="") as stream:
        out = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


if __name__ == "__main__":
    events = list(announcements())
    history, _ = states(*weekly())
    output, tests = [], []
    for asset, (calendar, prices_log) in prices().items():
        risk_label = asset == "SOXX_SPY"
        for scenario in ("main", "late", "lag"):
            data = list(observations(events, history, calendar, prices_log, 63 if risk_label else 365, scenario, risk_label))
            rows = list(predict(asset, scenario, data))
            tests.extend(evaluate(rows, data))
            output.extend(rows)
    print("Total",len(output),len(tests),"minimum p",min(r["p"] for r in tests),
          "passed after adjustment",sum(r["p"]*3696<=.05 for r in tests))
    save("independent.csv", output)
    save("independent_tests.csv", tests)
