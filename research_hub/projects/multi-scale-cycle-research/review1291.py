"""PRICE-FIRST-WATCH 1.1. Independent replay from the frozen upstream releases and raw vintages."""
import csv
import hashlib
import json
import math
from calendar import monthrange
from datetime import date, timedelta
from io import BytesIO
from itertools import product
from pathlib import Path
from statistics import fmean, median

import numpy as np
import openpyxl

ROOT = Path(__file__).resolve().parent
STAGES = ("release", "week", "month", "eve")
SERIES = {"P": "CPI Inflation", "K": "Core CPI Inflation"}
CONTROLS = ("S", "C", "U", "frequency", "H", "half")


def checked(name, sha):
    blob = (ROOT / name).read_bytes()
    if name.endswith(".csv"):
        blob = blob.replace(b"\r\n", b"\n")
    if hashlib.sha256(blob).hexdigest() != sha:
        raise ValueError(name)
    return blob


def number(ym):
    year, month = map(int, ym.replace(":", "-").split("-"))
    assert 1 <= month <= 12
    return year * 12 + month - 1


def stamp(t):
    return f"{t//12:04d}-{t%12+1:02d}"


def clocks():
    raw = checked("r1091/origins.csv", "217af653783d9aa7c82dac6aed3b49b1ed1a6077a9ea13bd5a906ec55e1c964e")
    prior = {}
    for r in csv.DictReader(raw.decode().splitlines()):
        if r["axis"] in SERIES:
            key = (r["axis"], number(r["period"]) + 1)
            assert key not in prior
            prior[key] = (date.fromisoformat(r["origin"]), int(r["phase"]), r["watch"] == "True", float(r["cut"]))
    raw = checked("r846/clock.csv", "e9f12f07aba341fac64a7cfcdd53083c5c8edbba561ad57c744e49e0bb0c561d")
    issued = {number(r["t"]): date.fromisoformat(r["day"]) for r in csv.DictReader(raw.decode().splitlines())
              if r["matched"] == "True"}
    return prior, issued


def cleveland():
    # Federal Reserve Bank of Cleveland, Inflation Nowcasting, CC BY 4.0. Use estimated series only.
    digest = json.loads((ROOT / "r367/input.json").read_bytes())["sha256"]
    charts = json.loads(checked(".local/month367.json", digest))
    history = {}
    for chart in charts:
        t = number(chart["chart"]["subcaption"])
        y, m = t // 12, 1 + t % 12
        for axis, label in SERIES.items():
            dataset, = (v for v in chart["dataset"] if v["seriesname"] == label)
            points = {}
            for record in dataset["data"]:
                if record["value"] == "":
                    continue
                month, day = map(int, record["tooltext"].split("{br}")[1].split("/"))
                yr = y + (m - month > 6) - (month - m > 6)
                dt = date(yr, month, day)
                value = 100 * math.log1p(float(record["value"]) / 100)
                if points.setdefault(dt, value) != value:
                    raise ValueError((axis, t, dt))
            assert (axis, t) not in history
            history[axis, t] = points
    return history


def index_levels(axis):
    name, digest = {
        "P": ("pcpi", "fb53489950fd362a4f23174d3ccd338c29552cf31f978608ed81997656032f79"),
        "K": ("pcpix", "ed01de0c69b991f09dcb1d4d6317663c8163e3a69e08533c91b0a1acbac9c9a7"),
    }[axis]
    raw = checked(".local/spf426/" + name + "MvMd.xlsx", digest)
    book = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True)
    try:
        header, *rows = book[name].values
    finally:
        book.close()
    data = {}
    for m, row in enumerate(rows, number("1947-01")):
        assert number(row[0]) == m
        data[m] = row
    matrix = {}
    for col, code in enumerate(header[1:], 1):
        v = number("1998-11") + col - 1
        assert code == f"{name.upper()}{v//12%100:02d}M{v%12+1}"
        matrix[v] = {t: 100 * math.log(data[t][col]) for t in range(v-7, v)
                     if isinstance(data[t][col], (int, float)) and data[t][col] > 0}
    return matrix


