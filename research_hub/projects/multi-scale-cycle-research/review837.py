"""US-RETAIL-FUEL 1.1. Independent history check at c5b240708ee0c237c86dda049ade0d58e17b54bc."""
import csv
import json
import math
from calendar import monthrange
from datetime import date
from statistics import fmean
from urllib.parse import parse_qs, urlparse

import numpy as np

import review478 as md
from review431 import ROOT, RAW, bootstrap, estimate
from review478 import END, month, stamp, manifest
from review491 import load


BEGIN = month(2009, 9)
CANDIDATES = {"Sx": ("S", "U", "hold", "zero", "solo"),
              "Cx": ("C", "U", "hold", "zero", "solo"),
              "solo": ("S", "C", "U", "hold", "zero")}


def fuel():
    registry = manifest("r823/registry.csv", "79a0e2b0f0914e2107ed8579abd5896321bcdec03505ba46bf3336b3ec8277d2")
    result = {}
    rows = list(csv.DictReader(registry.splitlines()))
    assert len(rows) == END - BEGIN + 1
    for t, item in enumerate(rows, BEGIN):
        y, m = map(int, item["month"].split("-"))
        assert t == month(y, m)
        close = date(y, m, monthrange(y, m)[1])
        query = parse_qs(urlparse(item["url"]).query)
        assert query["id"] == ["GASREGW"] and query["vintage_date"] == query["coed"] == [close.isoformat()]
        raw = md.checked((RAW / "gas823" / (stamp(t) + ".csv")).read_bytes(), item["sha256"])
        readings = csv.reader(raw.decode("utf-8-sig").splitlines())
        assert next(readings) == ["observation_date", "GASREGW_" + close.strftime("%Y%m%d")]
        prices = {t - 1: [], t: []}
        last = date.min
        for day, value in readings:
            observed = date.fromisoformat(day)
            assert last < observed <= close and observed.weekday() == 0
            last = observed
            u = month(observed.year, observed.month)
            if u in prices and value not in ("", "."):
                assert float(value) > 0
                prices[u].append(float(value))
        if t in (month(2018, 5), month(2018, 6)) or min(map(len, prices.values())) < 3:
            continue
        result[t] = 100 * math.log(fmean(prices[t]) / fmean(prices[t-1]))
    return result


def inflation():
    registry = json.loads(manifest("r485/inputs.json", "caa011e622e66be02a97c0f6ed80c2fdc571f4acf3a932a6a7b653841383c854"))
    first = load(registry["pcpi"]["first_file"], registry["pcpi"]["first_sha"], "DATA")
    assert first[4][:2] == ("Date", "First")
    targets = {}
    for t, row in enumerate(first[5:], month(1998, 10)):
        assert stamp(t).replace("-", ":") == row[0]
        if row[1] != "#N/A" and BEGIN <= t < END:
            targets[t] = (100 / 12) * math.log1p(row[1] / 100)
    axes = {}
    for key, lag in (("pcpi", 4), ("pcpix", 2)):
        record = registry[key]
        header, *rows = load(record["source"], record["sha256"], key)
        panel = {}
        for j, row in enumerate(rows, month(1947, 1)):
            assert stamp(j).replace("-", ":") == row[0]
            panel[j] = row
        values = {}
        for col, label in enumerate(header[1:], 1):
            t = month(1998, 11) + col - 1
            assert label == f"{key.upper()}{stamp(t)[2:4]}M{t%12 + 1}"
            if not BEGIN <= t <= END:
                continue
            window = [panel[t-i][col] for i in range(1, lag+1)]
            if "#N/A" in window:
                continue
            assert min(window) > 0
            values[t] = [100 * math.log(window[0]/window[1])]
            if lag == 4:
                values[t].append((100 / 3) * math.log(window[0]/window[3]))
        axes[key] = values
    return targets, axes["pcpi"], axes["pcpix"]


def controls():
    original = md.COLUMNS
    try:
        md.COLUMNS = ["OILPRICEx"]
        books = md.vintages()
    finally:
        md.COLUMNS = original
    oil = {}
    for v, observations in books.items():
        t = v + 1
        assert max(observations) == t - 2
        new, old = (observations[t-k]["OILPRICEx"] for k in (2, 5))
        if min(new, old) > 0 and math.isfinite(new + old):
            oil[t] = 100 * math.log(new / old)
    vintage = manifest("r776/first.csv", "c1d5e89790d0287aa2cf0b34c917791138632a33756686373ce5f9d00fdcfcb4")
    mbos = {}
    for row in csv.DictReader(vintage.splitlines()):
        t = month(*map(int, row["t"].split("-")))
        if BEGIN <= t <= END:
            assert t not in mbos and row["status"] == "OK"
            if row["release"] == "2010-01":
                # Month precision suffices for the month-end origin. No release day is imputed.
                assert row["t"] == "2010-01"
            else:
                when = date.fromisoformat(row["release"])
                assert t == month(when.year, when.month)
            mbos[t] = [float(row[k]) for k in ("PPC", "PRC")]
    return oil, mbos


