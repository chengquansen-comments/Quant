"""US-COMPONENTS 1.1. Independent review of feda4e159d97330499414a2a4d5f9e600709e66c."""
import csv
import hashlib
import json
from io import BytesIO

import numpy as np
import openpyxl

from review431 import RAW, ROOT, END, START, SURVEY, indexed, quarter, stamp, bootstrap, estimate


def releases():
    # Only the raw input identifier and hash are used from the source register.
    with (ROOT / "r584/editions.csv").open(encoding="utf8") as stream:
        item, = (row for row in csv.DictReader(stream) if row["id"] == "rcon")
    assert item["filename"].lower() == "rconqvqd.xlsx"
    blob = (RAW / "spf426" / item["filename"]).read_bytes()
    if hashlib.sha256(blob).hexdigest() != item["hash"] or item["hash"] != (
            "66d46bad3d1c64eb91514c21f18a46f3aefb661c2d0333edf8789b7c4f41c49b"):
        raise ValueError("RCON hash mismatch")
    book = openpyxl.load_workbook(BytesIO(blob), read_only=True, data_only=True)
    try:
        header, *rows = book["RCON"].values
    finally:
        book.close()
    assert header[1:] == tuple("RCON" + stamp(t)[2:] for t in range(START, END + 2))
    levels = dict(indexed(rows, quarter(1947, 1), END))
    history = {}
    for t in range(SURVEY, END + 1):
        vintage = [levels[j][1 + t - START] for j in range(t - 5, t)]
        if "#N/A" in vintage:
            continue
        assert min(vintage) > 0
        a, b, c, d = np.diff(np.log(vintage)) * 400
        momentum = (c + d - a - b) / 2
        assert abs(momentum) >= 1e-10
        side = 1 if momentum > 0 else -1
        history[t] = (momentum, side, [a, b, c, d, side, side*a, side*b, side*c, side*d],
                      [(d-b-c)/2, -(c+d)/2, -d/2])
    return history


def logistic(x, y, test):
    center = x.mean(axis=0)
    sd = x.std(axis=0)
    sd[sd < 1e-12] = 1
    z = np.column_stack([np.ones(len(x)), (x - center) / sd])
    b = np.zeros(z.shape[1])
    penalty = np.diag([0] + [4] * x.shape[1])
    for _ in range(60):
        p = np.exp(-np.logaddexp(0, -(z @ b)))
        gradient = z.T @ (p - y) + penalty @ b
        if np.max(np.abs(gradient)) < 1e-11:
            eta = b[0] + (test - center) / sd @ b[1:]
            return float(np.exp(-np.logaddexp(0, -eta)))
        hessian = z.T @ ((p * (1 - p))[:, None] * z) + penalty
        step = np.linalg.solve(hessian, gradient)
        b -= step / max(1., np.max(np.abs(z @ step)))
    raise ArithmeticError("Logistic fit did not converge")


def probability(draws, side):
    correct = (draws * np.array([side, -side, -side]) >= 1e-10).all(axis=1)
    return (int(correct.sum()) + .5) / (len(draws) + 1)


def forecasts(history):
    t = np.array([q for q in sorted(history) if all(q + k in history for k in range(1, 4))])
    b = np.array([history[q][:2] for q in t])
    f = np.array([history[q][2] for q in t])
    zero = np.array([history[q][3] for q in t])
    actual = np.array([[history[q + k][0] for k in range(1, 4)] for q in t])
    residual = actual - zero
    y = np.array([int([history[q+k][1] for k in (1, 2, 3)] == [history[q][1], -history[q][1], -history[q][1]])
                  for q in t])
    normal = np.random.default_rng(20261216).standard_normal((32768, 3))
    for i, q in enumerate(t):
        keep = t + 3 < q
        n = int(keep.sum())
        if n < 40:
            continue
        assert t[n-1] + 3 < q <= t[n] + 3 <= q + 3 <= END
        side = history[q][1]
        sample = residual[keep]
        mu = sample.mean(axis=0)
        dif = sample - mu
        chol = np.linalg.cholesky(dif.T @ dif / n)
        simulated = normal @ chol.T + mu
        labels = y[keep]
        yield dict(origin=stamp(q), mature=stamp(q+3), last=stamp(t[n-1]+3), n_train=n, side=side,
                   y=int(y[i]), U=float(labels.mean()), S=probability(sample + zero[i], side),
                   F=estimate(f[keep], labels, f[i], True), B=estimate(b[keep], labels, b[i], True),
                   logistic=logistic(f[keep], labels, f[i]), gaussian=probability(simulated + zero[i], side))


def comparison(loss, s, q):
    delta = loss - s
    start = q // 4
    end = (q + 3) // 4
    years = set(start.tolist())
    wins = sum(int(delta[start == yr].sum() > 0) for yr in years)

    def gain(mask):
        return float(delta[mask].sum() / loss[mask].sum())

    top = np.argsort(-delta, kind="stable")[:2]
    blocks = np.convolve(delta, np.ones(4), mode="valid")
    _, i, j = max((blocks[i] + blocks[j], i, j) for j in range(4, len(blocks)) for i in range(j - 3))
    idx = np.arange(len(q))
    updates = dict(through_1999=gain(start < 2000), from_2000=gain(start >= 2000),
                   omit_year_min=min(gain((start > yr) | (end < yr)) for yr in range(start[0], end[-1] + 1)),
                   omit_2020_21=gain((start > 2021) | (end < 2020)), omit_two=gain(~np.isin(idx, top)),
                   omit_blocks=gain(~np.isin(idx, [*range(i, i+4), *range(j, j+4)])))
    phases = [gain((q - quarter(1970, 1)) % 3 == k) for k in range(3)]
    p4, p12 = (bootstrap(delta, length) for length in (4, 12))
    total = gain(slice(None))
    passed = (total >= .01 and 2 * wins > len(years) and min(updates.values()) > 0
              and min(phases) > 0 and 72 * max(p4, p12) <= .05)
    return dict(skill=total, p4=p4, p12=p12, winning_years=wins, phases=phases, passed=passed, **updates)


def report(rows):
    q = np.array([quarter(*map(int, r["origin"].split("Q"))) for r in rows])
    years = len(set(q // 4))
    counts = [sum(r["y"] for r in rows if r["side"] == d) for d in (-1, 1)]
    models = ("B", "F", "logistic", "gaussian")
    loss = {k: np.array([(r[k] - r["y"]) ** 2 for r in rows]) for k in (*models, "U", "S")}
    brier = {k: float(v.mean()) for k, v in loss.items()}
    tests = {k: comparison(loss[k], loss["S"], q) for k in models}
    supported = (len(rows) >= 100 and years >= 20 and min(counts) >= 10
                 and min(sum(counts), len(rows) - sum(counts)) >= 30)
    passed = brier["S"] < brier["U"] and all(v["passed"] for v in tests.values())
    return dict(n=len(rows), years=years, first=rows[0]["origin"], final=rows[-1]["origin"],
                positive=sum(counts), from_negative=counts[0], from_positive=counts[1],
                tests=tests, brier=brier,
                outcome=("HISTORICAL_LIMITED" if passed else "REJECTED") if supported else "BLOCKED")


if __name__ == "__main__":
    history = releases()
    rows = list(forecasts(history))
    audit = dict(**report(rows), missing=[stamp(t) for t in range(SURVEY, END+1) if t not in history])
    with (RAW / "review592.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    folder = ROOT / "r592"
    folder.mkdir(exist_ok=True)
    (folder / "independent.json").write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(audit)
