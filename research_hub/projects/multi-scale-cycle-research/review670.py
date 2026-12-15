"""US-ENERGY 1.1 independent audit at ee4221e73d8bb146311ecc5ac9f831dc62b5c38f."""
import csv
import json
import math
from collections import defaultdict
from io import BytesIO
from zipfile import ZipFile

import numpy as np

import review478 as md
from review431 import ROOT, RAW, bootstrap, estimate
from review478 import START, END, SOURCE, month, stamp
from review491 import load
from review526 import HASHES


def indicators():
    saved = md.COLUMNS
    try:
        md.COLUMNS = ["OILPRICEx", "FEDFUNDS", "BAA", "AAA"]
        books = md.vintages()
    finally:
        md.COLUMNS = saved
    header, *rows = load("pcpixMvMd.xlsx", "ed01de0c69b991f09dcb1d4d6317663c8163e3a69e08533c91b0a1acbac9c9a7", "pcpix")
    prices = {}
    for t, row in enumerate(rows, month(1947, 1)):
        assert stamp(t).replace("-", ":") == row[0]
        prices[t] = row
    result, skipped = {}, {}
    for col, name in enumerate(header[1:], 1):
        v = month(1998, 11) + col - 1
        assert name == f"PCPIX{stamp(v)[2:4]}M{v%12+1}"
        t = v + 1
        if not (START <= t <= END):
            continue
        if v not in books:
            skipped[stamp(t)] = "no FRED-MD vintage"
            continue
        levels = [prices[i][col] for i in range(t - 5, t - 1)]
        if "#N/A" in levels:
            skipped[stamp(t)] = "incomplete PCPIX"
            continue
        assert min(levels) > 0 and max(books[v]) == t - 2
        now, past = books[v][t - 2], books[v][t - 5]
        if not all(math.isfinite(x) for s in (now, past) for x in s.values()):
            skipped[stamp(t)] = "incomplete FRED-MD"
            continue
        assert min(now["OILPRICEx"], past["OILPRICEx"]) > 0
        energy = 100 * (math.log(now["OILPRICEx"] / past["OILPRICEx"]) - math.log(levels[-1] / levels[0]))
        rate = round(now["FEDFUNDS"] - past["FEDFUNDS"], 9)
        credit = round((now["BAA"] - now["AAA"]) - (past["BAA"] - past["AAA"]), 9)
        result[t] = (rate, credit, energy)
    assert len(result) + len(skipped) == END - START + 1
    return result, skipped


def french(filename):
    raw = md.checked((SOURCE / filename).read_bytes(), HASHES[filename])
    with ZipFile(BytesIO(raw)) as archive:
        name, = archive.namelist()
        content = archive.read(name).decode("latin1").splitlines()
    header = next(i for i, line in enumerate(content) if line.startswith(","))
    if filename == "ff49.zip":
        assert "Value Weighted Returns -- Monthly" in content[header - 1]
    cols = [v.strip() for v in content[header].split(",")]
    last = ""
    for values in csv.reader(content[header+1:]):
        if not values or not values[0].isdigit():
            break
        date = values[0]
        assert date > last and len(date) == (8 if filename == "daily498.zip" else 6)
        last = date
        t = month(int(date[:4]), int(date[4:6]))
        if t < START - 12:
            continue
        row = dict(zip(cols, values, strict=True))
        fields = ["Oil"] if filename == "ff49.zip" else ["Mkt-RF", "RF"]
        parts = [float(row[k]) for k in fields]
        assert min(parts) > -99.99
        yield t, math.log1p(sum(parts) / 100)


def returns():
    market = dict(french("ff5.zip"))
    oil = dict(french("ff49.zip"))
    daily = defaultdict(list)
    for t, value in french("daily498.zip"):
        daily[t].append(value * value)
    assert set(market) == set(oil) == set(daily) == set(range(START - 12, month(2026, 10) + 1))
    assert all(15 <= len(values) <= 23 for values in daily.values())
    return market, oil, daily


