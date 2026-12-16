"""ECB-SPF-BOUNDS 1.1. Independent reconstruction from the published aggregate probability tables."""
import csv
import hashlib
import json
import math
import re
from collections import defaultdict
from datetime import date
from decimal import Decimal
from io import BytesIO, TextIOWrapper
from pathlib import Path
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parent
FILENAME = "SPF_microdata_by_variable.zip"
MEMBERS = {"RGDP":"3_RGDP.csv", "HICP":"1_HICP.csv"}
REFS = ("S","L","hard","half","E","G")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
ASOF = date(2026,12,16)


def tenths(value):
    scaled = Decimal(value)*10
    assert scaled == scaled.to_integral_value()
    return int(scaled)


def limits(text):
    label = text.removesuffix("%")
    split = re.fullmatch(r"(<=|<|>=|>) (-?\d+\.\d)", label)
    if split:
        sign, value = split.groups()
        edge = tenths(value)
        if sign.startswith("<"):
            return -math.inf, edge - int(sign=="<")
        return edge + int(sign==">"), math.inf
    low, high = map(tenths, label.split(" to "))
    assert low <= high
    return low, high


def bounds(axis, period, observations):
    bins = sorted((a,b,p) for (a,b),p in observations)
    assert bins and all(p >= 0 for _,_,p in bins)
    total = sum(p for _,_,p in bins)
    assert abs(total - 1) <= Decimal(".001")
    if bins[0][0] != -math.inf or bins[-1][1] != math.inf:
        if (axis,period) != ("RGDP","2009Q4"):
            raise ValueError((axis,period,"missing tail"))
        return None
    assert all(left[1]+1 == right[0] for left,right in zip(bins,bins[1:])), (axis,period)
    if axis == "HICP":
        certain = sum(p for lo,hi,p in bins if lo >= 20)
        possible = sum(p for lo,hi,p in bins if hi >= 20)
    else:
        certain = sum(p for lo,hi,p in bins if hi < 0)
        possible = sum(p for lo,hi,p in bins if lo < 0)
    assert 0 <= certain <= possible <= total
    return float(certain / total), float(possible / total)


def target_date(raw):
    if raw[4] == "Q":
        assert re.fullmatch(r"\d{4}Q[1-4]", raw)
        return raw
    return f"{raw[:4]}-{MONTHS.index(raw[4:])+1:02d}"


def read_axis(z, dates, axis):
    kind = "M" if axis=="HICP" else "Q"
    references, current, points, distributions = {}, {}, {}, defaultdict(list)
    with TextIOWrapper(z.open(MEMBERS[axis]),encoding="utf-8-sig",newline="") as stream:
        for r in csv.DictReader(stream):
            period = r["ref_round"]
            if period not in dates:
                continue
            who = r["forecaster_id"]
            horizon = r["target_period_type"]
            what = r["table_name"]
            if who == "ECB" and horizon == kind+"_REFERENCE" and what == "Point":
                target = target_date(r["target_period"])
                assert target not in references and period not in current
                observed = tenths(r["value"])/10
                references[target] = dates[period], observed
                current[period] = observed
            elif who == "AGG" and horizon == kind+"_YEAR_1_AHEAD":
                assert r["fct_topic"] == axis
                target = target_date(r["target_period"])
                if what == "Point":
                    assert period not in points
                    points[period] = target, float(r["value"])
                elif what == "Probabilities":
                    distributions[period,target].append((limits(r["prob_interval"]),Decimal(r["value"])))
    assert points.keys() == dates.keys() == current.keys()
    result = []
    for period, origin in sorted(dates.items(),key=lambda pair:pair[1]):
        target, estimate = points[period]
        interval = bounds(axis,period,distributions[period,target])
        if interval is None or target not in references:
            continue
        mature, actual = references[target]
        if origin < mature <= ASOF:
            result.append((period,target,origin,mature,estimate,current[period],actual,*interval))
    return result


