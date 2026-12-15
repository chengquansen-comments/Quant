"""US-PATH-DISTRIBUTION 1.1. Independent audit at fe07b73596eef1f3e87347185ecb18ad4b2cf337."""
import csv
import json
from math import log, log1p

import numpy as np

from review431 import SURVEY, END, RAW, ROOT, bootstrap, read_axis, stamp


MODELS = ("S", "C", "H", "now")
EPS = 1e-10


def momentum(rates):
    return (rates[-1] + rates[-2] - (rates[-3] + rates[-4])) / 2


def paths(axis):
    history, _, reference, _, survey = read_axis(axis)
    actual, predictions = {}, {}
    for q, levels in history.items():
        rates = [400 * log(b / a) for a, b in zip(levels, levels[1:])]
        actual[q] = momentum(rates)
        assert abs(actual[q]) >= EPS and np.sign(actual[q]) == reference[q]
        if q < SURVEY:
            continue
        avg = sum(rates) / 4
        poll = [100 * log1p(x / 100) for x in survey[q]]
        assumptions = ([0] * 3, [avg] * 3, poll, [poll[0], avg, avg])
        predictions[q] = np.array([[momentum(rates + tail[:step]) for step in (1, 2, 3)]
                                   for tail in assumptions])
    return actual, predictions


def event(samples, sign, h, tolerance):
    # Require strict agreement with the desired direction, even at exactly zero.
    pattern = np.array([1] * (h - 1) + [-1, -1])
    return np.all(samples * sign * pattern >= tolerance, axis=-1) if tolerance else (
        samples * sign * pattern > 0).all(axis=-1)


def evaluate(axis, data, h):
    actual, predictions = data
    origins = np.array([q for q in sorted(predictions)
                        if all(q + k in actual for k in range(1, h + 2))])
    mature = origins + h + 1
    assert origins[0] == SURVEY and mature[-1] <= END
    projected = np.array([predictions[q][:, :h + 1] for q in origins])
    realized = np.array([[actual[q + k] for k in range(1, h + 2)] for q in origins])
    residuals = realized[:, None, :] - projected
    signs = np.array([1 if actual[q] > 0 else -1 for q in origins])
    y = event(realized, signs[:, None], h, EPS).astype(int)
    assert np.array_equal(y, event(realized, signs[:, None], h, 0))
    rows = []
    changes = np.zeros(len(MODELS), dtype=int)
    for i, q in enumerate(origins):
        n = int(np.searchsorted(mature, q, side="left"))
        if n < 40:
            continue
        assert mature[n - 1] < q <= mature[n] <= mature[i] <= END
        # Keep each training origin's whole residual vector together for each model.
        draws = projected[i] + residuals[:n]
        hits = event(draws, signs[i], h, EPS).sum(axis=0)
        raw = event(draws, signs[i], h, 0).sum(axis=0)
        changes += hits != raw
        row = dict(origin=stamp(q), mature=stamp(mature[i]), last=stamp(mature[n - 1]),
                   n_train=n, axis=axis, h=h, y=int(y[i]), sign=int(signs[i]), U=float(y[:n].mean()))
        row.update(zip(MODELS, (hits + 0.5) / (n + 1)))
        rows.append(row)
    return rows, dict(zip(MODELS, changes.tolist()))


def summary(rows, changes):
    n = len(rows)
    years = np.array([int(r["origin"][:4]) for r in rows])
    final = np.array([int(r["mature"][:4]) for r in rows])
    year_set = set(years.tolist())
    count = [sum(r["y"] for r in rows if r["sign"] == d) for d in (-1, 1)]
    loss = {key: np.array([(r[key] - r["y"]) ** 2 for r in rows]) for key in ("U", *MODELS)}
    brier = {key: float(v.mean()) for key, v in loss.items()}
    tests = {}
    for name in ("S", "C"):
        delta = loss[name] - loss["H"]

        def gain(mask):
            return float(delta[mask].sum() / loss[name][mask].sum())

        best = np.argsort(-delta, kind="stable")[:2]
        blocks = np.convolve(delta, np.ones(4), mode="valid")
        _, a, b = max((blocks[a] + blocks[b], a, b) for b in range(4, len(blocks)) for a in range(b - 3))
        omit = [*range(a, a + 4), *range(b, b + 4)]
        major = sum(int(delta[years == t].sum() > 0) for t in year_set)
        checks = dict(through_1999=gain(years < 2000), from_2000=gain(years >= 2000),
                      omit_2020_21=gain((years > 2021) | (final < 2020)),
                      omit_year_min=min(gain((years > t) | (final < t)) for t in range(years[0], final[-1] + 1)),
                      omit_two=gain(~np.isin(np.arange(n), best)), omit_blocks=gain(~np.isin(np.arange(n), omit)))
        skill = gain(slice(None))
        p4, p12 = (bootstrap(delta, k) for k in (4, 12))
        tests[name] = dict(skill=skill, p4=p4, p12=p12, winning_years=major,
                           passed=(skill >= .01 and 2 * major > len(year_set) and min(checks.values()) > 0
                                   and max(p4, p12) * 16 <= .05), **checks)
    supported = n >= 100 and len(year_set) >= 20 and sum(count) >= 30 and min(count) >= 10
    passed = brier["H"] < brier["U"] and all(item["passed"] for item in tests.values())
    return dict(n=n, first=rows[0]["origin"], final=rows[-1]["origin"], years=len(year_set),
                positive=sum(count), from_negative=count[0], from_positive=count[1], brier=brier,
                against_now=1 - brier["H"] / brier["now"], tests=tests,
                changed_forecasts_without_tolerance=changes,
                outcome=("HISTORICAL_LIMITED" if passed else "REJECTED") if supported else "BLOCKED")


if __name__ == "__main__":
    output, audit = [], {}
    for axis in "gp":
        data = paths(axis)
        for horizon in (1, 2):
            rows, changes = evaluate(axis, data, horizon)
            output.extend(rows)
            audit[f"{axis}-{horizon}"] = summary(rows, changes)
    with (RAW / "review456.csv").open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
    folder = ROOT / "r456"
    folder.mkdir(exist_ok=True)
    (folder / "independent.json").write_text(json.dumps(audit, allow_nan=False, indent=2) + "\n", encoding="utf8")
    print(audit)
