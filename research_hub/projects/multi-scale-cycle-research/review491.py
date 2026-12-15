"""US-YOY-DIRECTION 1.1 independent check at 113199d80dda92da8310ce2ff8a83e3f62e26ec3."""
import csv
import hashlib
import json
from io import BytesIO
from math import log

import numpy as np
import openpyxl

from review431 import RAW, ROOT, bootstrap, estimate
from review478 import month, stamp


BEGIN, END = month(1998, 11), month(2026, 11)
EPS = 1e-10


def load(filename, digest, tab):
    raw = (RAW / "spf426" / filename).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(filename)
    book = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True)
    try:
        return list(book[tab].values)
    finally:
        book.close()


def vintages():
    header, *rows = load("pcpixMvMd.xlsx", "ed01de0c69b991f09dcb1d4d6317663c8163e3a69e08533c91b0a1acbac9c9a7", "pcpix")
    first = load("pcpix_first_second_third.xlsx", "d3236015afefab668f4400a8912a7b6b09d05019a3840212f5757284278eefee", "DATA")
    assert first[4][0:2] == ("Date", "First")
    assert len(header) - 1 == len(first[5:]) == END - BEGIN + 1
    panel = {}
    for date, row in enumerate(rows, month(1947, 1)):
        assert row[0] == stamp(date).replace("-", ":")
        panel[date] = row
    assert max(panel) == END - 1
    result, gaps, check = {}, {}, []
    for col, label in enumerate(header[1:], 1):
        t = BEGIN + col - 1
        assert label == f"PCPIX{stamp(t)[2:4]}M{t % 12 + 1}"
        window = {lag: panel[t - lag][col] for lag in range(1, 17)}
        known = first[col + 4]
        assert known[0] == panel[t - 1][0]
        if isinstance(known[1], (float, int)):
            implied = 100 * ((window[1] / window[2]) ** 12 - 1)
            check.append(abs(implied - known[1]))
        else:
            assert known[1] == "#N/A" and "#N/A" in (window[1], window[2])
        missing = [stamp(t - k) for k, v in window.items() if v == "#N/A"]
        if missing:
            gaps[stamp(t)] = missing
            continue
        assert min(window.values()) > 0
        x = {k: 100 * log(v) for k, v in window.items()}
        annual = x[1] - x[13]
        change = annual - x[4] + x[16]
        recent, prior, base = x[1] - x[4], x[4] - x[7], x[9] - x[12]
        result[t] = (change, annual, recent, prior, base)
    assert len(check) == 335 and max(check) < 0.000051
    return result, dict(first_compared=len(check), max_gap=max(check), gaps=gaps)


def forecasts(panel):
    dates = np.array([t for t in sorted(panel) if t + 4 in panel])
    x = np.array([panel[t] for t in dates])
    values = np.array([panel[t + 4][0] for t in dates])
    labels = (values > EPS).astype(int)
    profiles = np.column_stack((x[:, 1] / 4 - x[:, 4], x[:, 2] - x[:, 4]))
    for i, t in enumerate(dates):
        train = dates + 4 < t
        y = labels[train]
        n = len(y)
        if n < 84 or min(np.bincount(y, minlength=2)) < 3:
            continue
        assert dates[n - 1] + 4 < t <= dates[n] + 4 <= t + 4 <= END
        # Preserve the continuous realized D throughout both empirical residual calculations.
        draws = values[train, None] - profiles[train] + profiles[i]
        h, j = (np.sum(draws > EPS, axis=0) + 0.5) / (n + 1)
        yield dict(origin=stamp(t), mature=stamp(t + 4), last=stamp(dates[n - 1] + 4), n_train=n,
                   y=int(labels[i]), U=float(y.mean()),
                   S=estimate(x[train, :1], y, x[i, :1], binary=True),
                   C=estimate(x[train], y, x[i], binary=True), H=float(h), J=float(j),
                   T=int(profiles[i, 1] > EPS))


def compare(loss, h, dates):
    delta = loss - h
    origin = dates // 12 + 1970
    mature = (dates + 4) // 12 + 1970

    def skill(mask):
        return float(delta[mask].sum() / loss[mask].sum())

    years = set(origin.tolist())
    wins = sum(int(delta[origin == y].sum() > 0) for y in years)
    top = np.argsort(-delta, kind="stable")[:2]
    spans = np.convolve(delta, np.ones(12), mode="valid")
    _, a, b = max((spans[i] + spans[j], i, j) for j in range(12, len(spans)) for i in range(j - 11))
    idx = np.arange(len(delta))
    checks = dict(omit_2020_21=skill((origin > 2021) | (mature < 2020)),
                  omit_year_min=min(skill((origin > yr) | (mature < yr)) for yr in range(origin[0], mature[-1] + 1)),
                  omit_two=skill(~np.isin(idx, top)),
                  omit_blocks=skill(~np.isin(idx, [*range(a, a + 12), *range(b, b + 12)])))
    phases = [skill(dates % 3 == z) for z in range(3)]
    full = skill(slice(None))
    p6, p12 = (bootstrap(delta, length) for length in (6, 12))
    passed = (full >= 0.01 and 2 * wins > len(years) and min(checks.values()) > 0 and min(phases) > 0
              and 72 * max(p6, p12) <= 0.05)
    return dict(skill=full, p6=p6, p12=p12, winning_years=wins, phases=phases,
                top=[stamp(dates[i]) for i in top], blocks=[stamp(dates[a]), stamp(dates[b])],
                passed=passed, **checks)


def report(rows):
    dates = np.array([month(*map(int, row["origin"].split("-"))) for row in rows])
    years = len(set(dates // 12))
    counts = np.bincount(dates % 3, minlength=3).tolist()
    positive = sum(row["y"] for row in rows)
    losses = {key: np.array([(row[key] - row["y"]) ** 2 for row in rows]) for key in ("U", "S", "C", "H", "J", "T")}
    brier = {key: float(v.mean()) for key, v in losses.items()}
    tests = {key: compare(losses[key], losses["H"], dates) for key in ("S", "C", "J")}
    supported = len(rows) >= 120 and years >= 10 and min(positive, len(rows) - positive, *counts) >= 30
    passed = brier["H"] < min(brier["U"], brier["T"]) and all(test["passed"] for test in tests.values())
    return dict(n=len(rows), positive=positive, first=rows[0]["origin"], final=rows[-1]["origin"], years=years,
                phase_counts=counts, brier=brier, tests=tests,
                outcome=("HISTORICAL_LIMITED" if passed else "REJECTED") if supported else "BLOCKED")


if __name__ == "__main__":
    panel, source = vintages()
    rows = list(forecasts(panel))
    audit = dict(**report(rows), source=source)
    with (RAW / "review491.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    folder = ROOT / "r491"
    folder.mkdir(exist_ok=True)
    (folder / "independent.json").write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(audit)