def monthly(axis, prior, issued, matrix):
    # Evaluate only t's first release using B. Every threshold and lagged rate is frozen before that release.
    rates = {v-1: price[v-1] - price[v-2] for v, price in matrix.items() if v-1 in price and v-2 in price}
    output = []
    for t in sorted(issued):
        if (axis, t) not in prior:
            continue
        release, phase, watch, reference = prior[axis, t]
        assert phase in (-1, 1) and release < issued[t]
        if t-1 in issued:
            assert release == issued[t-1]
        a, b = matrix[t], matrix[t+1]
        cut = 2*a[t-3] - a[t-6] - a[t-1]
        assert abs(cut - reference) < 1e-9, (axis, stamp(t), cut, reference)
        actual = b[t] - 2*b[t-3] + b[t-6]
        truth = int(actual * phase < 0)
        last = [rates[s] for s in sorted(rates) if s < t][-60:]
        assert len(last) == 60 and last[-1] == rates[t-1]
        frequency = sum((r-cut)*phase < 0 for r in last)/60
        x = [phase, cut, frequency, fmean(last[-3:]), fmean(last[-12:])]
        year, mo = t//12, t%12+1
        origins = dict(release=release, week=release+timedelta(days=7),
                       month=date(year, mo, monthrange(year, mo)[1]), eve=issued[t]-timedelta(days=1))
        output.append(dict(t=t, origins=origins, issued=issued[t], watch=watch, x=x, med=median(last[-12:]),
                           truth=truth, monthly=rates[t]))
    return output


def ridge(x, y, test):
    mu, sd = x.mean(axis=0), x.std(axis=0)
    sd[sd < 1e-12] = 1
    z = (x-mu)/sd
    p = x.shape[1]
    a = np.vstack([z, 2 * np.eye(p)])
    b = np.r_[y-y.mean(), np.zeros(p)]
    beta = np.linalg.lstsq(a, b, rcond=None)[0]
    return float(np.clip(y.mean() + ((test-mu)/sd) @ beta, 0, 1))


def forecast(axis, stage, delay, records, points):
    history = []
    for row in records:
        t = row["t"]
        origin = row["origins"][stage]
        latest = origin - timedelta(days=delay)
        estimates = points[axis, t]
        point = max((d for d in estimates if latest - timedelta(days=6) <= d <= latest), default=None)
        if point is None or origin >= row["issued"]:
            continue
        estimate = estimates[point]
        tr = [item for item in history if item["issued"] < origin]
        same = [r for r in tr if not r["watch"]]
        if not row["watch"] and len(same) >= 36:
            x = np.array([r["x"] for r in same], dtype=float)
            y = np.array([r["truth"] for r in same], dtype=float)
            test = np.array(row["x"])
            phase, cut, frequency = row["x"][:3]
            def empirical(key, value):
                return sum((r["monthly"]-r[key]+value-cut)*phase < 0 for r in tr) / len(tr)
            yield dict(axis=axis, stage=stage, delay=delay, month=stamp(t), origin=str(origin),
                       issued=str(row["issued"]), point=str(point), n_train=len(tr), n_model=len(same),
                       y=row["truth"], cut=cut, estimate=estimate, empirical=empirical("estimate", estimate),
                       S=ridge(x[:, :3], y, test[:3]), C=ridge(x, y, test), U=float(y.mean()),
                       frequency=frequency, H=empirical("med", row["med"]))
        history.append(dict(**row, estimate=estimate))


