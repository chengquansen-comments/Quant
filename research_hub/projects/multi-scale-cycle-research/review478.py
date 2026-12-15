"""US-CURVE-DIRECT 1.1. Independent replay at 48f091dda5a82029a8c639c5b1dc725a27f97d36."""
import csv
import hashlib
import json
import math
from contextlib import ExitStack
from io import BytesIO
from zipfile import ZipFile

import numpy as np

from review431 import RAW, ROOT, bootstrap, estimate

SOURCE = RAW / "spf426"
COLUMNS = "FEDFUNDS GS1 GS10 TB3MS INDPRO CPIAUCSL UNRATE".split()


def month(year, number):
    assert 1 <= number <= 12
    return (year - 1970) * 12 + number - 1


def stamp(t):
    return f"{1970 + t // 12:04d}-{t % 12 + 1:02d}"


START = month(1999, 9)
END = month(2026, 11)


def checked(blob, sha):
    if hashlib.sha256(blob).hexdigest() != sha:
        raise ValueError(f"Expected SHA256 {sha}")
    return blob


def manifest(path, digest):
    return checked((ROOT / path).read_bytes().replace(b"\r\n", b"\n"), digest).decode("utf8")


def vintages():
    archives = json.loads(manifest("r432/archives.json", "bff23db3c851ac734e781d9de9357c5a9e304817d0516b9ca8390f6b4a276817"))
    mapping = manifest("r437/months.csv", "f76a88aae1e36d1fa59d2f7182fe4fcd0c49c17e6e269b029ccabaa220908ac8")
    filenames = {"historical": "historical_fred-md.zip",
                 "published": "historical-vintages-of-fred-md-2015-01-to-2025-12.zip"}
    results = {}
    with ExitStack() as stack:
        books = {k: stack.enter_context(ZipFile(BytesIO(checked((SOURCE / name).read_bytes(), archives[name]))))
                 for k, name in filenames.items()}
        for row in csv.DictReader(mapping.splitlines()):
            v = month(*map(int, row["vintage"].split("-")))
            assert row["known"] == stamp(v + 1) and row["end"] == stamp(v - 1)
            name = row["path"]
            blob = (SOURCE / name).read_bytes() if v >= month(2026, 1) else books[row["mode"]].read(name)
            checked(blob, row["sha256"])
            if v + 1 > END:
                continue
            lines = blob.decode("utf-8-sig").splitlines()
            data = {}
            for rec in csv.DictReader([lines[0], *lines[-7:]]):
                m, day, year = map(int, rec["sasdate"].split("/"))
                date = month(year, m)
                assert day == 1 and date not in data
                data[date] = {k: float(rec[k]) if rec[k].strip() else math.nan for k in COLUMNS}
            assert list(data) == list(range(v - 7, v)) and v not in results
            results[v] = data
    assert set(results) == set(range(START - 1, END)) - {month(2026, 8)}
    return results


def features(v, data):
    last, prev, early = (data[v - lag] for lag in (1, 4, 7))
    def growth(key, end, start):
        return 100 * math.log(end[key] / start[key])
    ff = last["FEDFUNDS"]
    tb = last["TB3MS"]
    gs = last["GS1"]
    inflation = growth("CPIAUCSL", last, prev) - growth("CPIAUCSL", prev, early)
    return [ff - prev["FEDFUNDS"], ff, growth("INDPRO", last, prev), inflation,
            last["UNRATE"] - prev["UNRATE"], last["GS10"] - tb, gs - tb, tb - ff, gs - ff]


def samples(books):
    for t in range(START, END - 7):
        v = t - 1
        if v not in books or v + 8 not in books:
            continue
        x = features(v, books[v])
        future = books[t + 7]
        assert min(future) == t and max(future) == t + 6 and max(books[v]) == t - 2
        y = future[t + 6]["FEDFUNDS"] - future[t]["FEDFUNDS"]
        if np.isfinite([y, *x]).all():
            yield t, y, x


