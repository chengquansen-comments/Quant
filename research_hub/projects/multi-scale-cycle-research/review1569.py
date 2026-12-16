"""ECB-SPF-POLICY 1.1. Independent MRO publication-clock and forecast comparison."""
import csv
import hashlib
import json
import math
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from io import BytesIO, TextIOWrapper
from itertools import product
from pathlib import Path
from statistics import fmean, median
from zipfile import ZipFile

import numpy as np
import openpyxl


ROOT = Path(__file__).resolve().parent
RAW = ROOT / ".local"
DAY = timedelta(days=1)
HORIZONS = {f"Q_QUARTER_{k}_AHEAD": k for k in (1,2,3)}
REFS = ("hold", "U", "S", "C", "momentum", "median")


def quarter(text):
    y, q = map(int, text.split("Q"))
    assert 1 <= q <= 4
    return 4*y + q-1


def label(q):
    return f"{q//4}Q{q%4+1}"


def begin(q):
    return date(q//4,1+3*(q%4),1)


def verified(path, sha):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(path.name)
    return data


def spf():
    name = "SPF_microdata_by_variable.zip"
    registry = json.loads((ROOT/"r1522/sources.json").read_bytes())
    blob = verified(RAW/"spf1522"/name, registry[name]["sha256"])
    days, estimates, individual = {}, {}, defaultdict(dict)
    with ZipFile(BytesIO(blob)) as archive:
        assert all(archive.namelist().count(k)==1 for k in ("0_Round_dates.csv", "6_Assumptions.csv"))
        with TextIOWrapper(archive.open("0_Round_dates.csv"),encoding="utf-8-sig",newline="") as stream:
            for r in csv.DictReader(stream):
                if not "2002Q1" <= r["ref_round"] <= "2024Q3":
                    continue
                q = quarter(r["ref_round"])
                published = date.fromisoformat(r["publication_date"])
                assert q not in days and begin(q) <= published < begin(q+1)
                assert date.fromisoformat(r["end_date"]) <= published
                days[q] = published
        with TextIOWrapper(archive.open("6_Assumptions.csv"),encoding="utf-8-sig",newline="") as stream:
            for r in csv.DictReader(stream):
                if r["fct_topic"] != "ASSU_ECBPIR" or r["table_name"]!="Point":
                    continue
                q, h = quarter(r["ref_round"]), HORIZONS.get(r["target_period_type"])
                if q not in days or not h:
                    continue
                assert quarter(r["target_period"]) == q+h
                who = r["forecaster_id"]
                if who == "AGG":
                    assert (q,h) not in estimates
                    estimates[q,h] = float(r["value"])
                elif who.isdigit():
                    assert int(who) not in individual[q,h]
                    individual[q,h][int(who)] = float(r["value"])
    assert len(days) == 91 and set(estimates) == set(individual) == set(product(days,(1,2,3)))
    return days, estimates, {key: median(cell.values()) for key, cell in individual.items()}


def policy():
    registry = json.loads((ROOT/"r1563/sources.json").read_bytes())
    data = verified(RAW/"spf1562/mro.csv",registry["mro.csv"]["sha256"])
    levels = {}
    for r in csv.DictReader(data.decode("utf-8-sig").splitlines()):
        day = date.fromisoformat(r["TIME_PERIOD"])
        assert day not in levels and r["KEY"] == "FM.D.U2.EUR.4F.KR.MRR_RT.LEV"
        levels[day] = float(r["OBS_VALUE"])
    assert len(levels)==(max(levels)-min(levels)).days+1
    b = (ROOT/"r1217/map.csv").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(b).hexdigest() == "7fae30a1393e5b711c13a3f20af637d7fee11be37be3d8e626fa27acbe6c7277"
    decisions = {date.fromisoformat(r["effective"]): date.fromisoformat(r["decision"])
                 for r in csv.DictReader(b.decode().splitlines())}
    raw = verified(RAW/"spf426/Dataset_EA-MPD.xlsx", "f417fb861a305e3cbb871a7571c4899ba6bca003d9e087024d2f3f0744426cef")
    book = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True)
    meetings = set()
    try:
        for (value,) in book["Press Release Window"].iter_rows(min_row=2,max_col=1,values_only=True):
            if value is not None:
                when = value.date() if isinstance(value,datetime) else datetime.strptime(value,"%d/%m/%Y").date()
                meetings.add(when)
    finally:
        book.close()
    actions, method = {}, Counter()
    for effective, value in sorted(levels.items()):
        if effective < date(2001,8,1) or value == levels[effective-DAY]:
            continue
        if effective in decisions:
            public = decisions[effective]
            method["matched"] += 1
        elif effective == date(2008,10,15):
            public = date(2008,10,8)
            method["override"] += 1
        else:
            public, = (d for d in meetings if effective-7*DAY <= d <= effective)
            method["window"] += 1
        assert public <= effective and public not in actions
        actions[public] = (value,value-levels[effective-DAY],effective)
    print("Actions by source",dict(method),"daily rates",len(levels))
    return levels, actions