def bootstrap(delta, length):
    rng = np.random.default_rng(20261216)
    n = len(delta)
    width = math.ceil(n/length)
    count = 0
    for offset in range(0, 99999, 2500):
        batch = min(2500, 99999-offset)
        starts = rng.integers(n, size=(batch, width))
        idx = (starts[:, :, None] + np.arange(length)) % n
        sample = delta[idx.reshape(batch, -1)[:, :n]]
        count += int((sample.mean(axis=1) >= 2 * delta.mean()).sum())
    return (1+count) / 100000


def evaluate(rows, common):
    years = np.array([int(r["month"][:4]) for r in rows])
    outcomes = np.array([r["y"] for r in rows])
    support = (len(rows) >= 60 and len(set(years)) >= 8 and min(outcomes.sum(), len(rows)-outcomes.sum()) >= 15)
    both = np.array([r["month"] in common for r in rows])
    loss = np.array([(r["empirical"]-r["y"])**2 for r in rows])
    failed, tests, summary = [], [], {}
    for key in CONTROLS:
        ref = np.array([(r.get(key, 0.5)-r["y"])**2 for r in rows])
        delta = ref - loss
        def gain(mask):
            return float(delta[mask].sum()/ref[mask].sum())
        remove = np.argsort(-delta, kind="stable")[:2]
        total = gain(slice(None))
        recent = gain(years >= 2022)
        drop = gain(~np.isin(np.arange(len(rows)), remove))
        annual = min(gain(years != y) for y in set(years))
        ex = gain((years < 2020) | (years > 2021))
        overlap = gain(both)
        summary[key] = dict(skill=total, recent=recent, drop=drop, annual=annual, ex=ex, common=overlap)
        if recent <= 0:
            failed.append(key + ":recent")
        if key == "H" and (total < .01 or drop <= 0):
            failed.append("H:gain_or_drop")
        if key in ("S", "C") and (total < .01 or min(drop, annual, ex, overlap) <= 0):
            failed.append(key + ":L1")
        if total <= 0:
            failed.append(key + ":loss")
        if rows[0]["delay"] == 0:
            for block in (3, 6):
                p = bootstrap(delta, block)
                if p*192 > .05:
                    failed.append(f"{key}:p{block}")
                tests.append(dict(axis=rows[0]["axis"], stage=rows[0]["stage"], ref=key, block=block, n=len(rows), p=p))
    return dict(support=support, results=summary, failed=failed), tests


def run():
    prior, issued = clocks()
    points = cleveland()
    output, tests, verdicts = [], [], {}
    for axis in SERIES:
        data = monthly(axis, prior, issued, index_levels(axis))
        groups = {(stage, delay): list(forecast(axis, stage, delay, data, points))
                  for stage, delay in product(STAGES, (0, 1))}
        common = set.intersection(*({r["month"] for r in records} for records in groups.values()))
        for stage in STAGES:
            pair = []
            for delay in (0, 1):
                records = groups[stage, delay]
                assert all(r["point"] <= r["origin"] < r["issued"] and r["n_train"] >= r["n_model"] >= 36 for r in records)
                audit, comparisons = evaluate(records, common)
                output.extend(records)
                tests.extend(comparisons)
                pair.append(audit)
            verdicts[axis, stage] = pair
    return output, tests, verdicts


def save(filename, rows):
    folder = ROOT / "r1291"
    folder.mkdir(exist_ok=True)
    with (folder / filename).open("w", encoding="utf8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    rows, tests, verdicts = run()
    assert len(tests) == 96
    save("independent.csv", rows)
    save("independent_tests.csv", tests)
    print("Rows", len(rows), "adjusted tests passed", sum(t["p"] * 192 <= .05 for t in tests))
    for case, pair in verdicts.items():
        status = "REJECTED" if any(x["failed"] for x in pair) else "REVIEW_ONLY"
        if not all(x["support"] for x in pair):
            status = "BLOCKED"
        print(*case, status, "H gain/drop by delay", [(x["results"]["H"]["skill"], x["results"]["H"]["drop"]) for x in pair],
              "recent failures", [item for x in pair for item in x["failed"] if "recent" in item])
