"""US-ROLL-NULL 1.1. Independent case-by-case reconstruction at d9421bf73fda180e4e68274e2fd17ba90aa73ba6."""
import csv
import hashlib
import json
from io import BytesIO

import numpy as np
import openpyxl

from review431 import ROOT, RAW, START, END, SURVEY, indexed, quarter, stamp, estimate

SEED = 20261216
EPS = 1e-10
SPECIFIED = {0, 1, 2, 5, 25, 99, 500, 998}
T = END - SURVEY + 1


def observations():
    # Only the ROUTPUT workbook is needed here. No survey or forecast files.
    raw = (RAW / "ROUTPUTQvQd.xlsx").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "f4713b7a4bdf718500b415ca8e0b55b624af1211daeb286a1703b07776003764":
        raise ValueError("ROUTPUT hash mismatch")
    book = openpyxl.load_workbook(BytesIO(raw), data_only=True, read_only=True)
    try:
        header, *body = book["ROUTPUT"].values
    finally:
        book.close()
    assert header[1:] == tuple("ROUTPUT" + stamp(q)[2:] for q in range(START, END + 2))
    history = dict(indexed(body, quarter(1947, 1), END))
    values, complete = [], []
    for q in range(SURVEY, END + 1):
        vintage = [history[s][q - START + 1] for s in range(q - 5, q)]
        complete.append("#N/A" not in vintage)
        if complete[-1]:
            assert min(vintage) > 0
            values.append(400 * np.log(vintage[-1] / vintage[-2]))
    assert T == 232 and len(values) == 229
    return np.asarray(values), complete


def run_case(draw, valid, disjoint):
    # Reconstruct each simulated edition, retaining all calendar positions, including gaps.
    quarters = [draw[j:j + 4] for j in range(T)]
    m = [d if disjoint else (c + d - a - b) / 2 for a, b, c, d in quarters]
    path = []
    for j in range(T - 3):
        if not all(valid[j:j + 4]) or abs(m[j]) < EPS:
            continue
        direction = 1 if m[j] > 0 else -1
        a, b, c, d = quarters[j]
        known = [0., 0., 0.] if disjoint else [(d - b - c) / 2, -(c + d) / 2, -d / 2]
        future = np.array(m[j+1:j+4])
        reversed_twice = (direction * future[0] > EPS and direction * future[1] < -EPS
                          and direction * future[2] < -EPS)
        path.append((j, int(reversed_twice), direction, known, future - known, [m[j], direction],
                     [a, b, c, d, direction, a*direction, b*direction, c*direction, d*direction]))
    origins, y, sides, known, errors, simple, full = map(np.asarray, zip(*path))
    scored, predictions = [], []
    for i, j in enumerate(origins):
        released = origins + 3 < j
        n = int(released.sum())
        if n < 40:
            continue
        assert origins[n-1] + 3 < j <= origins[n] + 3
        labels = y[released]
        draws = (errors[released] + known[i]) * sides[i]
        hit = (draws[:, 0] > EPS) & (draws[:, 1] < -EPS) & (draws[:, 2] < -EPS)
        s = (hit.sum() + 0.5) / (n + 1)
        b = estimate(simple[released], labels, simple[i], binary=True)
        f = estimate(full[released], labels, full[i], binary=True)
        predictions.append((s, labels.mean(), b, f))
        scored.append(y[i])
    losses = (np.array(predictions) - np.asarray(scored)[:, None]) ** 2
    return dict(n=len(scored), hits=int(sum(scored)), **dict(zip(("S", "U", "B", "F"), losses.mean(axis=0))))


def replicate():
    pool, valid = observations()
    audit = dict(seed=SEED, editions=T, complete=sum(valid),
                 gaps=[stamp(SURVEY+j) for j, ok in enumerate(valid) if not ok], required=sorted(SPECIFIED),
                 method="Scan every simulated edition for zeros. Fit each selected path separately using "
                        "strictly matured labels and augmented least squares for ridge.",
                 generators={})
    rows = []
    for mode in ("normal", "empirical", "no_overlap"):
        rng = np.random.default_rng(SEED)
        size = (999, T + 3)
        matrix = rng.choice(pool, size=size, replace=True) if mode == "empirical" else rng.standard_normal(size)
        # Include even zero values in unusable editions in the independent screening.
        a, b, c, d = (matrix[:, k:k + T] for k in range(4))
        moments = d if mode == "no_overlap" else ((c + d) - (a + b)) / 2
        cases, dates = np.where(np.abs(moments) < EPS)
        zeros = {}
        for idx, j in zip(cases.tolist(), dates.tolist()):
            zeros.setdefault(idx, []).append(stamp(SURVEY+j))
        selected = sorted(SPECIFIED.union(zeros))
        for idx in selected:
            score = run_case(matrix[idx], valid, mode == "no_overlap")
            rows.append(dict(generator=mode, idx=idx, **score))
        audit["generators"][mode] = dict(scanned=len(matrix), zero_editions=zeros, evaluated=selected, n=len(selected))
    audit["n"] = len(rows)
    return rows, audit


if __name__ == "__main__":
    rows, audit = replicate()
    with (RAW / "review615.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    folder = ROOT / "r615"
    folder.mkdir(exist_ok=True)
    (folder / "independent.json").write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(audit)
