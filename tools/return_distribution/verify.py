"""仅用导出的单期对数收益复核滚动收益和开发期标签，无需行情库。"""
import argparse
import csv
import gzip
import hashlib
import json
import math
import statistics as st
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


def rows(path):
    with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream)


def check(ok, key, field):
    if not ok:
        raise ValueError(f"{key}: {field}")


def match(row, field, expected, key):
    value = row[field]
    ok = (
        value == ""
        if expected is None
        else math.isclose(float(value), expected, rel_tol=1e-10, abs_tol=1e-10)
    )
    check(ok, key, f"{field}={value!r}, expected {expected}")


def check_ready(row, r, key):
    annual = 365.25 if row["clock"] == "utc_close" else 252
    recent = r[-20:]
    prior = r[-21:-1]
    match(row, "body", r[-1] - float(row["gap"]), key)
    match(row, "rv20", st.stdev(recent) * math.sqrt(annual), key)
    for name, sign in (("up20", 1), ("down20", -1)):
        match(row, name, math.sqrt(annual * st.fmean(max(sign * x, 0) ** 2 for x in recent)), key)
    match(row, "term5_20", st.stdev(r[-5:]) / st.stdev(recent) - 1, key)
    match(row, "shock20", (st.fmean(prior) - r[-1]) / st.stdev(prior), key)
    match(row, "eff20", abs(sum(recent)) / sum(map(abs, recent)), key)
    distances = [sum(r[-n:]) for n in range(1, 60)]
    match(row, "prior_high20", min(distances[:20]), key)
    match(row, "prior_low20", max(distances[:20]), key)
    match(row, "dd60", math.expm1(min(0, *distances)), key)


def check_features(asset, series):
    returns = []
    for i, row in enumerate(series):
        key = asset, row["day"]
        close, cutoff = int(row["close_at"]), int(row["cutoff_at"])
        day = datetime.fromtimestamp(close / 1000, timezone.utc).date().isoformat()
        check(day == key[1] and (not i or day > series[i - 1]["day"]), key, "session order")
        check(cutoff == close + 900_000, key, "cutoff_at")
        present = bool(row["available_at"])
        if present:
            check(close <= int(row["available_at"]) <= cutoff, key, "available_at")
        check(row["ready"] in ("0", "1") and (present or row["ready"] == "0"), key, "ready")
        r = float(row["r1"]) if row["r1"] else None
        valid = bool(i and present and series[i - 1]["available_at"])
        check((r is not None) == valid and (r is None or math.isfinite(r)), key, "r1")
        returns.append(r)
        if row["ready"] == "1":
            check(i >= 60 and None not in returns[-60:], key, "broken history")
            check_ready(row, returns, key)
            check(
                int(row["window_observed_at"])
                == max(int(v["observed_at"]) for v in series[i - 60 : i + 1]),
                key,
                "window_observed_at",
            )
        for n in (5, 20, 60):
            window = returns[-n:]
            total = math.fsum(window) if len(window) == n and None not in window else None
            match(row, f"r{n}", total, key)
    return returns


def check_labels(asset, series, returns, labels):
    for h in (1, 5, 10, 20):
        next_free = 0
        for i, origin in enumerate(series[:-h]):
            end = series[i + h]
            if end["day"] > "2023-12-31":
                break
            steps = returns[i + 1 : i + h + 1]
            if origin["ready"] != "1" or None in steps:
                continue
            key = asset, origin["day"], h
            label = labels.pop(key, None)
            check(label is not None, key, "missing label")
            check(label["end_day"] == end["day"], key, "end_day")
            check(label["maturity_at"] == end["cutoff_at"], key, "maturity_at")
            check(
                int(label["observed_maturity_at"])
                == max(int(v["observed_at"]) for v in series[i : i + h + 1]),
                key,
                "observed_maturity_at",
            )
            path = [math.expm1(math.fsum(steps[:j])) for j in range(h + 1)]
            match(label, "simple_return", path[-1], key)
            match(label, "max_up", max(path), key)
            match(label, "max_down", -min(path), key)
            # A round trip through log returns can leave rounding noise on a flat close.
            r = float(label["simple_return"])
            check(int(label["side"]) == (r > 0) - (r < 0), key, "side")
            check(int(label["nonoverlap"]) == int(i >= next_free), key, "nonoverlap")
            if i >= next_free:
                next_free = i + h


def verify(folder):
    if (folder / "audit.json").is_file():
        audit = json.loads((folder / "audit.json").read_text(encoding="utf-8"))
        for name, expected in audit["outputs"].items():
            check(hashlib.sha256((folder / name).read_bytes()).hexdigest() == expected, name, "digest")
    assets = defaultdict(list)
    for row in rows(folder / "features.csv.gz"):
        assets[row["asset"]].append(row)
    labels = {}
    for row in rows(folder / "labels_dev.csv.gz"):
        key = row["asset"], row["day"], int(row["h"])
        check(key not in labels, key, "duplicate label")
        labels[key] = row
    count = len(labels)
    check(assets and count, folder, "empty export")
    for asset, series in assets.items():
        returns = check_features(asset, series)
        check_labels(asset, series, returns, labels)
    if labels:
        raise ValueError(f"{next(iter(labels))}: unexpected label")
    print(f"OK  assets={len(assets)}  features={sum(map(len, assets.values()))}  labels={count}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    verify(parser.parse_args().folder)
