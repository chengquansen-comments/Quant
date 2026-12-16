"""Independent PRICE-TO-CREDIT-TIMING 1.0 replay from R1073 and raw ALFRED reports."""
import csv
import hashlib
import math
from bisect import bisect_left, bisect_right
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np


ROOT = Path(__file__).resolve().parent
HORIZON = timedelta(days=180)
WEEK = timedelta(days=7)
PAIRS = (("Sx","S"), ("Cx","C"), ("Bx","B"), ("Bx","H"), ("Bx","half"))


def frozen(name, digest):
    raw = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(name)
    return csv.DictReader(raw.decode("utf8").splitlines())


def prices():
    entries = frozen("r1073/states.csv", "249b10f000e7b8f0341dadc865d7ace25cadd7b34807444fb50773d020ce637a")
    releases = {}
    for r in entries:
        if r["axis"] == "P" and r["credit"] == "2" and r["valid"] == r["initialized"] == "True":
            d = date.fromisoformat(r["day"])
            assert d not in releases and r["phase"] in ("1", "-1")
            releases[d] = int(r["phase"]), int(r["turn"] == "True")
    return releases


def weekly():
    registry = frozen("r1331/registry.csv", "fb285e37308975a1215222fae78bfefdda131a4900e528a20c6a7f30ce88254e")
    series = {"NFCICREDIT": {}, "NFCIRISK": {}}
    seen = set()
    for item in registry:
        name = item["file"]
        data = (ROOT / ".local/week1331" / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError(name)
        assert name not in seen and item["status"] == "ok"
        seen.add(name)
        key = item["series"]
        request = parse_qs(urlparse(item["url"]).query)
        stamps = [date.fromisoformat(v) for v in request["vintage_date"][0].split(",")]
        assert request["id"][0].split(",") == [key]*len(stamps)
        assert len(stamps) == int(item["n"]) and (str(stamps[0]), str(stamps[-1])) == (item["start"], item["end"])
        table = csv.reader(data.decode("utf-8-sig").splitlines())
        assert next(table) == ["observation_date"] + [key+"_"+d.strftime("%Y%m%d") for d in stamps]
        for day in stamps:
            assert day not in series[key]
            series[key][day] = {}
        for cells in table:
            friday = date.fromisoformat(cells[0])
            assert friday.weekday() == 4
            for day, value in zip(stamps, cells[1:], strict=True):
                if value:
                    assert friday <= day and friday not in series[key][day]
                    series[key][day][friday] = float(value)
    credit, risk = series["NFCICREDIT"], series["NFCIRISK"]
    assert len(seen) == 150 and credit.keys() == risk.keys() and len(credit) == 750
    assert max(credit) == date(2026, 12, 9)
    return credit, risk


def states(credit, risk):
    phase = previous = 0
    since = prev_friday = None
    history, turns = {}, {}
    for day in sorted(credit):
        c, r = credit[day], risk[day]
        assert c.keys() == r.keys()
        e = max(c)
        assert len(c) == 17 and e - min(c) == 16 * WEEK
        if prev_friday is not None and e - prev_friday != WEEK:
            previous = 0
        diff = round(c[e]-c[e-13*WEEK], 10)
        sign = int(diff > 0) - int(diff < 0)
        if sign and previous == sign and phase != sign:
            if phase:
                turns[day] = (sign, prev_friday-timedelta(days=6))
            phase, since = sign, day
        if phase:
            watch = int(sign == -phase)
            history[day] = (phase, watch, since, diff, c[e], round(c[e]-c[e-4*WEEK], 10),
                            r[e], round(r[e]-r[e-13*WEEK], 10))
        previous, prev_friday = sign, e
    return history, turns


def panel(cpi, history, turns):
    versions, changes = sorted(history), sorted(turns)
    for t, (phase, turn) in sorted(cpi.items()):
        mature = t + HORIZON
        if t < versions[0] or mature > versions[-1]:
            continue
        version = versions[bisect_right(versions, t)-1]
        credit, watch, since, *market = history[version]
        age = (t - since).days
        assert since <= version <= t
        j = bisect_right(changes, t)
        hit = 0
        day = low = None
        if j < len(changes) and changes[j] <= mature:
            day = changes[j]
            new_state, low = turns[day]
            assert new_state == -credit and t < day <= mature
            hit = int(t < low)
        obs = dict(origin=t, version=version, mature=mature, turn=turn, phase=phase, credit=credit, watch=watch,
                   age=age, next_day=day, low=low, y=hit)
        x = [credit, watch, math.log1p(age), *market, phase, int(phase != credit), turn]
        yield obs, x


def models(samples):
    rows, x = zip(*samples)
    x = np.asarray(x, dtype=float)
    assert x.shape[1] == 11
    y = np.array([r["y"] for r in rows])
    mature = [r["mature"] for r in rows]
    cols = dict(S=list(range(4)), C=list(range(9)), B=list(range(10)),
                Sx=[0, 1, 2, 3, 10], Cx=[*range(9), 10], Bx=list(range(11)))
    for i, obs in enumerate(rows):
        n = bisect_left(mature, obs["origin"])
        row = dict(**obs, n_train=n, H=None, S=None, C=None, B=None, Sx=None, Cx=None, Bx=None)
        if n >= 48:
            assert mature[n-1] < obs["origin"] <= mature[n]
            row["H"] = float(y[:n].mean())
            avg = x[:n].mean(axis=0)
            sd = x[:n].std(axis=0, ddof=0)
            sd[sd < 1e-12] = 1
            z = (x[:n] - avg)/sd
            test = (x[i] - avg)/sd
            for key, idx in cols.items():
                matrix = np.vstack([z[:,idx], 2*np.eye(len(idx))])
                labels = np.r_[y[:n] - row["H"], np.zeros(len(idx))]
                beta = np.linalg.lstsq(matrix, labels, rcond=None)[0]
                row[key] = float(np.clip(row["H"] + test[idx] @ beta, 0, 1))
        yield row


def bootstrap(delta, length):
    n = len(delta)
    rng = np.random.default_rng(20261216)
    exceed = 0
    for first in range(0, 99999, 2500):
        size = min(2500, 99999-first)
        starts = rng.integers(n, size=(size, math.ceil(n/length)))
        idx = (starts[:, :, None]+np.arange(length)) % n
        means = delta[idx.reshape(size, -1)[:, :n]].mean(axis=1)
        exceed += int(np.count_nonzero(means >= 2 * delta.mean()))
    return (1+exceed)/100000


def comparisons(scored):
    for model, ref in PAIRS:
        alt = np.array([(r[model]-r["y"])**2 for r in scored])
        baseline = np.array([(r.get(ref, .5)-r["y"])**2 for r in scored])
        print(model, ref, "Brier gain", 1-alt.mean()/baseline.mean())
        for block in (6, 12):
            p = bootstrap(baseline-alt, block)
            yield dict(model=model, ref=ref, block=block, n=len(scored), p=p)


def support(rows):
    separate = []
    for r in rows:
        if not separate or r["origin"] > separate[-1]["mature"]:
            separate.append(r)
    print("n, years, disjoint",len(rows),len({r["origin"].year for r in rows}),len(separate))
    for flag in (1, 0):
        subset = [r for r in rows if r["turn"] == flag]
        hits = [r for r in subset if r["y"]]
        unique = {r["next_day"]: -r["credit"] for r in hits}
        same = [r for r in hits if r["phase"] == -r["credit"]]
        print("turn, n, within window, leads, unique, directions, aligned leads",
              flag, len(subset), sum(r["next_day"] is not None for r in subset),
              len(hits),len(unique),Counter(unique.values()),len(same))
        print("opposite, watch, n, y")
        for opposite in (False,True):
            for watch in (0,1):
                group = [r for r in subset if (r["phase"] != r["credit"]) == opposite and r["watch"] == watch]
                print(opposite, watch, len(group), sum(r["y"] for r in group))
    print("CPI phase, credit phase, watch, (n, hits) among ordinary and turn reports")
    for cell in sorted({(r["phase"],r["credit"],r["watch"]) for r in rows}):
        group = [r for r in rows if (r["phase"],r["credit"],r["watch"]) == cell]
        print(*cell, [(sum(r["turn"] == f for r in group), sum(r["y"] for r in group if r["turn"] == f)) for f in (0,1)])
    turned = [r for r in rows if r["turn"] and r["y"]]
    unique = {r["next_day"]: -r["credit"] for r in turned}
    return (len(rows) >= 60 and len({r["origin"].year for r in rows}) >= 8 and len(separate) >= 20
            and len(unique) >= 20 and min(sum(v==side for v in unique.values()) for side in (-1,1)) >= 8)


def save(name, rows):
    folder = ROOT / "r1361"
    folder.mkdir(exist_ok=True)
    with (folder / name).open("w", encoding="utf8", newline="") as stream:
        out = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


if __name__ == "__main__":
    history, turns = states(*weekly())
    rows = list(models(list(panel(prices(), history, turns))))
    scored = [r for r in rows if r["H"] is not None]
    print("Full period")
    enough = support(rows)
    print("Prediction period")
    enough_scored = support(scored)
    tests = list(comparisons(scored))
    print(tests)
    print("BLOCKED" if not (enough and enough_scored) else "Check stability and adjusted tests")
    save("independent.csv", rows)
    save("independent_tests.csv", tests)
