"""US-HOUSING 1.2 independent check at 98bcb48496a289db401ea8f27103f1a7574731a2."""
import csv
import hashlib
import json
import math
from io import BytesIO

import numpy as np
import openpyxl

from review431 import ROOT, RAW, START, SURVEY, END, quarter, stamp, indexed, sheet, estimate, bootstrap


def housing():
    raw = (RAW / "starts704/hstartsMvMd.xlsx").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "310607fa94db44d6ce7b59fe10f75cdd741f45401cdf2c3e9b222f0601d30267":
        raise ValueError("Housing starts vintage hash mismatch")
    book = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True)
    try:
        header, *rows = book["hstarts"].values
    finally:
        book.close()
    panel = {}
    for m, row in enumerate(rows, 1947 * 12):
        assert row[0] == f"{m // 12}:{m % 12 + 1:02d}"
        panel[m] = row
    result = {}
    for col, name in enumerate(header[1:], 1):
        t = 1968 * 12 + col
        assert name == f"HSTARTS{t // 12 % 100:02d}M{t % 12 + 1}"
        if t % 3 != 2 or not SURVEY <= t // 3 <= END:
            continue
        values = [panel[m][col] for m in range(t - 6, t)]
        if any(not isinstance(v, (float, int)) or v <= 0 for v in values):
            continue
        result[t // 3] = 100 * math.log(sum(values[3:]) / sum(values[:3]))
    return result


def momentum(path, tab):
    header, *rows = sheet(path, tab)
    levels = dict(indexed(rows, quarter(1947, 1), END))
    answer = {}
    for q in range(SURVEY, END + 1):
        col = q - START + 1
        assert header[col] == tab + stamp(q)[2:]
        values = [levels[t][col] for t in range(q - 5, q)]
        if "#N/A" in values:
            continue
        assert min(values) > 0
        first, _, middle, _, last = values
        answer[q] = 100 * ((last / middle) ** 2 - (middle / first) ** 2)
    return answer


def inputs():
    survey = {}
    header, *rows = sheet("spf426/medianGrowth.xlsx", "RGDP")
    assert header[2:6] == ("drgdp2", "drgdp3", "drgdp4", "drgdp5")
    assert len(rows) == END - SURVEY + 2
    for q, row in enumerate(rows, SURVEY):
        assert quarter(*row[:2]) == q
        if q <= END:
            assert all(isinstance(row[k], (float, int)) for k in (2, 4, 5))
            survey[q] = (row[2], row[4], row[5])
    observations = sheet("routput_first_second_third.xlsx", "DATA")
    assert observations[4][:2] == ("Date", "First")
    first = {q: r[1] for q, r in indexed(observations[5:], START - 1, END)
             if isinstance(r[1], (int, float))}
    growth = momentum("ROUTPUTQvQd.xlsx", "ROUTPUT")
    prices = momentum("p414.xlsx", "P")
    return first, survey, growth, prices, housing()


def complete(first, survey, growth, prices, starts):
    # A revision compares two survey dates forecasting the same q+2 endpoint.
    for q in range(SURVEY, END - 2):
        if q - 1 not in first or q + 2 not in first or q - 1 not in survey:
            continue
        if any(q not in table for table in (survey, growth, prices, starts)):
            continue
        now, forecast, _ = survey[q]
        revision = forecast - survey[q - 1][2]
        yield q, first[q + 2], [first[q - 1], forecast, now, revision, growth[q], prices[q], starts[q]]


def predict(data):
    q, y, x = map(np.asarray, zip(*complete(*data)))
    assert np.all(np.diff(q) > 0) and np.isfinite(x).all() and np.isfinite(y).all()
    mature = q + 3
    for i, t in enumerate(q):
        keep = mature < t
        n = int(keep.sum())
        if n < 40:
            continue
        assert mature[n - 1] < t <= mature[n] <= mature[i] <= END
        record = dict(origin=stamp(t), mature=stamp(t+3), last=stamp(mature[n - 1]), n_train=n,
                      y=y[i], U=y[keep].mean())
        models = dict(S=[0, 1], C=list(range(6)), Sx=[0, 1, 6], Cx=list(range(7)))
        for label, cols in models.items():
            record[label] = estimate(x[keep][:, cols], y[keep], x[i, cols], binary=False)
        yield dict(**record, extra=x[i, 1])


def compare(key, q, errors):
    ext = key + "x"
    loss = errors[key] ** 2
    delta = loss - errors[ext] ** 2
    start = q // 4
    end = (q + 3) // 4
    years = set(start.tolist())
    wins = sum(int(delta[start == year].sum() > 0) for year in years)

    def skill(keep):
        return float(delta[keep].sum() / loss[keep].sum())

    top = np.argsort(-delta, kind="stable")[:2]
    spans = np.convolve(delta, np.ones(4), mode="valid")
    _, i, j = max((spans[i] + spans[j], i, j) for j in range(4, len(spans)) for i in range(j - 3))
    omit = [*range(i, i + 4), *range(j, j + 4)]
    idx = np.arange(len(q))
    diagnostics = dict(mae_gain=float(1 - errors[ext].sum() / errors[key].sum()),
                       through_1999=skill(start < 2000), from_2000=skill(start >= 2000),
                       omit_2020_21=skill((start > 2021) | (end < 2020)),
                       omit_year_min=min(skill((start > yr) | (end < yr)) for yr in range(start[0], end[-1] + 1)),
                       omit_two=skill(~np.isin(idx, top)), blocks=skill(~np.isin(idx, omit)))
    for ref in ("U", "extra"):
        for power, unit in ((1, "mae"), (2, "mse")):
            diagnostics[ref + "_" + unit] = float(1 - np.sum(errors[ext]**power) / np.sum(errors[ref]**power))
    phases = [skill((q - quarter(1970, 1)) % 3 == k) for k in range(3)]
    full = skill(slice(None))
    p4, p12 = (bootstrap(delta, k) for k in (4, 12))
    adj4, adj12 = (min(1., 72 * p) for p in (p4, p12))
    failures = [k for k, v in diagnostics.items() if v <= 0]
    failures += [f"phase_{k}" for k, value in enumerate(phases) if value <= 0]
    if full < .01:
        failures.append("skill")
    if 2 * wins <= len(years):
        failures.append("winning_years")
    failures += [k for k, v in (("adj4", adj4), ("adj12", adj12)) if v > .05]
    return dict(skill=full, p4=p4, p12=p12, adj4=adj4, adj12=adj12, winning_years=wins, phases=phases,
                top=[stamp(q[k]) for k in top], block_starts=[stamp(q[i]), stamp(q[j])],
                block_origins=[stamp(q[k]) for k in omit], failures=failures, passed=not failures, **diagnostics)


def report(rows):
    q = np.array([quarter(*map(int, r["origin"].split("Q"))) for r in rows])
    years = len(set(q // 4))
    errors = {k: np.abs([r[k] - r["y"] for r in rows]) for k in ("U", "extra", "S", "C", "Sx", "Cx")}
    tests = {k: compare(k, q, errors) for k in ("S", "C")}
    supported = len(rows) >= 100 and years >= 20
    passed = all(v["passed"] for v in tests.values())
    return dict(n=len(rows), years=years, first=rows[0]["origin"], final=rows[-1]["origin"], tests=tests,
                mse={k: float(np.mean(v**2)) for k, v in errors.items()},
                mae={k: float(np.mean(v)) for k, v in errors.items()},
                outcome=("REVIEW_ONLY" if passed else "REJECTED") if supported else "BLOCKED")


if __name__ == "__main__":
    data = inputs()
    rows = list(predict(data))
    audit = report(rows)
    with (RAW / "review718.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    folder = ROOT / "r718"
    folder.mkdir(exist_ok=True)
    (folder / "independent.json").write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(audit)
