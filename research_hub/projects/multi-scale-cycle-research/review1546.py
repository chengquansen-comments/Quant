"""ECB-REFERENCE-TURN 1.1. Independent same-target replay from ECB variable microdata."""
import csv
import hashlib
import json
from collections import defaultdict
from datetime import date
from io import BytesIO, TextIOWrapper
from pathlib import Path
from statistics import fmean, median
from zipfile import ZipFile

import numpy as np


ROOT = Path(__file__).resolve().parent
NAME = "SPF_microdata_by_variable.zip"
TOPICS = {"Q_YEAR_1_AHEAD": 1, "Q_YEAR_2_AHEAD": 2}
PAIRS = [("forecast", ref) for ref in ("hold", "mean", "median", "fixed", "vote", "S", "C")]
PAIRS.extend([("Sx","S"),("Cx","C")])


def quarter(t):
    year, season = map(int, t.split("Q"))
    assert 1 <= season <= 4
    return 4 * year + season - 1


def label(q):
    return f"{q//4}Q{q%4+1}"


def read():
    digest = json.loads((ROOT/"r1522/sources.json").read_bytes())[NAME]["sha256"]
    raw = (ROOT/".local/spf1522"/NAME).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest or digest != "49348fa33c5e5d58aa3e05aac56cf5df23ab29439862ab6e3ccafe68797b51f4":
        raise ValueError(NAME)
    dates, observations, current, aggregate = {}, {}, {}, {}
    individuals = defaultdict(dict)
    with ZipFile(BytesIO(raw)) as z:
        # Open only the two registered relative paths in memory.
        assert all(z.namelist().count(k)==1 for k in ("0_Round_dates.csv", "3_RGDP.csv"))
        with TextIOWrapper(z.open("0_Round_dates.csv"),encoding="utf-8-sig",newline="") as stream:
            for r in csv.DictReader(stream):
                if r["publication_date"] in ("NA",""):
                    continue
                q = quarter(r["ref_round"])
                assert q not in dates
                dates[q] = date.fromisoformat(r["publication_date"])
        with TextIOWrapper(z.open("3_RGDP.csv"),encoding="utf-8-sig",newline="") as stream:
            for r in csv.DictReader(stream):
                if r["table_name"]!="Point" or r["target_period_type"] not in (*TOPICS, "Q_REFERENCE"):
                    continue
                q = quarter(r["ref_round"])
                if q not in dates:
                    continue
                assert r["fct_topic"] == "RGDP"
                fid, kind = r["forecaster_id"], r["target_period_type"]
                target = quarter(r["target_period"])
                if kind == "Q_REFERENCE":
                    if fid == "ECB":
                        assert q not in current and target not in observations
                        current[q] = target
                        observations[target] = (dates[q],float(r["value"]))
                elif fid == "AGG":
                    key = q, TOPICS[kind]
                    assert key not in aggregate
                    aggregate[key] = (target, float(r["value"]))
                elif fid.isdigit() and r["value"] not in ("", "NA"):
                    key = (q, TOPICS[kind], target)
                    assert int(fid) not in individuals[key]
                    individuals[key][int(fid)] = float(r["value"])
    assert set(current) == set(dates)
    votes = {k:median(v.values()) for k,v in individuals.items()}
    return dates, observations, current, aggregate, votes


def panel(h, dates, observations, current, aggregate, votes):
    for q in sorted(dates, key=dates.get):
        origin = dates[q]
        target, forecast = aggregate[q,h]
        if target not in observations or (q,h,target) not in votes:
            continue
        mature, y = observations[target]
        if mature <= origin:
            continue
        history = [v for d,v in observations.values() if d < origin]
        if len(history) < 8:
            continue
        e = current[q]
        assert observations[e][0] == origin
        if not all(e-j in observations and observations[e-j][0] <= origin for j in range(5)):
            continue
        series = [observations[e-j][1] for j in range(5)]
        hold, previous = series[:2]
        x = [hold, hold-previous, fmean(series[:4]), hold-series[4], forecast]
        yield dict(period=label(q),h=h,origin=origin,target=label(target),mature=mature,hold=hold,
                   previous=previous,y=y,forecast=forecast,vote=votes[q,h,target],mean=fmean(history),
                   median=median(history),fixed=2.,x=x)


