"""US-CURVATURE 1.1 independent check at 257d2d8528dbbb43027762e7489154fd4c84bb4a."""
import csv
import hashlib
import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import duckdb
import numpy as np

from review431 import RAW, ROOT, bootstrap, estimate

DAY = timedelta(days=1)
WEEK = 7 * DAY
CUT = date(2025, 9, 4)
FIRST = date(2016, 10, 10)
FINAL = date(2026, 10, 19)
SERIES = ("DGS2", "DGS10", "DGS30")
CASES = (("risk", "ETH"), ("risk", "ETH_BTC"), ("up", "BTC"), ("up", "ALT"), ("up", "ETH_BTC"))


def verified(path, digest, text=False):
    blob = path.read_bytes()
    if text:
        blob = blob.replace(b"\r\n", b"\n")
    if hashlib.sha256(blob).hexdigest() != digest:
        raise ValueError(path)
    return blob


def rates():
    root = Path("H:/Quant/data/local/data_center")
    snap = json.loads(verified(ROOT / "snapshot.json", "4caf06833aa3fad851f024bd0fdaef1ee9934552aaeaea40aadf3950cd6d3706", True))
    catalog = json.loads(verified(root / "normalized/manifest.json", snap["manifest_sha256"]))
    files = [str(root / file) for file in catalog["files"]["observations"]]
    with duckdb.connect(":memory:") as db:
        result = db.execute("""
            SELECT series, epoch_ms(observation_time)::DATE, vintage_start::DATE, value, published_at,
                   available_at, collected_at, visibility, unit
            FROM read_parquet(?)
            WHERE source='fred' AND quality='PASS' AND series IN ('DGS2','DGS10','DGS30')
        """, [files]).fetchall()
    values = {}
    collected = []
    for series, observed, vintage, value, pub, avail, seen, visibility, unit in result:
        assert pub is None and avail == seen and visibility == "FIRST_OBSERVED_PUBLICATION_TIME_UNKNOWN"
        assert unit == "percent" and math.isfinite(value) and observed <= vintage
        collected.append(seen)
        versions = values.setdefault((series, observed), {})
        if versions.setdefault(vintage, value) != value:
            raise ValueError((series, observed, vintage))
    first = {k: (min(v), v[min(v)]) for k, v in values.items()}
    common = {}
    for observed in sorted({d for _, d in first}):
        if all((s, observed) in first for s in SERIES):
            vintages, levels = zip(*(first[s, observed] for s in SERIES))
            r2, r10, r30 = levels
            common[observed] = (max(vintages) + 2 * DAY, np.array([r2, r30 - r2, 2 * r10 - r2 - r30]))
    # The archival vintage clock is a proxy. Actual collection timestamps are much later.
    clock = [datetime.fromtimestamp(t / 1000, timezone.utc).isoformat() for t in (min(collected), max(collected))]
    mondays, features = {}, {}
    for t in (FIRST + j * WEEK for j in range((FINAL - FIRST).days // 7 + 1)):
        for age in range(1, 11):
            obs = t - age * DAY
            if obs in common and common[obs][0] <= t - 2 * DAY:
                mondays[t] = common[obs][1]
                break
        if t in mondays and t - WEEK in mondays:
            features[t] = np.round(np.r_[mondays[t], mondays[t] - mondays[t - WEEK]], 10)
    info = dict(files=len(files), rows=len(result), common=len(common), collected_utc=clock,
                published_at_count=0, weekly_levels=len(mondays), weekly_changes=len(features))
    return features, info


def prices():
    spec = json.loads(verified(ROOT / "basket.json", "92b552b8b6b8ad1cec949740c745e6ee309ff77202c2a9ae4248764f28babbb0", True))
    panel = verified(RAW / "basket.csv", spec["panel_sha"])
    start = date.fromisoformat(spec["first"])
    assert CUT.isoformat() == spec["seam"] and start == date(2021, 9, 1)
    logs = {}
    previous = None
    errors = []
    for i, row in enumerate(csv.DictReader(panel.decode("utf8").splitlines())):
        d = date.fromisoformat(row["day"])
        assert d == start + i * DAY
        levels = {key: float(x) for key, x in row.items() if key != "day" and x}
        assert min(levels.values()) > 0 and (d >= CUT) == ("hype" in levels)
        if previous:
            legs = ("eth", "sol") if d <= CUT else ("eth", "sol", "hype")
            change = sum(math.log(levels[k] / previous[k]) for k in legs) / len(legs)
            errors.append(abs(change - math.log(levels["basket"] / previous["basket"])))
        else:
            assert levels["basket"] == 1
        btc, eth = levels["btc"], levels["eth"]
        logs[d] = dict(BTC=math.log(btc), ETH=math.log(eth), ALT=math.log(levels["basket"]),
                       ETH_BTC=math.log(eth / btc))
        previous = levels
    assert len(logs) == spec["days"] and max(logs) == date(2026, 12, 4) and max(errors) < 1e-10
    return logs, max(errors)


def windows(series, panel, asset, task):
    def risk(v):
        return math.log(math.sqrt(sum(x * x for x in v) / len(v)))
    for t, macro in series.items():
        if not (t + WEEK <= CUT or t - 4 * WEEK >= CUT):
            continue
        dates = [t + j * DAY for j in range(-28, 8)]
        if any(d not in panel for d in dates):
            continue
        changes = np.diff([panel[d][asset] for d in dates])
        past, recent, forward = changes[:28], changes[21:28], changes[28:]
        rv = risk(recent)
        label = risk(forward)
        if task == "up":
            label = int(label > rv)
        short, slope, curve, ds, dl, dc = macro
        x = [sum(recent), rv, ds, dl, sum(past), risk(past), short, slope, curve, dc]
        yield t, x, label


def forecast(series, panel, task, asset):
    dates, x, y = map(np.asarray, zip(*windows(series, panel, asset, task)))
    end = dates + WEEK
    columns = dict(S=[1, 2, 3], C=list(range(8)), Sx=[1, 2, 3, 8, 9], Cx=list(range(10)))
    for i, t in enumerate(dates):
        post = bool(t - 4 * WEEK >= CUT)
        train = (end < t) & (end <= CUT)
        n = int(train.sum())
        if n < 78:
            continue
        last = end[train][-1]
        assert last < t and (not post or n == int((end <= CUT).sum()))
        row = dict(asset=asset, task=task, start=t.isoformat(), end=end[i].isoformat(), last=last.isoformat(),
                   n_train=n, post=post, y=y[i], U=float(y[train].mean()))
        for model, idx in columns.items():
            row[model] = estimate(x[train][:, idx], y[train], x[i, idx], task == "up")
        yield row


def report(rows, task):
    main = [r for r in rows if not r["post"]]
    migration = [r for r in rows if r["post"]]
    def year(r, key):
        return (date.fromisoformat(r[key]) + 6 * DAY).year
    start = np.array([year(r, "start") for r in main])
    end = np.array([year(r, "end") for r in main])
    years = set(start.tolist())
    count = sum(int(r["y"]) for r in main) if task == "up" else None
    n = len(main)
    def errors(data, key):
        return np.array([abs(r[key] - r["y"]) for r in data])
    tests = {}
    for model in ("S", "C"):
        full = model + "x"
        loss = errors(main, model) ** 2
        candidate = errors(main, full) ** 2
        delta = loss - candidate
        def skill(keep):
            return float(delta[keep].sum() / loss[keep].sum())
        gains = np.convolve(delta, np.ones(4), mode="valid")
        _, a, b = max((gains[i] + gains[j], i, j) for j in range(4, len(gains)) for i in range(j - 3))
        top = np.argsort(-delta, kind="stable")[:2]
        wins = sum(int(delta[start == yr].sum() > 0) for yr in years)
        more = dict(omit_two=skill(~np.isin(np.arange(n), top)),
                    omit_blocks=skill(~np.isin(np.arange(n), [*range(a, a+4), *range(b, b+4)])),
                    omit_year_min=min(skill((start > yr) | (end < yr)) for yr in range(start[0], end[-1]+1)),
                    migration_skill=float(1 - np.sum(errors(migration, full)**2) / np.sum(errors(migration, model)**2)))
        if task == "risk":
            more["mae_skill"] = float(1 - errors(main, full).sum() / errors(main, model).sum())
        p4, p13 = (bootstrap(delta, size) for size in (4, 13))
        total = skill(slice(None))
        passed = bool(total >= .01 and wins * 2 > len(years) and min(more.values()) > 0
                      and candidate.mean() < np.mean(errors(main, "U") ** 2)
                      and (task != "up" or candidate.mean() < .25) and max(p4, p13) * 132 <= .05)
        tests[model] = dict(skill=total, p4=p4, p13=p13, wins=wins, passed=passed, **more)
    supported = n >= 100 and len(years) >= 3 and len(migration) >= 30 and (count is None or min(count, n-count) >= 30)
    passed = all(v["passed"] for v in tests.values())
    return dict(n=n, migration_n=len(migration), years=len(years), positive=count, tests=tests,
                outcome=("HISTORICAL_LIMITED" if passed else "REJECTED") if supported else "BLOCKED")


if __name__ == "__main__":
    series, info = rates()
    panel, info["max_basket_link_error"] = prices()
    print(info)
    output, audit = [], {}
    for task, asset in CASES:
        rows = list(forecast(series, panel, task, asset))
        output.extend(rows)
        key = f"{task}-{asset}"
        audit[key] = dict(**report(rows, task), source=info)
        print(key, rows[0], rows[-1], audit[key]["tests"])
    with (RAW / "review542.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
    folder = ROOT / "r542"
    folder.mkdir(exist_ok=True)
    (folder / "independent.json").write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf8")
