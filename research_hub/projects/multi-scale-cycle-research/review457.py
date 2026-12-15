"""US-ROLL-CARRY 1.0 independent audit, 5d6036cc97c171b631663581cba9899dccb7afe5."""
import csv
import json
from math import log

import numpy as np

from review431 import END, RAW, ROOT, SURVEY, bootstrap, estimate, read_axis, stamp
from review456 import evaluate, paths


def features(axis):
    history = read_axis(axis)[0]
    outputs = {}
    for q, levels in history.items():
        if q < SURVEY:
            continue
        increments = [400 * log(b / a) for a, b in zip(levels, levels[1:])]
        a, b, c, d = increments
        momentum = (c + d - a - b) / 2
        sign = int(np.sign(momentum))
        assert sign != 0
        outputs[q] = ([momentum, sign], [a, b, c, d, sign, a*sign, b*sign, c*sign, d*sign])
    return outputs


def combine(axis, h, inputs, history):
    # Rebuild residual forecasts and compare training membership and y independently.
    forecasts, _ = evaluate(axis, history, h)
    samples = []
    for q in range(SURVEY, END - h):
        if not all(t in inputs for t in range(q, q + h + 2)):
            continue
        directions = [inputs[t][0][1] for t in range(q, q + h + 2)]
        sign = directions[0]
        target = int(directions == [sign] * h + [-sign, -sign])
        samples.append((q, target, *inputs[q]))
    assert samples[0][0] == SURVEY
    q, y, B, F = map(np.array, zip(*samples))
    released = q + h + 1
    assert released.max() <= END
    out = []
    for i, origin in enumerate(q):
        train = released < origin
        n = int(train.sum())
        if n < 40:
            continue
        ref = forecasts[len(out)]
        assert (ref["origin"], ref["mature"], ref["last"], ref["n_train"]) == (
            stamp(origin), stamp(released[i]), stamp(released[train][-1]), n)
        assert (ref["y"], ref["sign"], ref["U"]) == (y[i], B[i, 1], y[train].mean())
        row = {k: ref[k] for k in "origin mature last n_train axis h y sign U S C".split()}
        row["B"] = estimate(B[train], y[train], B[i], binary=True)
        row["F"] = estimate(F[train], y[train], F[i], binary=True)
        out.append(row)
    assert len(out) == len(forecasts)
    return out


def paired(candidate_loss, reference, origin, mature):
    delta = reference - candidate_loss

    def skill(keep):
        return float(delta[keep].sum() / reference[keep].sum())

    years = set(origin.tolist())
    positive = sum(int(delta[origin == t].sum() > 0) for t in years)
    blocks = np.convolve(delta, np.ones(4), mode="valid")
    _, i, j = max((blocks[i] + blocks[j], i, j)
                  for j in range(4, len(blocks)) for i in range(j - 3))
    index = np.arange(len(origin))
    best = np.argsort(-delta, kind="stable")[:2]
    tests = dict(through_1999=skill(origin < 2000), from_2000=skill(origin >= 2000),
                 omit_2020_21=skill((mature < 2020) | (origin > 2021)),
                 omit_year_min=min(skill((mature < yr) | (origin > yr))
                                   for yr in range(origin[0], mature[-1] + 1)),
                 omit_two=skill(~np.isin(index, best)),
                 omit_blocks=skill(~np.isin(index, [*range(i, i+4), *range(j, j+4)])))
    p4, p12 = (bootstrap(delta, size) for size in (4, 12))
    total = skill(slice(None))
    passed = (total >= 0.01 and 2 * positive > len(years) and min(tests.values()) > 0
              and max(p4, p12) * 32 <= 0.05)
    return dict(skill=total, p4=p4, p12=p12, winning_years=positive, passed=passed, **tests)


def report(rows, candidate):
    origin = np.array([int(r["origin"][:4]) for r in rows])
    mature = np.array([int(r["mature"][:4]) for r in rows])
    years = len(set(origin))
    counts = [sum(r["y"] for r in rows if r["sign"] == s) for s in (-1, 1)]
    supported = len(rows) >= 100 and years >= 20 and sum(counts) >= 30 and min(counts) >= 10
    losses = {key: np.array([(row[key] - row["y"]) ** 2 for row in rows]) for key in ("U", "B", "F", candidate)}
    brier = {key: float(v.mean()) for key, v in losses.items()}
    checks = {key: paired(losses[candidate], losses[key], origin, mature) for key in ("B", "F")}
    passed = brier[candidate] < brier["U"] and all(test["passed"] for test in checks.values())
    return dict(n=len(rows), first=rows[0]["origin"], final=rows[-1]["origin"], years=years,
                positive=sum(counts), from_negative=counts[0], from_positive=counts[1],
                tests=checks, brier=brier,
                outcome=("HISTORICAL_LIMITED" if passed else "REJECTED") if supported else "BLOCKED")


if __name__ == "__main__":
    output, audit = [], {}
    for axis in "gp":
        inputs, history = features(axis), paths(axis)
        for h in (1, 2):
            rows = combine(axis, h, inputs, history)
            output.extend(rows)
            for candidate in ("S", "C"):
                key = f"{axis}-{h}-{candidate}"
                summary = report(rows, candidate)
                audit[key] = summary
                print(key, summary["n"], summary["outcome"],
                      [(base, v["skill"], v["p4"], v["p12"], v["passed"]) for base, v in summary["tests"].items()])
    with (RAW / "review457.csv").open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
    folder = ROOT / "r457"
    folder.mkdir(exist_ok=True)
    (folder / "independent.json").write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf8")