def predictions(data):
    x = np.asarray([r["x"] for r in data])
    y = np.asarray([r["y"] for r in data])
    mature = np.array([r["mature"] for r in data])
    assert np.isfinite(x).all() and np.isfinite(y).all()
    designs = dict(S=[0,1], C=[0,1,2,3], Sx=[0,1,4], Cx=[0,1,2,3,4])
    for i,r in enumerate(data):
        train = mature < r["origin"]
        n = int(train.sum())
        if n < 24:
            continue
        assert not train[i] and max(mature[train]) < r["origin"] < mature[i]
        row = {k:r[k] for k in ("period","h","origin","target","mature")}
        row.update(last=max(mature[train]),n_train=n)
        row.update((k,r[k]) for k in ("hold","previous","y","forecast","vote","mean","median","fixed"))
        for key, cols in designs.items():
            fit = x[train][:, cols]
            center, scale = fit.mean(axis=0), fit.std(axis=0)
            scale[scale < 1e-12] = 1.
            labels = y[train]
            a = np.vstack([(fit-center)/scale, 2*np.eye(len(cols))])
            b = np.r_[labels-labels.mean(), np.zeros(len(cols))]
            coef = np.linalg.lstsq(a,b,rcond=None)[0]
            row[key] = float(labels.mean() + (x[i,cols]-center)/scale @ coef)
        yield row


def bootstrap(delta, years, block):
    groups = sorted(set(years.tolist()))
    sizes = np.array([np.count_nonzero(years==year) for year in groups])
    sums = np.array([float(np.sum(delta[years==year])) for year in groups])
    n = len(groups)
    rng = np.random.default_rng(20261216)
    exceed = 0
    for i in range(0,99999,5000):
        m = min(5000,99999-i)
        draws = rng.integers(n,size=(m,(n+block-1)//block))
        idx = ((draws[:,:,None]+np.arange(block))%n).reshape(m,-1)[:,:n]
        means = sums[idx].sum(axis=1) / sizes[idx].sum(axis=1)
        exceed += int(np.count_nonzero(means >= 2*delta.mean()))
    return (1+exceed)/100000


def diagnostics(rows):
    selected = []
    for row in rows:
        if not selected or selected[-1]["mature"] < row["origin"]:
            selected.append(row)
    year = np.array([int(r["target"][:4]) for r in rows])
    print("Horizon, cases, years, strictly separate, first, last:", rows[0]["h"],len(rows),
          len(set(year)),len(selected),rows[0]["period"], rows[-1]["period"])
    supported = len(selected) >= 20 and len(rows) >= 60 and len(set(year)) >= 12
    print("Support gate", "met" if supported else "BLOCKED")
    def rate(name):
        return np.array([r[name] for r in rows])
    hold = rate("hold")
    trend = hold - rate("previous")
    slow = rate("y") < hold
    turn = (rate("y")-hold)*trend < 0
    for key in ("forecast","vote","mean","median","fixed"):
        alt = rate(key)
        print(key, "slow and turn correct",int(np.sum((alt < hold) == slow)),int(np.sum(((alt-hold)*trend < 0) == turn)))
    for model,ref in PAIRS:
        a = abs(rate(model)-rate("y"))
        b = abs(rate(ref)-rate("y"))
        print(model,ref,"MSE and MAE gain",1-np.sum(a*a)/np.sum(b*b),1-a.mean()/b.mean())
        for length in (1,2):
            p = bootstrap(b*b-a*a,year,length)
            yield dict(h=rows[0]["h"],model=model,ref=ref,block=length,n=len(rows),p=p)


def write(name, rows):
    folder = ROOT/"r1546"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w", encoding="utf8", newline="") as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    data = read()
    output, tests = [], []
    for h in (1,2):
        cases = list(panel(h,*data))
        rows = list(predictions(cases))
        output.extend(rows)
        tests.extend(diagnostics(rows))
    print("Total rows and tests, passes", len(output), len(tests), sum(r["p"]*72<=.05 for r in tests))
    write("independent.csv",output)
    write("independent_tests.csv",tests)