def forecasts(books):
    t, y, x = map(np.asarray, zip(*samples(books)))
    mature = t + 8
    columns = dict(S=[0], C=list(range(6)), Sx=[0, 6, 7], Cx=list(range(8)))
    for i, now in enumerate(t):
        train = mature < now
        n = int(train.sum())
        if n < 84:
            continue
        assert mature[n - 1] < now <= mature[n] <= mature[i] <= END
        row = dict(origin=stamp(now), mature=stamp(mature[i]), last=stamp(mature[n - 1]),
                   n_train=n, y=y[i], U=float(y[train].mean()))
        for key, indices in columns.items():
            row[key] = estimate(x[train][:, indices], y[train], x[i, indices], binary=False)
        yield dict(**row, W=x[i, -1], Z=0)


def compare(base, errors, t):
    origin, mature = t // 12 + 1970, (t + 8) // 12 + 1970
    years = set(origin.tolist())
    loss = errors[base] ** 2
    delta = loss - errors["Sx"] ** 2

    def gain(mask):
        return float(delta[mask].sum() / loss[mask].sum())

    top = np.argsort(-delta, kind="stable")[:2]
    blocks = np.convolve(delta, np.ones(12), mode="valid")
    _, i, j = max((blocks[i] + blocks[j], i, j)
                  for j in range(12, len(blocks)) for i in range(j - 11))
    omit = [*range(i, i + 12), *range(j, j + 12)]
    keep = (mature < 2020) | (origin > 2021)
    tests = dict(omit_2020_21=gain(keep),
                 omit_both_crises=gain(keep & ((mature < 2008) | (origin > 2009))),
                 omit_year_min=min(gain((mature < y) | (origin > y)) for y in range(origin[0], mature[-1] + 1)),
                 omit_two=gain(~np.isin(np.arange(len(t)), top)),
                 omit_blocks=gain(~np.isin(np.arange(len(t)), omit)),
                 published=gain(t >= month(2015, 2)))
    p12, p24 = (bootstrap(delta, length) for length in (12, 24))
    skill = gain(slice(None))
    mae = float(1 - errors["Sx"].mean() / errors[base].mean())
    winning = sum(int(delta[origin == y].sum() > 0) for y in years)
    phases = [gain(t % 6 == k) for k in range(6)]
    passed = (skill >= 0.01 and mae > 0 and winning * 2 > len(years) and min(tests.values()) > 0
              and sum(d > 0 for d in phases) >= 4 and 800 * max(p12, p24) <= 0.05)
    return dict(skill=skill, mae_skill=mae, p12=p12, p24=p24, winning_years=winning,
                phases=phases, top=[stamp(t[k]) for k in top], block_starts=[stamp(t[i]), stamp(t[j])],
                passed=passed, **tests)


def report(rows):
    t = np.array([month(*map(int, row["origin"].split("-"))) for row in rows])
    years = len(set(t // 12))
    next_free, disjoint = START, 0
    for origin in t:
        if origin >= next_free:
            next_free = origin + 6
            disjoint += 1
    errors = {k: np.abs([r[k] - r["y"] for r in rows]) for k in ("U", "S", "C", "Sx", "Cx", "W", "Z")}
    mse = {k: float((v ** 2).mean()) for k, v in errors.items()}
    mae = {k: float(v.mean()) for k, v in errors.items()}
    tests = {base: compare(base, errors, t) for base in ("S", "C", "Z", "W")}
    passed = (len(t) >= 120 and years >= 10 and disjoint >= 30 and all(c["passed"] for c in tests.values())
              and mse["Sx"] < mse["U"] and mae["Sx"] < mae["U"])
    return dict(n=len(t), first=stamp(t[0]), final=stamp(t[-1]), years=years, disjoint=disjoint,
                mse=mse, mae=mae, tests=tests, outcome="HISTORICAL_LIMITED" if passed else "REJECTED")


if __name__ == "__main__":
    rows = list(forecasts(vintages()))
    audit = report(rows)
    with (RAW / "review478.csv").open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    folder = ROOT / "r478"
    folder.mkdir(exist_ok=True)
    (folder / "independent.json").write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(audit)
