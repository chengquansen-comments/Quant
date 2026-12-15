"""US-ROLL-CALIBRATION 1.0 independent audit at f7ef62d027b3fc76a6f0827abc9311c8504bcef8."""
import csv
import json

import numpy as np

from review431 import RAW, ROOT, bootstrap, quarter, stamp
from review456 import paths
from review457 import combine, features


def sigmoid(x):
    return np.exp(-np.logaddexp(0., -x))


def predict(logits, y, test, slope):
    # Treat the original logit as an offset. A zero slope correction means unit slope.
    x = np.column_stack([np.ones(len(y)), logits])[:, :1 + int(slope)]
    beta = np.zeros(x.shape[1])
    for _ in range(40):
        p = sigmoid(logits + x @ beta)
        gradient = x.T @ (p - y) + 4 * beta
        if np.max(np.abs(gradient)) < 1e-12:
            return float(sigmoid(test + np.array([1., test])[:len(beta)] @ beta))
        curvature = x.T @ ((p * (1 - p))[:, None] * x) + 4 * np.eye(len(beta))
        step = np.linalg.solve(curvature, gradient)
        # Limit the initial movement on steep logits when stress-testing inverted labels.
        beta -= step / max(1., np.max(np.abs(x @ step)))
    raise ArithmeticError("Unconverged logistic correction")


def source():
    return combine("g", 2, features("g"), paths("g"))


def num(key):
    year, season = key.split("Q")
    return quarter(int(year), int(season))


def calibrate(history):
    assert len(history) == 178
    q = np.array([num(row["origin"]) for row in history])
    assert np.all(np.diff(q) > 0)
    assert all(stamp(t + 3) == row["mature"] for t, row in zip(q, history))
    y = np.array([row["y"] for row in history])
    score = np.array([row["S"] for row in history])
    assert np.all((0 < score) & (score < 1))
    logits = np.log(score) - np.log1p(-score)
    for i, row in enumerate(history):
        keep = q + 3 < q[i]
        n = int(keep.sum())
        if n < 40:
            continue
        assert q[n - 1] + 3 < q[i] <= q[n] + 3
        yield dict(origin=row["origin"], last=stamp(q[n - 1] + 3), n=n, y=row["y"],
                   S=row["S"], F=row["F"], U=float(y[keep].mean()),
                   intercept=predict(logits[keep], y[keep], logits[i], False),
                   scale=predict(logits[keep], y[keep], logits[i], True))


def compare(base, candidate, origin, mature, losses, logs):
    reference = losses[base]
    delta = reference - losses[candidate]

    def gain(keep):
        return float(delta[keep].sum() / reference[keep].sum())

    years = set(origin.tolist())
    wins = sum(int(delta[origin == year].sum() > 0) for year in years)
    spans = np.convolve(delta, np.ones(4), mode="valid")
    _, a, b = max((spans[i] + spans[j], i, j) for j in range(4, len(spans)) for i in range(j - 3))
    drop = [*range(a, a + 4), *range(b, b + 4)]
    idx = np.arange(len(delta))
    top = np.argsort(-delta, kind="stable")[:2]
    checks = dict(through_1999=gain(origin < 2000), from_2000=gain(origin >= 2000),
                  omit_year_min=min(gain((origin > yr) | (mature < yr)) for yr in range(origin[0], mature[-1] + 1)),
                  omit_2020_21=gain((origin > 2021) | (mature < 2020)),
                  omit_two=gain(~np.isin(idx, top)), omit_blocks=gain(~np.isin(idx, drop)))
    p4, p12 = (bootstrap(delta, size) for size in (4, 12))
    full = gain(slice(None))
    passed = (full >= 0.01 and logs[candidate] < logs[base] and wins * 2 > len(years)
              and min(checks.values()) > 0 and max(p4, p12) * 8 <= 0.05)
    return dict(skill=full, p4=p4, p12=p12, winning_years=wins, passed=passed, **checks)


def report(rows, candidate):
    q = np.array([num(row["origin"]) for row in rows])
    y = np.array([row["y"] for row in rows])
    years = len(set(q // 4))
    losses, logs = {}, {}
    for name in ("S", "F", "U", candidate):
        pred = np.array([row[name] for row in rows])
        losses[name] = (pred - y) ** 2
        prob = pred.clip(1e-8, 1 - 1e-8)
        logs[name] = float(-np.log(np.where(y == 1, prob, 1 - prob)).mean())
    brier = {name: float(v.mean()) for name, v in losses.items()}
    tests = {base: compare(base, candidate, q // 4, (q + 3) // 4, losses, logs) for base in ("S", "F")}
    supported = len(rows) >= 100 and years >= 20 and y.sum() >= 30
    passed = (brier[candidate] < brier["U"] and logs[candidate] < logs["U"]
              and all(v["passed"] for v in tests.values()))
    return dict(n=len(rows), positive=int(y.sum()), years=years, first=rows[0]["origin"], final=rows[-1]["origin"],
                brier=brier, logloss=logs, tests=tests,
                outcome=("HISTORICAL_LIMITED" if passed else "REJECTED") if supported else "BLOCKED")


if __name__ == "__main__":
    rows = list(calibrate(source()))
    audit = {key: report(rows, key) for key in ("intercept", "scale")}
    with (RAW / "review484.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    folder = ROOT / "r484"
    folder.mkdir(exist_ok=True)
    (folder / "independent.json").write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(audit)
