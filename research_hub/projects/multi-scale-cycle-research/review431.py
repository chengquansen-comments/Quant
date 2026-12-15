"""Independent raw workbook reconstruction of freeze430.md, commit 4f37dc40d5b824eed2cad34010de7f8158a68015."""
import csv
import hashlib
import json
from io import BytesIO
from pathlib import Path

import numpy as np
import openpyxl

ROOT = Path(__file__).resolve().parent
RAW = ROOT / ".local"
# r414/inputs.json and r426/inputs.json at the frozen commit.
HASHES = {
    "ROUTPUTQvQd.xlsx": "f4713b7a4bdf718500b415ca8e0b55b624af1211daeb286a1703b07776003764",
    "p414.xlsx": "642b1be1c4aa3cca4ec56fb5c8969c75eca6a0986e5ba2313c50dd6aabf3d797",
    "spf426/medianGrowth.xlsx": "e832e1a10c4999d21da0c1425406b1338ef6e4cbca9d327491783e91a1705838",
    "spf426/p_first_second_third.xlsx": "8133f44ef91028eb1e5f0dac8318a5dce1c47d72beb0e838f1b97a923a2c17b8",
    "routput_first_second_third.xlsx": "0e93ba6e1d72960bfbe58392f457e6612a06546069527b60838ee31639cf4c92",
}


def sheet(filename, tab):
    raw = (RAW / filename).read_bytes()
    if hashlib.sha256(raw).hexdigest() != HASHES[filename]:
        raise ValueError(filename)
    book = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True)
    try:
        return list(book[tab].values)
    finally:
        book.close()


def quarter(year, season):
    assert int(year) == year and int(season) == season and 1 <= season <= 4
    return 4 * int(year) + int(season) - 1


def stamp(q):
    return f"{q // 4}Q{q % 4 + 1}"


START = quarter(1965, 4)
END = quarter(2026, 3)
SURVEY = quarter(1968, 4)
GAPS = {quarter(1995, 4), quarter(2025, 3), quarter(2025, 4)}


def indexed(rows, start, stop):
    assert len(rows) == stop - start + 1
    for q, row in enumerate(rows, start):
        assert row[0] == stamp(q).replace("Q", ":Q")
        yield q, row


def read_axis(axis):
    if axis == "g":
        path, tab, first_path, name = "ROUTPUTQvQd.xlsx", "ROUTPUT", "routput_first_second_third.xlsx", "RGDP"
    else:
        path, tab, first_path, name = "p414.xlsx", "P", "spf426/p_first_second_third.xlsx", "PGDP"
    header, *rows = sheet(path, tab)
    assert header[1:] == tuple(tab + stamp(q)[2:] for q in range(START, END + 2))
    levels = dict(indexed(rows, quarter(1947, 1), END))
    history, features, signs = {}, {}, {}
    for q in range(START, END + 1):
        # Every endpoint in a window must come from the same release.
        window = [levels[t][q - START + 1] for t in range(q - 5, q)]
        if q - 1 in GAPS:
            assert window[-1] == "#N/A"
            continue
        assert min(window) > 0
        history[q] = window
        prior = 100 * ((window[2] / window[0]) ** 2 - 1)
        recent = 100 * ((window[4] / window[2]) ** 2 - 1)
        change = recent - prior
        features[q] = (change, recent, prior)
        if change:
            signs[q] = 1 if change > 0 else -1
        elif q - 1 in signs:
            signs[q] = signs[q - 1]

    first = sheet(first_path, "DATA")
    assert first[4][:2] == ("Date", "First")
    actual = {}
    for q, row in indexed(first[5:], START - 1, END):
        if q in GAPS:
            assert row[1] == "#N/A"
        else:
            assert isinstance(row[1], (int, float))
            actual[q] = row[1]

    header, *rows = sheet("spf426/medianGrowth.xlsx", name)
    assert header[2:5] == tuple("d" + name.lower() + str(i) for i in (2, 3, 4))
    assert len(rows) == END + 2 - SURVEY
    survey = {}
    for q, row in enumerate(rows, SURVEY):
        assert quarter(*row[:2]) == q
        if q <= END:
            assert all(isinstance(x, (int, float)) and x > -100 for x in row[2:5])
            survey[q] = row[2:5]
    return history, features, signs, actual, survey


def extrapolate(window, forecast, h, flat=False):
    ratio = window[-1] / window[-2]
    values = window.copy()
    for rate in forecast:
        values.append(values[-1] * (ratio if flat else (1 + rate / 100) ** 0.25))
    growth = [(end / begin) ** 2 for begin, end in zip(values, values[2:])]
    changes = [100 * (b - a) for a, b in zip(growth, growth[2:])]
    # The original SPF rule uses raw signs. Flat continuation can create a plateau.
    path = [0 if flat and abs(x) < 1e-10 else int(np.sign(x)) for x in changes]
    return int(len(set(path[:h])) == 1 and path[h - 1] != path[h] == path[h + 1])