def panel(targets, all_prices, core, gas, oil, mbos):
    for t in range(BEGIN, END):
        if not all(t in feed for feed in (targets, all_prices, core, gas, oil, mbos)):
            continue
        angle = 2 * math.pi * (t % 12 + 1) / 12
        features = [*all_prices[t], *core[t], oil[t], math.sin(angle), math.cos(angle), *mbos[t], gas[t]]
        yield t, targets[t], features


def forecasts(data):
    dates, y, x = map(np.array, zip(*data))
    assert np.isfinite(x).all() and np.isfinite(y).all()
    mature = dates + 1
    models = dict(S=[0], C=list(range(8)), Sx=[0, 8], Cx=list(range(9)), solo=[8])
    for i, t in enumerate(dates):
        train = mature < t
        n = int(train.sum())
        if n < 60:
            continue
        assert mature[n-1] < t <= mature[n] <= mature[i] <= END
        record = dict(origin=stamp(t), mature=stamp(t+1), last=stamp(mature[n-1]), n_train=n, y=y[i], U=y[train].mean())
        for key, indices in models.items():
            record[key] = estimate(x[train][:, indices], y[train], x[i, indices], False)
        solo = record.pop("solo")
        yield dict(**record, zero=0, hold=x[i, 0], gas=x[i, 8], solo=solo)


def compare(t, base, candidate):
    loss = base**2
    delta = loss - candidate**2
    start = t // 12 + 1970
    end = (t + 1) // 12 + 1970
    years = set(start.tolist())
    wins = sum(int(delta[start == y].sum() > 0) for y in years)

    def gain(mask):
        return float(delta[mask].sum() / loss[mask].sum())

    top = np.argsort(-delta, kind="stable")[:2]
    # Delete only blocks consisting of twelve consecutive calendar months.
    block = {i: delta[i:i+12].sum() for i in range(len(t) - 11) if t[i+11] == t[i] + 11}
    _, i, j = max((block[i] + block[j], i, j) for i in block for j in block if i + 12 <= j)
    omit = [*range(i, i+12), *range(j, j+12)]
    idx = np.arange(len(t))
    stats = dict(mae_gain=float(1 - candidate.mean() / base.mean()),
                 drop=gain(~np.isin(idx, top)), blocks=gain(~np.isin(idx, omit)),
                 year=min(gain((start > yr) | (end < yr)) for yr in range(start[0], end[-1]+1)),
                 ex=gain((start > 2021) | (end < 2020)), later=gain(t >= month(2018, 7)))
    skill = gain(slice(None))
    p6, p12 = (bootstrap(delta, k) for k in (6, 12))
    adj6, adj12 = (min(1., p * 120) for p in (p6, p12))
    failures = [key for key, value in stats.items() if value <= 0]
    if skill < .01:
        failures.append("skill")
    if 2 * wins <= len(years):
        failures.append("wins")
    failures.extend(key for key, p in (("adj6", adj6), ("adj12", adj12)) if p > .05)
    return dict(skill=skill, wins=wins, **stats, p6=p6, p12=p12, adj6=adj6, adj12=adj12,
                best_two=[stamp(t[k]) for k in top], block_starts=[stamp(t[i]), stamp(t[j])],
                failures=failures, passed=not failures)


def report(rows):
    t = np.array([month(*map(int, r["origin"].split("-"))) for r in rows])
    years = len(set(t // 12))
    errors = {key: np.abs([r["y"] - r[key] for r in rows])
              for key in ("U", "hold", "zero", "S", "C", "Sx", "Cx", "solo")}
    tests = {f"{k}-{base}": compare(t, errors[base], errors[k]) for k, bases in CANDIDATES.items() for base in bases}
    groups = {}
    for group, keys in (("extensions", ("Sx", "Cx")), ("solo", ("solo",))):
        failed = [key for key, value in tests.items() if key.split("-")[0] in keys and not value["passed"]]
        decision = "REJECTED" if failed else "HISTORICAL_LIMITED"
        groups[group] = dict(status=decision if len(rows) >= 120 and years >= 10 else "BLOCKED", failed=failed)
    return dict(n=len(rows), first=rows[0]["origin"], final=rows[-1]["origin"], years=years, groups=groups,
                mse={k: float(np.mean(e**2)) for k, e in errors.items()},
                mae={k: float(np.mean(e)) for k, e in errors.items()}, tests=tests)


if __name__ == "__main__":
    data = list(panel(*inflation(), fuel(), *controls()))
    rows = list(forecasts(data))
    audit = report(rows)
    audit["complete_n"] = len(data)
    audit["mbos_month_only"] = ["2010-01"]
    present = {t for t, *_ in data}
    audit["input_or_label_gaps"] = [stamp(t) for t in range(BEGIN, END) if t not in present]
    with (RAW / "review837.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    folder = ROOT / "r837"
    folder.mkdir(exist_ok=True)
    (folder / "independent.json").write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print({k: v for k, v in audit.items() if k != "tests"})
    for key, record in audit["tests"].items():
        print(key, record["skill"], record["p6"], record["p12"], record["failures"])
