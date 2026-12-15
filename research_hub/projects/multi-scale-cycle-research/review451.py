"""US-SPF-WIDTH 1.1 independent check, frozen at 0f6d2d120dfda8137977e96be248a03cffec20c5."""
import csv
import hashlib
import json
from io import BytesIO
from math import log1p

import numpy as np
import openpyxl

from review431 import END, RAW, ROOT, SURVEY, bootstrap, estimate, read_axis, stamp


def widths(axis):
    label, digest = {
        "g": ("RGDP", "1aa0ea3360f5682e5d26c0e042400f45b28f0d9c76ea95013d26b353e7cfc3dd"),
        "p": ("PGDP", "002359ff40ca4c6c7373b6342dcfb0902a4790ebafd52de421bca11178f5b97a"),
    }[axis]
    raw = (RAW / "spf426" / f"Dispersion_{label}.xlsx").read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(label)
    book = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True)
    try:
        rows = list(book["D2"].values)
    finally:
        book.close()
    assert rows[1][0] == "Units: Annualized Percentage Points"
    assert rows[9][4:7] == tuple(label + s + "_D2(T+1)" for s in ("_P25", "_P75", ""))
    assert len(rows[10:]) == END + 2 - SURVEY
    answer = {}
    for q, row in enumerate(rows[10:], SURVEY):
        assert stamp(q) == row[0]
        lower, upper, spread = row[4:7]
        assert spread >= 0 and abs(upper - lower - spread) < 0.000201
        if q <= END:
            answer[q] = spread
    return answer


def panel(axis):
    _, state, _, first, survey = read_axis(axis)
    d2 = widths(axis)
    assert survey.keys() == d2.keys()
    # A label enters this dictionary at its release quarter, not the forecast date.
    known = {q + 2: log1p(abs(first[q + 1] - row[1]))
             for q, row in survey.items() if q + 2 <= END and q + 1 in first}
    for q in sorted(survey):
        if q not in state or q + 2 not in known:
            continue
        if not all(t in known for t in range(q - 3, q + 1)):
            continue
        past = [known[t] for t in range(q - 3, q + 1)]
        assert past[-1] == log1p(abs(first[q - 1] - survey[q - 2][1]))
        yield q, known[q + 2], [past[-1], sum(past) / 4, *survey[q][:2], state[q][0], d2[q]]


def forecasts(axis):
    q, target, inputs = map(np.array, zip(*panel(axis)))
    columns = dict(S=[0], C=[0, 1, 2, 3, 4], Sx=[0, 5], Cx=[0, 1, 2, 3, 4, 5], W=[5])
    for i, origin in enumerate(q):
        train = q + 2 < origin
        n = int(train.sum())
        if n < 40:
            continue
        last = q[train][-1] + 2
        assert last < origin <= q[n] + 2 and origin + 2 <= END
        y = target[train]
        row = dict(origin=stamp(origin), mature=stamp(origin + 2), last=stamp(last),
                   n_train=n, y=target[i], U=y.mean())
        for key, indices in columns.items():
            row[key] = estimate(inputs[train][:, indices], y, inputs[i, indices], binary=False)
        yield dict(**row, A=inputs[i, 1], axis=axis)


def verify(rows):
    n = len(rows)
    year = np.array([int(r["origin"][:4]) for r in rows])
    mature = np.array([int(r["mature"][:4]) for r in rows])
    years = sorted(set(year.tolist()))
    models = ("U", "S", "C", "Sx", "Cx", "W", "A")
    error = {k: np.abs([r[k] - r["y"] for r in rows]) for k in models}
    mse = {k: float((v**2).mean()) for k, v in error.items()}
    mae = {k: float(v.mean()) for k, v in error.items()}
    tests = {}
    for base in ("S", "C"):
        alt = base + "x"
        delta = error[base] ** 2 - error[alt] ** 2

        def skill(keep):
            return float(delta[keep].sum() / (error[base][keep] ** 2).sum())

        top = np.argsort(-delta, kind="stable")[:2]
        blocks = np.convolve(delta, np.ones(4), mode="valid")
        _, i, j = max((blocks[i] + blocks[j], i, j)
                      for j in range(4, len(blocks)) for i in range(j - 3))
        drop = [*range(i, i + 4), *range(j, j + 4)]
        by_year = sum(int(delta[year == y].sum() > 0) for y in years)
        worst = min(skill((year > y) | (mature < y)) for y in range(years[0], int(mature.max()) + 1))
        p4, p12 = (bootstrap(delta, length) for length in (4, 12))
        check = dict(skill=skill(slice(None)), p4=p4, p12=p12,
                     mae_skill=1 - mae[alt] / mae[base], winning_years=by_year,
                     through_1999=skill(year < 2000), from_2000=skill(year >= 2000),
                     min_leave_year=worst, exclude_2020_21=skill((year > 2021) | (mature < 2020)),
                     top={rows[t]["origin"]: float(delta[t]) for t in top},
                     trim_two=skill(~np.isin(np.arange(n), top)),
                     block_origins=[rows[t]["origin"] for t in drop],
                     trim_blocks=skill(~np.isin(np.arange(n), drop)))
        check["passed"] = (check["skill"] >= 0.01 and check["mae_skill"] > 0
                           and mse[alt] < mse["U"] and mae[alt] < mae["U"]
                           and 2 * by_year > len(years) and worst > 0 and check["exclude_2020_21"] > 0
                           and check["trim_two"] > 0 and check["trim_blocks"] > 0 and max(p4, p12) * 92 <= 0.05)
        tests[base] = check
    status = "HISTORICAL_LIMITED" if all(t["passed"] for t in tests.values()) else "REJECTED"
    return dict(n=n, first=rows[0]["origin"], final=rows[-1]["origin"], years=len(years), tests=tests,
                mse=mse, mae=mae, outcome="BLOCKED" if n < 100 or len(years) < 20 else status)


if __name__ == "__main__":
    output, audit = [], {}
    for axis in "gp":
        rows = list(forecasts(axis))
        output.extend(rows)
        audit[axis] = verify(rows)
    with (RAW / "review451.csv").open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
    folder = ROOT / "r451"
    folder.mkdir(exist_ok=True)
    (folder / "independent.json").write_text(json.dumps(audit, allow_nan=False, indent=2) + "\n", encoding="utf8")
    print(audit)
