"""VIX-OFFSET 1.0. Independent three-source reconstruction at 1a18de711865d98116cdb9af16235b9ece62640f."""
import csv
import hashlib
import json
import math
from bisect import bisect_left, bisect_right
from datetime import date, datetime, timedelta
from io import BytesIO
from itertools import product
from pathlib import Path
from zipfile import ZipFile

import numpy as np


ROOT = Path(__file__).resolve().parent
ASOF = date(2026, 12, 16)
DELAY = timedelta(days=94)
CONTROLS = ("raw", "price", "hold", "U")


def source(name, digest):
    blob = (ROOT / name).read_bytes()
    if name.endswith("events.csv"):
        blob = blob.replace(b"\r\n", b"\n")
    if hashlib.sha256(blob).hexdigest() != digest:
        raise ValueError(name)
    return blob


def inputs():
    raw = source("r1243/events.csv", "96cb1a03de6e1b2263c83aeb5dee152366a3af0be38cc7a3510d01c5bb6ee089")
    events = [date.fromisoformat(r["day"]) for r in csv.DictReader(raw.decode().splitlines()) if r["valid_input"] == "True"]
    raw = source(".local/VIX.csv", "78d57dbee431ece410b33312b85854152107f072e2ccf743a3a12abe3112eb06")
    vix = {}
    for r in csv.DictReader(raw.decode().splitlines()):
        d = datetime.strptime(r["DATE"], "%m/%d/%Y").date()
        value = float(r["CLOSE"])
        assert d not in vix and value > 0 and math.isfinite(value)
        vix[d] = math.log(value / math.sqrt(252))
    raw = source(".local/spf426/daily498.zip", "22ddbe90cb8a14084074524f6c5c2b7d64f79ae31c7575143cefc0e68e0199fa")
    with ZipFile(BytesIO(raw)) as archive:
        member, = archive.namelist()
        lines = archive.read(member).decode("latin1").splitlines()
    pos = next(i for i, line in enumerate(lines) if line.startswith(",Mkt-RF,"))
    cols = lines[pos].split(",")
    market = {}
    for fields in csv.reader(lines[pos+1:]):
        if not fields or not fields[0].isdigit():
            break
        if fields[0] < "20000101":
            continue
        d = datetime.strptime(fields[0], "%Y%m%d").date()
        excess, bill = [float(fields[cols.index(k)]) for k in ("Mkt-RF", "RF")]
        assert d not in market and min(excess, bill) > -99.99
        market[d] = 100 * math.log1p((excess + bill)/100)
    assert events == sorted(set(events))
    assert list(market) == sorted(market) and list(vix) == sorted(vix)
    return events, vix, market


def rms(v):
    return math.sqrt(float(np.mean(v*v)))


def windows(events, vix, market, h, mode, regime, sample, vintage):
    dates = list(market)
    vols = list(vix)
    returns = np.array(list(market.values()))
    for day in events:
        i = bisect_right(dates, day) + int(mode == "delay")
        if i >= len(dates):
            continue
        if h == 21:
            j = i + 21
            if j >= len(dates):
                continue
            cutoff = dates[j]
        else:
            cutoff = dates[i] + timedelta(days=30)
            if cutoff > dates[-1]:
                continue
            j = bisect_right(dates, cutoff) - 1
        mature = cutoff + DELAY
        if mature >= ASOF:
            continue
        if sample == "clean" and day.year <= 2021 and mature.year >= 2020:
            continue
        k = bisect_left(dates, day) if regime == "fast" else bisect_right(dates, day-timedelta(days=93))
        assert 63 <= k <= i < j and dates[k-1] < day < dates[i]
        if vintage == "close":
            idx = bisect_right(vols, day) - 1
        else:
            idx = bisect_left(vols, day) - 1 - (2 if vintage == "buffer" else 0)
        assert vols[idx] <= day and (vintage == "close" or vols[idx] < day)
        short = returns[k-21:k]
        long = returns[k-63:k]
        y = math.log(rms(returns[i+1:j+1]))
        features = [short.sum(), rms(short), long.sum(), rms(long)]
        yield dict(day=day, origin=dates[i], end=dates[j], cutoff=cutoff, mature=mature, truth=y, raw=vix[vols[idx]],
                   hold=math.log(features[1]), x=features, vix_day=vols[idx], price_day=dates[k-1])


def score(w, h, mode, regime, sample, vintage):
    y = np.array([r["truth"] for r in w])
    raw = np.array([r["raw"] for r in w])
    x = np.array([r["x"] for r in w])
    maturity = [r["mature"] for r in w]
    assert maturity == sorted(maturity)
    for i, row in enumerate(w):
        n = bisect_left(maturity, row["origin"])
        if n < 60:
            continue
        assert maturity[n-1] < row["origin"] <= maturity[n] <= row["mature"]
        mu = x[:n].mean(axis=0)
        sd = x[:n].std(axis=0)
        sd[sd < 1e-12] = 1.
        z = (x[:n]-mu)/sd
        u = y[:n].mean()
        a = np.vstack([z, 2*np.eye(4)])
        coef = np.linalg.lstsq(a, np.r_[y[:n]-u, np.zeros(4)], rcond=None)[0]
        price = u + ((x[i]-mu)/sd) @ coef
        model = np.column_stack([np.ones(n), raw[:n]])
        intercept, slope = np.linalg.lstsq(model, y[:n], rcond=None)[0]
        ols = intercept + slope*raw[i]
        bias = raw[i] + np.mean(y[:n] - raw[:n])
        yield dict(h=h, mode=mode, regime=regime, sample=sample, vintage=vintage, origin=str(row["origin"]),
                   end=str(row["end"]), mature=str(row["mature"]), last=str(maturity[n-1]), n_train=n,
                   truth=row["truth"], raw=row["raw"], bias=float(bias), U=float(u), hold=row["hold"],
                   price=float(price), ols=float(ols), day=str(row["day"]), cutoff=str(row["cutoff"]),
                   vix_day=str(row["vix_day"]), price_day=str(row["price_day"]))