def cases(data, axis, h, binary):
    history, own, signs, first, survey = data[axis]
    other = data["p" if axis == "g" else "g"][1]
    # q+1 First for 2026Q2 is in the file, but is not mature until 2026Q4.
    for q in range(SURVEY + 1, END - h):
        if q not in own:
            continue
        now, nxt, _ = survey[q]
        added = [now, nxt, nxt - survey[q - 1][2]]
        change, recent, prior = own[q]
        if binary:
            if q - 1 not in own or any(t not in signs for t in range(q, q + h + 2)):
                continue
            path = [signs[t] for t in range(q, q + h + 2)]
            y = int(path == [path[0]] * h + [-path[0]] * 2)
            simple = [change, signs[q], int(change == 0)]
            full = simple + [own[q - 1][0], recent, prior]
            extra = dict(mechanical=extrapolate(history[q], survey[q], h),
                         flat=extrapolate(history[q], survey[q], h, flat=True))
        else:
            if q not in other or q - 1 not in first or q + 1 not in first:
                continue
            y = first[q + 1]
            simple = [first[q - 1], change]
            full = simple + [other[q][0], recent, other[q][1]]
            extra = dict(spf=nxt, hold=first[q - 1])
        yield q, y, dict(S=simple, C=full, Sx=simple + added, Cx=full + added), extra


def estimate(x, y, test, binary):
    # Solve ridge as augmented least squares, with a separate unpenalized intercept.
    center = x.mean(axis=0)
    scale = np.std(x, axis=0, ddof=0)
    scale = np.where(scale < 1e-12, 1.0, scale)
    z = (x - center) / scale
    n, p = z.shape
    penalty = np.diag([0] + [2] * p)
    design = np.vstack([np.column_stack([np.ones(n), z]), penalty[1:]])
    coef = np.linalg.lstsq(design, np.r_[y, np.zeros(p)], rcond=None)[0]
    pred = coef[0] + coef[1:] @ ((test - center) / scale)
    return float(np.clip(pred, 0.01, 0.99) if binary else pred)


def score(data, axis, h, binary):
    samples = list(cases(data, axis, h, binary))
    mature = np.array([q + h + 1 for q, *_ in samples])
    y = np.array([row[1] for row in samples], dtype=float)
    matrices = {model: np.array([row[2][model] for row in samples], dtype=float)
                for model in ("S", "C", "Sx", "Cx")}
    for i, (q, label, _, extra) in enumerate(samples):
        n = int(np.searchsorted(mature, q, side="left"))
        if n < 40 or (binary and min(np.bincount(y[:n].astype(int), minlength=2)) < 3):
            continue
        assert mature[n - 1] < q <= mature[n] <= mature[i] <= END
        record = dict(origin=stamp(q), mature=stamp(mature[i]), last=stamp(mature[n - 1]),
                      n_train=n, y=label, U=float(y[:n].mean()))
        for model, x in matrices.items():
            record[model] = estimate(x[:n], y[:n], x[i], binary)
        yield dict(**record, **extra, axis=axis, h=h)


def bootstrap(delta, length):
    rng = np.random.default_rng(20261214)
    n = len(delta)
    blocks = (n + length - 1) // length
    exceed = 0
    for start in range(0, 19999, 500):
        batch = min(500, 19999 - start)
        starts = rng.integers(n, size=(batch, blocks))
        indices = (starts[:, :, None] + np.arange(length)) % n
        means = delta[indices.reshape(batch, -1)[:, :n]].mean(axis=1)
        exceed += int((means >= 2 * delta.mean()).sum())
    return (1 + exceed) / 20000


def summarize(records, binary):
    actual = np.array([r["y"] for r in records])
    years = np.array([int(r["origin"][:4]) for r in records])
    candidate = "mechanical" if binary else "spf"
    primary = ("S", "C", "flat") if binary else ("S", "C", "Sx", "Cx")
    primary_loss = {}
    result = dict(n=len(records), first=records[0]["origin"], final=records[-1]["origin"],
                  years=len(set(years)), tests={}, loss={})
    models = ["U", "S", "C", "Sx", "Cx", candidate, "flat" if binary else "hold"]
    for model in models + (["zero"] if binary else []):
        pred = np.array([row.get(model, 0) for row in records])
        errors = pred - actual
        primary_loss[model] = errors ** 2
        stats = {"brier" if binary else "mse": float(primary_loss[model].mean())}
        if not binary:
            stats["mae"] = float(np.abs(errors).mean())
        elif model == candidate:
            stats.update(positive=int(actual.sum()), fp=int((errors == 1).sum()), fn=int((errors == -1).sum()))
        result["loss"][model] = stats
    for base in primary:
        ref = primary_loss[base]
        delta = ref - primary_loss[candidate]
        result["tests"][base] = dict(skill=float(delta.sum() / ref.sum()), gain=float(delta.mean()),
                                     p4=bootstrap(delta, 4), p12=bootstrap(delta, 12))
    return result


def main():
    data = {axis: read_axis(axis) for axis in "gp"}
    for run in (430, 431):
        rows, report = [], {}
        for axis in "gp":
            for h in range(1, 2 + int(run == 431)):
                scored = list(score(data, axis, h, run == 431))
                rows.extend(scored)
                report[f"{axis}-{h}"] = summarize(scored, run == 431)
        with (RAW / f"review{run}.csv").open("w", encoding="utf8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        folder = ROOT / f"r{run}"
        folder.mkdir(exist_ok=True)
        (folder / "independent.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8")
        for key, result in report.items():
            print(run, key, result["n"], result["first"], result["final"], result["tests"])


if __name__ == "__main__":
    main()