def forecasts(indicators, market, oil, daily):
    def relative(start):
        return sum(oil[m] - market[m] for m in range(start, start + 3))
    panel = []
    for t in range(START, END - 4):
        if t not in indicators:
            continue
        previous = range(t - 12, t)
        squares = [v for m in previous for v in daily[m]]
        rms = math.log(math.sqrt(sum(squares) / len(squares)))
        x = [relative(t-3), sum(market[m] for m in previous), rms, *indicators[t]]
        panel.append((t, relative(t+1), x))
    dates, y, values = map(np.array, zip(*panel))
    models = dict(S=[0], C=list(range(5)), Sx=[0, 5], Cx=list(range(6)))
    for i, t in enumerate(dates):
        keep = dates + 5 < t
        n = int(keep.sum())
        if n < 84:
            continue
        assert dates[n-1] + 5 < t <= dates[n] + 5 <= t + 5 <= END
        row = dict(origin=stamp(t), mature=stamp(t + 5), last=stamp(dates[n-1] + 5),
                   n_train=n, y=y[i], U=y[keep].mean(), hold=values[i, 0])
        for name, cols in models.items():
            row[name] = estimate(values[keep][:, cols], y[keep], values[i, cols], binary=False)
        yield row


def compare(model, dates, errors):
    alt = model + "x"
    loss = errors[model] ** 2
    delta = loss - errors[alt] ** 2
    start = dates // 12 + 1970
    end = (dates + 5) // 12 + 1970
    years = set(start.tolist())
    wins = sum(int(delta[start == y].sum() > 0) for y in years)

    def gain(mask):
        return float(delta[mask].sum() / loss[mask].sum())

    top = np.argsort(-delta, kind="stable")[:2]
    spans = np.convolve(delta, np.ones(12), mode="valid")
    _, i, j = max((spans[i] + spans[j], i, j) for j in range(12, len(spans)) for i in range(j - 11))
    omit = [*range(i, i+12), *range(j, j+12)]
    indices = np.arange(len(dates))
    checks = dict(mae_skill=float(1 - errors[alt].sum() / errors[model].sum()),
                  omit_two=gain(~np.isin(indices, top)), omit_blocks=gain(~np.isin(indices, omit)),
                  omit_year_min=min(gain((start > yr) | (end < yr)) for yr in range(start[0], end[-1] + 1)),
                  omit_2020_21=gain((start > 2021) | (end < 2020)))
    for base in ("U", "hold"):
        for p in (1, 2):
            checks[f"{base}_p{p}"] = float(1 - np.sum(errors[alt]**p) / np.sum(errors[base]**p))
    phases = [gain(dates % 3 == k) for k in range(3)]
    skill = gain(slice(None))
    p6, p12 = (bootstrap(delta, k) for k in (6, 12))
    passed = (skill >= 0.01 and 2 * wins > len(years) and min(checks.values()) > 0 and min(phases) > 0
              and max(p6, p12) * 64 <= .05)
    return dict(skill=skill, p6=p6, p12=p12, winning_years=wins, phases=phases, passed=passed,
                top=[stamp(dates[k]) for k in top], blocks=[stamp(dates[k]) for k in (i, j)], **checks)


def report(rows):
    dates = np.array([month(*map(int, row["origin"].split("-"))) for row in rows])
    years = len(set(dates // 12))
    errors = {k: np.abs([row[k] - row["y"] for row in rows]) for k in ("U", "hold", "S", "C", "Sx", "Cx")}
    tests = {k: compare(k, dates, errors) for k in ("S", "C")}
    outcome = "REVIEW_ONLY" if all(test["passed"] for test in tests.values()) else "REJECTED"
    return dict(n=len(rows), years=years, first=rows[0]["origin"], final=rows[-1]["origin"], tests=tests,
                mse={k: float(np.mean(e**2)) for k, e in errors.items()},
                mae={k: float(np.mean(e)) for k, e in errors.items()},
                outcome="BLOCKED" if len(rows) < 120 or years < 10 else outcome)


if __name__ == "__main__":
    features, skipped = indicators()
    rows = list(forecasts(features, *returns()))
    audit = dict(**report(rows), input_gaps=skipped)
    with (RAW / "review670.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    folder = ROOT / "r670"
    folder.mkdir(exist_ok=True)
    (folder / "independent.json").write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(audit)
