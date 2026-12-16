"""PRICE-TO-INDUSTRY 1.0 independent reconstruction at f51d7ab1142e8459b43f0fb5dda143425faa5d4a."""
import csv
import hashlib
import json
import math
from datetime import date, timedelta
from statistics import fmean

import numpy as np

from review431 import ROOT, estimate
from review491 import load

SAFETY = timedelta(days=31)
SPLIT = date(2017, 1, 1)


def month(ym):
    y, m = map(int, ym.replace(":", "-").split("-"))
    assert 1 <= m <= 12
    return y * 12 + m - 1


def start(t):
    return date(t//12, t%12+1, 1)


def end(t):
    return start(t+1) - timedelta(days=1)


LAST = month("2026-09")


def records(filename, sha):
    b = (ROOT / filename).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(b).hexdigest() != sha:
        raise ValueError(filename)
    return csv.DictReader(b.decode("utf8").splitlines())


def calendars():
    cpi = {month(r["period"]): date.fromisoformat(r["day"])
           for r in records("cpi1072.csv", "a3ae9f49846d856488a76d30e2246b99d753193d554de355fdb54ed0e885a278")}
    for row in records("r156/releases.csv", "aea202c960cb85b7bc0d86af19ac7253c2f8beb65bfb802fb7957b2695a3824c"):
        if row["name"] == "cpi" and row["verified"] == "True" and row["period"] >= "2016-12":
            t, day = month(row["period"]), date.fromisoformat(row["day"])
            assert cpi.get(t, day) == day
            cpi[t] = day
    industry = {}
    for row in records("g17dates1060.csv", "8866385f69535fde659c8ccc960a53c5fab888c1a94048bdbc6f18c3a98a03cc"):
        dates = row["actual"]
        if not dates:
            continue
        if "|" in dates:
            assert dates == "2025-12-03|2025-12-23"
            dates = "2025-12-23"
        t = month(row["publication_month"]) - 1
        assert t not in industry
        industry[t] = date.fromisoformat(dates)
    return cpi, industry


def readings(key):
    if key == "pcpi":
        first, base, published, width = "1998-11", "1947-01", "1998-11", 7
        digest = "fb53489950fd362a4f23174d3ccd338c29552cf31f978608ed81997656032f79"
    else:
        first, base, published, width = "1997-11", "1919-01", "1962-11", 4
        digest = "8bb59c9c1632fe78f2c6910abe38295adba288ae6f7e0f074189c3da8996eaa4"
    header, *values = load(key + "MvMd.xlsx", digest, key)
    levels = {}
    for t, row in enumerate(values, month(base)):
        assert month(row[0]) == t
        levels[t] = row
    result = {}
    for t in range(month(first), LAST+1):
        v = t+1
        col = 1 + v - month(published)
        assert header[col] == f"{key.upper()}{v//12%100:02d}M{v%12+1}"
        window = [levels[t-i][col] for i in range(width)]
        if "#N/A" in window:
            result[t] = None
            continue
        assert min(window) > 0
        x = [100 * math.log(a) for a in window]
        result[t] = x[0] - x[3] if key == "ipt" else x[0] - 2*x[3] + x[6]
    return result


def clock(raw, calendar):
    last = state = 0
    since = None
    timeline = {}
    for t, value in raw.items():
        valid = t in calendar and value is not None
        d = calendar.get(t, end(t+1))
        assert start(t+1) <= d <= end(t+1)
        turn = False
        if not valid:
            last = state = 0
            since = None
        else:
            current = int(value > 0) - int(value < 0)
            if current and current == last and state != current:
                turn = state != 0
                state, since = current, d
            last = current
        timeline[t] = dict(t=t, d=d, valid=valid, value=value, state=state, since=since, turn=turn)
    return timeline


def observations(prices, industry):
    for t, p in prices.items():
        if not p["valid"] or not p["state"]:
            continue
        d = p["d"]
        current = max((r for r in industry.values() if r["d"] <= d), key=lambda r: r["d"])
        if not current["state"]:
            continue
        limit = end(t+9)
        if limit > end(LAST+1):
            continue
        future = [r for r in industry.values() if d < r["d"] <= limit]
        if any(not r["valid"] for r in future):
            continue
        first = next((r for r in future if r["turn"]), None)
        first_month = start(first["t"] - 1) if first else None
        y = int(first is not None and first_month > d)
        known = current["t"] == t
        assert known == (industry[t]["d"] <= d)
        age = (d - current["since"]).days
        prev = industry[current["t"]-1]
        assert prev["valid"] and current["d"] <= d
        row = dict(origin=d, limit=limit, turn=p["turn"], known=known, side=p["state"],
                   target_state=current["state"], age=age, y=y, n=0, controls="", base=None,
                   target_date=first["d"] if y else None, first_month=first_month if y else None)
        x = [current["state"], math.log1p(age), int(known), current["value"], prev["value"],
             p["value"], p["state"], int(p["turn"])]
        yield row, x


def match_and_forecast(records):
    rows, features = zip(*records)
    x = np.asarray(features, dtype=float)
    y = np.array([r["y"] for r in rows])
    designs = dict(S=[0, 1, 2], C=list(range(7)), Sx=[0, 1, 2, 7], Cx=list(range(8)))
    for i, raw in enumerate(rows):
        row = raw.copy()
        train = [j for j, v in enumerate(rows) if v["limit"] + SAFETY < row["origin"]]
        if row["turn"]:
            peers = [rows[j] for j in train if not rows[j]["turn"] and
                     all(rows[j][key] == row[key] for key in ("side", "target_state", "known"))]
            peers.sort(key=lambda v: (abs(v["age"]-row["age"]), -v["origin"].toordinal()))
            selected = []
            for peer in peers[:5]:
                if all(peer["limit"] <= p["origin"] or peer["origin"] >= p["limit"] for p in selected):
                    selected.append(peer)
            row["n"] = len(selected)
            row["controls"] = "|".join(str(p["origin"]) for p in selected)
            if row["n"] >= 3:
                row["base"] = fmean(p["y"] for p in selected)
        labels = y[train]
        row.update(n_train=len(train), last_mature=rows[train[-1]]["limit"]+SAFETY if train else None,
                   U=None, S=None, C=None, Sx=None, Cx=None)
        if len(train) >= 60 and min(np.bincount(labels, minlength=2)) >= 3:
            row["U"] = float(labels.mean())
            for key, idx in designs.items():
                row[key] = estimate(x[train][:, idx], labels, x[i, idx], binary=True)
        yield row


def disjoint(rows):
    selected = []
    for r in sorted(rows, key=lambda x: x["limit"]):
        if not selected or selected[-1]["limit"] <= r["origin"]:
            selected.append(r)
    return selected


def paired(rows):
    hits = [r for r in rows if r["y"]]
    targets = {r["target_date"]: -r["target_state"] for r in hits}
    return dict(n=len(rows), hits=len(hits), unique=len(targets), up=sum(v == 1 for v in targets.values()),
                down=sum(v == -1 for v in targets.values()), independent=len(disjoint(rows)),
                frequency=fmean(r["y"] for r in rows) if rows else None,
                base=fmean(r["base"] for r in rows) if rows else None,
                difference=fmean(r["y"]-r["base"] for r in rows) if rows else None)


def probability(rows):
    scored = [r for r in rows if r["U"] is not None]
    loss = {k: np.array([(r[k]-r["y"])**2 for r in scored]) for k in ("U", "S", "C", "Sx", "Cx")}
    start = np.array([r["origin"].year for r in scored])
    finish = np.array([r["limit"].year for r in scored])
    nonoverlap = {r["origin"] for r in disjoint(scored)}
    tests = {}
    for key in ("S", "C"):
        ref = loss[key]
        alt = loss[key+"x"]
        delta = ref - alt
        def gain(mask):
            return float(delta[mask].sum() / ref[mask].sum())
        top = np.argsort(-delta, kind="stable")[:2]
        gain_all = gain(slice(None))
        checks = dict(omit_year_min=min(gain((start > y) | (finish < y)) for y in range(start[0], finish[-1]+1)),
                      omit_two=gain(~np.isin(np.arange(len(scored)), top)),
                      omit_2020_21=gain((start > 2021) | (finish < 2020)),
                      separate=gain(np.array([r["origin"] in nonoverlap for r in scored])))
        tests[key] = dict(skill=gain_all, **checks, top=[str(scored[j]["origin"]) for j in top],
                          passed=bool(gain_all >= .01 and min(checks.values()) > 0
                                      and alt.mean() < min(.25, loss["U"].mean())))
    return dict(n=len(scored), positive=sum(r["y"] for r in scored), independent=len(nonoverlap),
                first=str(scored[0]["origin"]), final=str(scored[-1]["origin"]),
                brier={k: float(v.mean()) for k,v in loss.items()}, half=.25, tests=tests)


def run():
    a, b = calendars()
    cpi = clock(readings("pcpi"), a)
    industry = clock(readings("ipt"), b)
    rows = list(match_and_forecast(list(observations(cpi, industry))))
    matched = [r for r in rows if r["base"] is not None]
    support = paired(matched)
    sufficient = (support["n"] >= 60 and support["unique"] >= 20 and min(support["up"], support["down"]) >= 8
                  and support["independent"] >= 20)
    diag = probability(rows)
    passed = all(v["passed"] for v in diag["tests"].values())
    report = dict(status=("REVIEW_ONLY" if passed else "REJECTED") if sufficient else "BLOCKED",
                  n=len(rows), turn=sum(r["turn"] for r in rows), support=support,
                  pre=paired([r for r in matched if r["limit"] < SPLIT]),
                  post=paired([r for r in matched if r["origin"] >= SPLIT]),
                  ex=paired([r for r in matched if r["origin"].year > 2021 or r["limit"].year < 2020]),
                  separate=paired(disjoint(matched)), probability=diag,
                  missing={k: [str(r["d"]) for r in panel.values() if not r["valid"]]
                           for k, panel in (("cpi", cpi), ("industry", industry))})
    return rows, report


if __name__ == "__main__":
    rows, report = run()
    folder = ROOT / "r1085"
    folder.mkdir(exist_ok=True)
    with (folder / "independent.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (folder / "independent.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(report)