def bootstrap(delta, length):
    n = len(delta)
    blocks = math.ceil(n/length)
    tail = n - (blocks-1)*length
    wrapped = np.r_[delta, delta[:length]]
    def sums(width):
        return np.array([math.fsum(wrapped[j:j+width]) for j in range(n)])
    full, part = sums(length), sums(tail)
    threshold = 2 * math.fsum(delta)
    rng = np.random.default_rng(20261216)
    count = 0
    for first in range(0, 499999, 5000):
        starts = rng.integers(n, size=(min(5000,499999-first), blocks))
        total = full[starts[:,:-1]].sum(axis=1) + part[starts[:,-1]]
        assert np.min(np.abs(total-threshold)) > 1e-11
        count += int(np.sum(total >= threshold))
    return (count + 1)/500000


def audit(rows):
    info = {k: rows[0][k] for k in ("h", "mode", "regime", "sample", "vintage")}
    main = (info["mode"], info["regime"], info["sample"], info["vintage"]) == ("base", "fast", "all", "prior")
    errors = {k: np.abs([r["truth"]-r[k] for r in rows]) for k in (*CONTROLS, "ols", "bias")}
    mse = {k: float(np.mean(v**2)) for k, v in errors.items()}
    mae = {k: float(np.mean(v)) for k, v in errors.items()}
    criteria = {}
    tests = []
    first_year = np.array([int(r["day"][:4]) for r in rows])
    last_year = np.array([int(r["mature"][:4]) for r in rows])
    kept = []
    for j, r in enumerate(rows):
        if not kept or rows[kept[-1]]["end"] <= r["origin"]:
            kept.append(j)
    for k in CONTROLS:
        skill = 1 - mse["bias"]/mse[k]
        mae_gain = 1 - mae["bias"]/mae[k]
        check = dict(skill=skill, mae_gain=mae_gain)
        ok = skill >= .01 and mae_gain > 0
        if main:
            loss = errors[k]**2
            delta = loss - errors["bias"]**2
            def gain(mask):
                return float(delta[mask].sum()/loss[mask].sum())
            _, a, b = max((delta[i]+delta[j],i,j) for j in range(len(rows)) for i in range(j)
                          if rows[i]["end"] <= rows[j]["origin"])
            more = dict(omit_two=gain(~np.isin(np.arange(len(rows)), (a,b))),
                        omit_year_min=min(gain((first_year > y) | (last_year < y))
                                          for y in range(first_year[0], last_year[-1]+1)),
                        omit_2020_21=gain((first_year>2021) | (last_year<2020)),
                        independent=gain(kept), since_2019=gain(first_year>=2019))
            check.update(more)
            ok = ok and min(more.values()) > 0
            for length in (3,6):
                p = bootstrap(delta, length)
                adj = min(1., p * 576)
                tests.append(dict(h=info["h"], control=k, L=length, p=p, adjusted=adj))
                ok = ok and adj <= .05
        criteria[k] = dict(**check, passed=ok)
    ols_pass = mse["bias"] <= mse["ols"] and mae["bias"] <= mae["ols"]
    passed = all(r["passed"] for r in criteria.values()) and (not main or ols_pass)
    summary = dict(**info, n=len(rows), independent=len(kept), main=main, mse=mse, mae=mae,
                   versus_ols=dict(skill=1-mse["bias"]/mse["ols"], mae_gain=1-mae["bias"]/mae["ols"], passed=ols_pass),
                   criteria=criteria, passed=passed)
    return summary, tests


def run():
    raw = inputs()
    output, summaries, tests = [], [], []
    for case in product((21,30), ("base","delay"), ("fast","slow"), ("all","clean"), ("prior","buffer","close")):
        w = list(windows(*raw, *case))
        rows = list(score(w, *case))
        summary, test = audit(rows)
        output.extend(rows)
        summaries.append(summary)
        tests.extend(test)
    assert len(summaries) == 48 and len(tests) == 16
    outcomes = {h: "HISTORICAL_LIMITED" if all(s["passed"] for s in summaries if s["h"] == h)
                else "REJECTED" for h in (21,30)}
    return output, dict(n=len(output), valid_events=len(raw[0]), summaries=summaries, tests=tests, outcomes=outcomes)


if __name__ == "__main__":
    rows, report = run()
    folder = ROOT / "r1260"
    folder.mkdir(exist_ok=True)
    with (folder / "independent.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (folder / "independent.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(len(rows),report["outcomes"])
    print([s for s in report["summaries"] if s["main"]])
    print(report["tests"])