def design(days, estimates, votes, levels, actions, h, measure):
    dates = sorted(actions)
    for q, t in sorted(days.items()):
        known = dates[bisect_right(dates,t)-1]
        hold = actions[known][0]
        def net(n, absolute=False):
            return math.fsum(abs(v[1]) if absolute else v[1] for d,v in actions.items() if t-n*DAY < d <= t)
        short = net(93)
        features = [hold, short, net(365), (t-known).days, net(365, True)]
        first, end = begin(q+h), begin(q+h+1)-DAY
        path = [levels[first + k*DAY] for k in range((end-first).days+1)]
        assert known <= t < first <= end and end in levels
        truth = fmean(path) if measure == "avg" else path[-1]
        yield dict(period=label(q), origin=t, end=end, mature=end+7*DAY, y=truth,
                   agg=estimates[q,h], median=votes[q,h], hold=hold, momentum=hold+short, x=features)


def forecast(data, h, measure):
    x = np.asarray([r["x"] for r in data])
    y = np.asarray([r["y"] for r in data])
    mature = np.asarray([r["mature"] for r in data])
    assert np.isfinite(x).all() and np.isfinite(y).all()
    for i, r in enumerate(data):
        keep = mature < r["origin"]
        n = int(keep.sum())
        if n < 24:
            continue
        assert max(mature[keep]) < r["origin"] <= min(mature[~keep])
        u = float(y[keep].mean())
        out = dict(period=r["period"],h=h,measure=measure,origin=r["origin"],end=r["end"],
                   trained=n,y=r["y"],agg=r["agg"],hold=r["hold"],U=u)
        for key, count in (("S",2), ("C",5)):
            train = x[keep,:count]
            center, scale = train.mean(axis=0), train.std(axis=0)
            scale[scale<1e-12] = 1
            matrix = np.vstack([(train-center)/scale, 2*np.eye(count)])
            labels = np.r_[y[keep]-u, np.zeros(count)]
            coef = np.linalg.lstsq(matrix,labels,rcond=None)[0]
            out[key] = float(u+(x[i,:count]-center)/scale @ coef)
        yield dict(**out,momentum=r["momentum"],median=r["median"])


def bootstrap(delta, years, block):
    keys = np.unique(years)
    count = np.array([np.sum(years==yr) for yr in keys])
    sums = np.array([math.fsum(delta[years==yr]) for yr in keys])
    n = len(keys)
    rng = np.random.default_rng(20261216)
    exceed = 0
    for start in range(0,99999,5000):
        batch = min(5000,99999-start)
        draw = rng.integers(n,size=(batch,math.ceil(n/block)))
        idx = ((draw[:,:,None]+np.arange(block))%n).reshape(batch,-1)[:,:n]
        statistic = sums[idx].sum(axis=1)/count[idx].sum(axis=1)
        exceed += int(np.sum(statistic >= 2*delta.mean()))
    return (1+exceed)/100000


def audit(rows,h,measure):
    yrs = np.array([r["end"].year for r in rows])
    alt = np.abs([r["y"]-r["agg"] for r in rows])
    raw = np.round([r["y"]-r["hold"] for r in rows],10)
    disjoint = []
    for row in rows:
        if not disjoint or row["origin"] > disjoint[-1]["end"]+7*DAY:
            disjoint.append(row)
    print(h,measure,len(rows),rows[0]["period"],rows[-1]["period"],"separate",len(disjoint),
          "up/down/stable",int(np.sum(raw>0)),int(np.sum(raw<0)),int(np.sum(raw==0)))
    for ref in REFS:
        base = np.abs([r["y"]-r[ref] for r in rows])
        print(ref, "MSE, MAE gain", round(1-np.sum(alt*alt)/np.sum(base*base),6), round(1-alt.sum()/base.sum(),6))
        for length in (1,2):
            p = bootstrap(base*base-alt*alt, yrs, length)
            yield dict(h=h,measure=measure,ref=ref,block=length,n=len(rows),p=p)


def save(name, rows):
    folder=ROOT/"r1569"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w",encoding="utf8",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    sources = (*spf(), *policy())
    output, tests = [], []
    for h,measure in product((1,2,3),("avg","end")):
        data=list(design(*sources,h,measure))
        rows=list(forecast(data,h,measure))
        output.extend(rows)
        tests.extend(audit(rows,h,measure))
    print("Rows, tests, passes",len(output),len(tests),sum(r["p"]*144<=.05 for r in tests))
    save("independent.csv",output)
    save("independent_tests.csv",tests)