def read():
    index = json.loads((ROOT/"r1522/sources.json").read_bytes())
    blob = (ROOT/".local/spf1522"/FILENAME).read_bytes()
    digest = hashlib.sha256(blob).hexdigest()
    if digest != index[FILENAME]["sha256"] or digest != "49348fa33c5e5d58aa3e05aac56cf5df23ab29439862ab6e3ccafe68797b51f4":
        raise ValueError(FILENAME)
    with ZipFile(BytesIO(blob)) as z:
        assert all(z.namelist().count(path)==1 for path in ("0_Round_dates.csv", *MEMBERS.values()))
        with TextIOWrapper(z.open("0_Round_dates.csv"),encoding="utf-8-sig",newline="") as stream:
            dates = {r["ref_round"]:date.fromisoformat(r["publication_date"]) for r in csv.DictReader(stream)
                     if r["publication_date"] not in ("NA","")}
        return {axis:read_axis(z,dates,axis) for axis in MEMBERS}


def event(axis, value):
    return int(value >= 2 if axis=="HICP" else value < 0)


def score(axis, data):
    for period,target,origin,mature,estimate,current,actual,lo,hi in data:
        train = [r for r in data if r[3] < origin]
        if len(train) < 24:
            continue
        last = max(r[3] for r in train)
        assert last < origin < mature
        y = event(axis,actual)
        errors = np.array([r[6]-r[4] for r in train])
        if axis=="HICP":
            empirical = np.mean(estimate + errors >= 2-1e-10)
            distance = estimate + errors.mean() - 2
        else:
            empirical = np.mean(estimate + errors < -1e-10)
            distance = -(estimate + errors.mean())
        gaussian = .5 * math.erfc(-distance / (math.sqrt(2)*errors.std(ddof=0)))
        extremes = [(y-lo)**2,(y-hi)**2]
        yield dict(axis=axis, period=period, target=target, origin=origin, mature=mature, y=y,
                   lower=lo, upper=hi, best=min(extremes), worst=max(extremes), n_train=len(train),
                   last=last, S=sum(event(axis,r[6]) for r in train)/len(train), L=event(axis,current),
                   hard=event(axis,estimate), half=.5, E=float(empirical), G=gaussian)


def bootstrap(delta, years, block):
    ordered = np.unique(years)
    sums = np.array([math.fsum(delta[years == yr]) for yr in ordered])
    counts = np.array([np.count_nonzero(years == yr) for yr in ordered])
    n = len(ordered)
    rng = np.random.default_rng(20261216)
    exceed = 0
    for start in range(0,99999,5000):
        m = min(5000,99999-start)
        starts = rng.integers(n, size=(m,math.ceil(n/block)))
        idx = ((starts[:,:,None]+np.arange(block))%n).reshape(m,-1)[:,:n]
        averages = sums[idx].sum(axis=1)/counts[idx].sum(axis=1)
        exceed += int(np.count_nonzero(averages >= 2*delta.mean()))
    return (1+exceed)/100000


def diagnostics(axis, cases, rows):
    for sample in (cases,rows):
        prev = date.min
        n = 0
        for r in sample:
            if r["origin"] > prev:
                n += 1
                prev = r["mature"]
        print(axis, "origins, separated, positive, lower/upper, straddling:",len(sample), n, sum(r["y"] for r in sample),
              np.mean([r["lower"] for r in sample]), np.mean([r["upper"] for r in sample]),
              sum(r["lower"] < r["upper"] for r in sample))
    years = np.array([int(r["target"][:4]) for r in rows])
    best = np.array([r["best"] for r in rows])
    worst = np.array([r["worst"] for r in rows])
    hits = sum(r["y"] for r in rows)
    support = len(rows)>=60 and len(set(years))>=12 and n>=20 and min(hits,len(rows)-hits)>=15
    print("Support",support,"years",len(set(years)),"best/worst",best.mean(),worst.mean())
    for ref in REFS:
        loss = np.array([(r["y"]-r[ref])**2 for r in rows])
        print(axis,ref,"Brier",loss.mean(),"worst gain",1-worst.sum()/loss.sum())
        for length in (1,2):
            yield dict(axis=axis,ref=ref,block=length,n=len(rows),p=bootstrap(loss-worst,years,length))


def save(name, rows):
    folder = ROOT/"r1554"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w",encoding="utf8",newline="") as out:
        writer = csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    output, tests = [], []
    for axis, data in read().items():
        cases = [dict(origin=r[2], mature=r[3], y=event(axis,r[6]), lower=r[7], upper=r[8]) for r in data]
        rows = list(score(axis,data))
        output.extend(rows)
        tests.extend(diagnostics(axis,cases,rows))
    print("Total",len(output),len(tests),"passes",sum(r["p"]*96<=.05 for r in tests))
    save("independent.csv",output)
    save("independent_tests.csv",tests)
