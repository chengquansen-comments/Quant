"""CREDIT-RELEASE 1.0. Independent reconstruction at 99cb42c466004af5dd43670d1ca7362960eafcc6."""
import csv
import json
import math
from collections import defaultdict
from io import BytesIO
from statistics import fmean
from zipfile import ZipFile

import review478 as md
from review478 import START, END, RAW, ROOT, SOURCE, checked, month, stamp


HASHES = {
    "ff5.zip": "d261c5ca313a95388bd06ccbd619ab2ea89e903460542ae7b3afe1ee8e4a9422",
    "ff49.zip": "13935b0f6e099f8c37561e111a9c4c4e8658b9be53e52db540f96ff3c8c1522e",
    "daily498.zip": "22ddbe90cb8a14084074524f6c5c2b7d64f79ae31c7575143cefc0e68e0199fa",
}
ASSETS = ("market", "Chips", "market_rms")


def releases():
    old = md.COLUMNS
    try:
        md.COLUMNS = ["BAA", "AAA", "INDPRO"]
        books = md.vintages()
    finally:
        md.COLUMNS = old
    credit, industry = {}, {}
    for v, sheet in books.items():
        t = v + 1
        a, b = sheet[t - 2], sheet[t - 5]
        c = round((a["BAA"] - a["AAA"]) - (b["BAA"] - b["AAA"]), 9)
        i = 100 * math.log(a["INDPRO"] / b["INDPRO"])
        if math.isfinite(c):
            credit[t] = c
        if math.isfinite(i):
            industry[t] = i
    return credit, industry


def regimes(values, threshold):
    state, age, switches = {}, {}, {}
    prior = current = 0
    for t in range(START, END + 1):
        if t not in values:
            prior = current = 0
            continue
        side = int(values[t] > threshold) - int(values[t] < -threshold)
        if side != 0 and side == prior and current != side:
            if current:
                switches[t] = side
            current, since = side, t
        prior = side
        state[t] = current
        age[t] = t - since + 1 if current else 0
    return state, age, switches


def industrial(credit, production):
    c_state, _, changes = credit
    i_state, age, turns = production
    results = {}
    groups = {}
    for t in range(START, END - 5):
        if i_state.get(t) != -1 or any(i not in c_state or i not in i_state for i in range(t, t + 7)):
            continue
        results[t] = int(any(turns.get(i) == 1 for i in range(t + 1, t + 7)))
        groups[t] = 1 if age[t] <= 3 else 2 if age[t] <= 12 else 3
    for t, y in results.items():
        if changes.get(t) == -1:
            control = [v for i, v in results.items()
                       if i + 6 < t and changes.get(i) != -1 and groups[i] == groups[t]]
            yield dict(origin=stamp(t), y=y, n=len(control), prior=fmean(control) if control else None)


def french(name):
    raw = checked((SOURCE / name).read_bytes(), HASHES[name])
    with ZipFile(BytesIO(raw)) as archive:
        entry, = archive.namelist()
        lines = archive.read(entry).decode("latin1").splitlines()
    first = next(i for i, line in enumerate(lines) if line.startswith(","))
    if name == "ff49.zip":
        assert "Value Weighted Returns -- Monthly" in lines[first - 1]
    header = [s.strip() for s in lines[first].split(",")]
    previous = ""
    for fields in csv.reader(lines[first + 1:]):
        if not fields or not fields[0].strip().isdigit():
            break
        date = fields[0].strip()
        assert date > previous and len(date) == (8 if name == "daily498.zip" else 6)
        previous = date
        t = month(int(date[:4]), int(date[4:6]))
        if t <= START:
            continue
        rec = dict(zip(header, fields, strict=True))
        raw = [float(rec[k]) for k in (("Chips",) if name == "ff49.zip" else ("Mkt-RF", "RF"))]
        assert min(raw) > -99.99
        yield t, 100 * math.log1p(sum(raw) / 100)


def outcomes():
    market = dict(french("ff5.zip"))
    chips = dict(french("ff49.zip"))
    daily = defaultdict(list)
    for t, r in french("daily498.zip"):
        daily[t].append(r * r)
    assert set(market) == set(chips) == set(daily) == set(range(START + 1, month(2026, 10) + 1))
    assert all(15 <= len(v) <= 23 for v in daily.values())
    results = {}
    for t in range(START, max(market) - 2):
        window = range(t + 1, t + 4)
        total = sum(market[i] for i in window)
        excess = sum(chips[i] for i in window) - total
        rms = math.sqrt(fmean(x for i in window for x in daily[i]))
        results[t] = dict(market=total, Chips=excess, market_rms=rms)
    return results


def asset_rows(credit, labels):
    state, _, events = credit
    for t, side in events.items():
        assert t in labels and state[t - 1] == -side
        all_months = [i for i in labels if i + 5 < t]
        same = [i for i in all_months if i > START and state.get(i - 1) == state.get(i) == -side]
        spaced = []
        for i in all_months:
            if not spaced or i >= spaced[-1] + 3:
                spaced.append(i)
        controls = dict(a=same, b=all_months, c=all_months[-60:], d=spaced)
        for asset in ASSETS:
            row = dict(source="C-" if side < 0 else "C+", origin=stamp(t), asset=asset, y=labels[t][asset])
            for key, sample in controls.items():
                row["n_" + key] = len(sample)
                minimum = 6 if key == "d" else 12
                row[key] = fmean(labels[i][asset] for i in sample) if len(sample) >= minimum else None
            yield row


def summarize(rows):
    out = dict(n=len(rows), years=len({r["origin"][:4] for r in rows}),
               absolute_positive=sum(r["y"] > 0 for r in rows), mean=fmean(r["y"] for r in rows))
    for k in "abcd":
        matched = [r for r in rows if r[k] is not None]
        gaps = sorted(r["y"] - r[k] for r in matched)
        out[k] = dict(n=len(gaps), higher=sum(g > 0 for g in gaps),
                      mean_control=fmean(r[k] for r in matched), mean_difference=fmean(gaps),
                      omit_best_two=fmean(gaps[:-2]) if len(gaps) > 2 else None)
    assert len(rows) < 30
    out["status"] = "BLOCKED"
    return out


def save(name, rows):
    with (RAW / name).open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    c, i = releases()
    credit = regimes(c, 0.10)
    production = regimes(i, 0)
    events = list(industrial(credit, production))
    assets = list(asset_rows(credit, outcomes()))
    save("review526a.csv", events)
    save("review526.csv", assets)
    priors = [r["prior"] for r in events if r["prior"] is not None]
    assert len(events) < 30
    a = dict(status="BLOCKED", n=len(events), years=len({r["origin"][:4] for r in events}),
             positive=sum(r["y"] for r in events), unmatched=len(events) - len(priors),
             mean_prior=fmean(priors), events=events)
    b = {source: {asset: summarize([r for r in assets if r["source"] == source and r["asset"] == asset])
                  for asset in ASSETS} for source in ("C-", "C+")}
    report = dict(status="BLOCKED", a=a, b=b)
    folder = ROOT / "r526"
    folder.mkdir(exist_ok=True)
    (folder / "independent.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(a)
    print(b)
