"""US-SPF-TURN-TIMING 1.1. Independent raw-workbook audit at 1fe3f4bc524ff18e386eeb010fb4984dcb892b9b."""
import csv
import json
import math

import numpy as np

from review431 import END, START, SURVEY, RAW, ROOT, bootstrap, estimate, indexed, quarter, sheet, stamp


def read():
    header, *rows = sheet("ROUTPUTQvQd.xlsx", "ROUTPUT")
    levels = dict(indexed(rows, quarter(1947, 1), END))
    vintages = {}
    for v in range(SURVEY, END + 1):
        col = v - START + 1
        assert header[col] == "ROUTPUT" + stamp(v)[2:]
        vintages[v] = [levels[t][col] for t in range(v - 7, v)]

    names, *rows = sheet("spf426/medianGrowth.xlsx", "RGDP")
    assert names == ("YEAR", "QUARTER", "drgdp2", "drgdp3", "drgdp4", "drgdp5", "drgdp6")
    assert len(rows) == END + 2 - SURVEY
    survey = {}
    for v, (year, season, *forecasts) in enumerate(rows, SURVEY):
        assert quarter(year, season) == v
        if v <= END and "#N/A" not in forecasts:
            survey[v] = [25 * math.log1p(rate / 100) for rate in forecasts]
    return vintages, survey


def valid(values):
    return all(isinstance(x, (int, float)) and x > 0 for x in values)


def direction(delta):
    value = round(delta, 10)
    return int(value > 0) - int(value < 0)


def growth(levels):
    return [100 * math.log(b / a) for a, b in zip(levels, levels[1:])]


def clock(vintages):
    # Build the full release history before inspecting survey or outcome completeness.
    state = previous = age = 0
    states, events = {}, {}
    for v in range(SURVEY, END + 1):
        levels = vintages[v][:6]
        if not valid(levels):
            state = previous = age = 0
            continue
        rates = growth(levels)
        reading = direction(rates[-1] - rates[0])
        if reading and reading == previous and reading != state:
            if state:
                events[v] = v - 3
            state, age = reading, 1
        elif state:
            age += 1
        states[v] = (state, age, reading)
        previous = reading
    return states, events


def flags(recent, projection, current, pending):
    # The first simulated endpoint is q-1. The first quarter of its two-quarter pair is q-2.
    path = recent + projection
    for j in range(6):
        new = direction(path[j+4] - path[j])
        if pending == new == -current:
            return [int(j >= 3), int(j < 3)]
        pending = new
    return [0, 0]


def samples(vintages, survey):
    states, events = clock(vintages)
    for q in range(SURVEY, END - 5):
        if q not in states or not states[q][0] or q not in survey or not valid(vintages[q][1:]):
            continue
        if not all(v in states for v in range(q+1, q+7)):
            continue
        current, age, pending = states[q]
        actual = growth(vintages[q][1:])
        spf = survey[q]
        mean = sum(actual[1:]) / 4
        flat = flags(actual, [mean] * 5, current, pending)
        now = flags(actual, [spf[0]] * 5, current, pending)
        full = flags(actual, spf, current, pending)
        features = [current, math.log1p(age), *flat, *now, *actual[1:], spf[0], *full]
        first = next((events[v] for v in range(q + 1, q + 7) if v in events), None)
        y = int(first is not None and q < first <= q + 3)
        yield q, y, features, "" if first is None else stamp(first)


def forecasts(vintages, survey):
    q, y, x, target = map(np.asarray, zip(*samples(vintages, survey)))
    columns = dict(S=list(range(4)), C=list(range(11)), Sx=[0, 1, 2, 3, 11, 12], Cx=list(range(13)))
    mature = q + 6
    for i, origin in enumerate(q):
        keep = mature < origin
        n = int(keep.sum())
        labels = y[keep]
        if n < 40 or min(np.bincount(labels, minlength=2)) < 3:
            continue
        assert mature[n-1] < origin <= mature[n] <= mature[i] <= END
        row = dict(origin=stamp(origin), mature=stamp(mature[i]), last=stamp(mature[n-1]), n_train=n,
                   y=int(y[i]), U=float(labels.mean()))
        for name, idx in columns.items():
            row[name] = estimate(x[keep][:, idx], labels, x[i, idx], binary=True)
        yield dict(**row, direct=int(x[i, 11]), target=str(target[i]))


def compare(key, q, loss):
    ref = loss[key]
    candidate = loss[key + "x"]
    delta = ref - candidate
    origin, mature = q // 4, (q + 6) // 4

    def gain(mask):
        return float(delta[mask].sum() / ref[mask].sum())

    def exclude(start, end):
        return (mature < start) | (origin > end)

    cut = quarter(1999, 2)
    top = np.argsort(-delta, kind="stable")[:2]
    spans = np.convolve(delta, np.ones(6), mode="valid")
    _, i, j = max((spans[i] + spans[j], i, j) for j in range(6, len(spans)) for i in range(j - 5))
    omit = [*range(i, i + 6), *range(j, j + 6)]
    indices = np.arange(len(q))
    checks = dict(pre=gain(q < cut), post=gain(q >= cut),
                  omit_year_min=min(gain(exclude(y, y)) for y in range(origin[0], mature[-1]+1)),
                  omit_crises=gain(exclude(2008, 2009) & exclude(2020, 2021)),
                  omit_two=gain(~np.isin(indices, top)), blocks=gain(~np.isin(indices, omit)))
    phases = [gain((q - quarter(1970, 1)) % 3 == k) for k in range(3)]
    skill = gain(slice(None))
    p6, p12 = (bootstrap(delta, length) for length in (6, 12))
    adj6, adj12 = (min(1., p * 8) for p in (p6, p12))
    failures = [name for name, v in checks.items() if v <= 0]
    failures.extend(f"phase_{k}" for k, v in enumerate(phases) if v <= 0)
    failures.extend(k for k in ("U", "direct") if candidate.mean() >= loss[k].mean())
    if skill < 0.01:
        failures.append("skill")
    failures.extend(k for k, v in (("adj6", adj6), ("adj12", adj12)) if v > .05)
    return dict(skill=skill, p6=p6, p12=p12, adj6=adj6, adj12=adj12, phases=phases,
                top=[stamp(q[k]) for k in top], block_origins=[stamp(q[k]) for k in omit],
                through_1999Q2=gain(q <= cut), after_1999Q2=gain(q > cut),
                passed=not failures, failures=failures, **checks)


def report(rows):
    q = np.array([quarter(*map(int, r["origin"].split("Q"))) for r in rows])
    years = len(set(q // 4))
    positive = sum(r["y"] for r in rows)
    unique = len({r["target"] for r in rows if r["y"]})
    early = sum(bool(r["target"]) and not r["y"] for r in rows)
    losses = {k: np.array([(r[k] - r["y"]) ** 2 for r in rows]) for k in ("U", "direct", "S", "C", "Sx", "Cx")}
    tests = {k: compare(k, q, losses) for k in ("S", "C")}
    supported = len(rows) >= 100 and years >= 20 and min(positive, len(rows)-positive) >= 30 and unique >= 20
    passed = all(v["passed"] for v in tests.values())
    return dict(n=len(rows), years=years, positive=positive, unique=unique, earlier=early,
                no_turn=len(rows)-positive-early, first=rows[0]["origin"], final=rows[-1]["origin"],
                brier={k: float(v.mean()) for k, v in losses.items()}, tests=tests,
                outcome=("REVIEW_ONLY" if passed else "REJECTED") if supported else "BLOCKED")


if __name__ == "__main__":
    rows = list(forecasts(*read()))
    audit = report(rows)
    with (RAW / "review768.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    folder = ROOT / "r768"
    folder.mkdir(exist_ok=True)
    (folder / "independent.json").write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(audit)
