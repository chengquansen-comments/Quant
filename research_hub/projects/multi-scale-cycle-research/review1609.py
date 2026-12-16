"""BRENT-CLOCK 1.1. Independent first-seen quote queue and same-vintage quarterly outcomes."""
import csv
import hashlib
import json
import math
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import date, datetime, timedelta
from io import BytesIO, TextIOWrapper
from itertools import product
from pathlib import Path
from statistics import fmean, median
from urllib.parse import parse_qs, urlparse
from zipfile import ZipFile

import numpy as np


ROOT = Path(__file__).resolve().parent
DAY = timedelta(days=1)
REFS = ("hold","stale","recent","median")


def quarter(s):
    year, q = map(int,s.split("Q"))
    assert 1<=q<=4
    return 4*year+q-1


def first(q):
    return date(q//4,1+3*(q%4),1)


def documents():
    manifest = (ROOT/"r1601/archive.csv").read_bytes().replace(b"\r\n",b"\n")
    if hashlib.sha256(manifest).hexdigest() != "d8699b71ab2f2fc63704146f5172f7b6b40e6b041dc25500599740649e97640a":
        raise ValueError("Unexpected Brent registry")
    versions = {}
    files = set()
    for r in csv.DictReader(manifest.decode("utf-8-sig").splitlines()):
        path = ROOT/".local/crude1583"/r["file"]
        blob = path.read_bytes()
        if hashlib.sha256(blob).hexdigest()!=r["sha256"]:
            raise ValueError(path.name)
        assert path not in files and r["series"]=="DCOILBRENTEU"
        files.add(path)
        csv_rows = csv.reader(blob.decode("utf-8-sig").splitlines())
        header = next(csv_rows)
        assert header[0] == "observation_date"
        stamps = []
        for col in header[1:]:
            name,suffix = col.rsplit("_",1)
            v = datetime.strptime(suffix,"%Y%m%d").date()
            assert name == r["series"] and v not in versions
            stamps.append(v)
            versions[v] = {}
        expected = parse_qs(urlparse(r["url"]).query)["vintage_date"][0].split(",")
        assert list(map(str,stamps)) == expected and len(stamps)==int(r["n"])
        assert (expected[0],expected[-1])==(r["start"],r["end"])
        for line in csv_rows:
            day = date.fromisoformat(line[0])
            for v, item in zip(stamps,line[1:],strict=True):
                if item not in ("","."):
                    assert day <= v and day not in versions[v]
                    price = float(item)
                    assert math.isfinite(price) and price > 0
                    versions[v][day] = price
    print("Verified files and vintages:",len(files),len(versions))
    return versions


def quotes(versions):
    known, queue = {}, {}
    previous = None
    late = revised = 0
    for v, data in sorted(versions.items()):
        for d, price in sorted(data.items()):
            if d in known:
                revised += int(known[d] != price)
                continue
            known[d] = price
            if previous is None:
                continue
            if d <= previous:
                late += 1
            else:
                queue[d] = v, price
        previous = max(data)
    assert list(queue)==sorted(queue)
    print("Live quote count, newly filled older dates, later values differing from first:",len(queue),late,revised)
    return queue


def assumptions():
    file = "SPF_microdata_by_variable.zip"
    index = json.loads((ROOT/"r1522/sources.json").read_bytes())
    raw = (ROOT/".local/spf1522"/file).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=index[file]["sha256"]:
        raise ValueError(file)
    dates, aggregated, by_id = {}, {}, defaultdict(dict)
    with ZipFile(BytesIO(raw)) as book:
        assert all(book.namelist().count(f)==1 for f in ("0_Round_dates.csv","6_Assumptions.csv"))
        with TextIOWrapper(book.open("0_Round_dates.csv"),encoding="utf-8-sig",newline="") as stream:
            for row in csv.DictReader(stream):
                if row["publication_date"] not in ("","NA") and row["end_date"] not in ("","NA"):
                    dates[row["ref_round"]] = date.fromisoformat(row["end_date"]),date.fromisoformat(row["publication_date"])
        with TextIOWrapper(book.open("6_Assumptions.csv"),encoding="utf-8-sig",newline="") as stream:
            for r in csv.DictReader(stream):
                if (r["fct_topic"]!="ASSU_OILUSD" or r["target_period_type"]!="Q_QUARTER_3_AHEAD"
                        or r["table_name"]!="Point" or r["value"] in ("","NA")):
                    continue
                period = r["ref_round"]
                if period not in dates:
                    continue
                target = quarter(r["target_period"])
                assert quarter(period)+3==target
                value = float(r["value"])
                assert value>0 and math.isfinite(value)
                if r["forecaster_id"] == "AGG":
                    assert period not in aggregated
                    aggregated[period] = target,value
                elif r["forecaster_id"].isdigit():
                    ident = int(r["forecaster_id"])
                    assert ident not in by_id[period]
                    by_id[period][ident] = value
    assert set(aggregated)==set(by_id)
    return [(period,*dates[period],*aggregated[period],median(by_id[period].values())) for period in sorted(aggregated)]


def build(versions, queue, surveys):
    days, vintage_days = sorted(queue),sorted(versions)
    for period, submission, day, target, agg, vote in surveys:
        assert submission <= day
        if vintage_days[0] >= submission or vintage_days[0] >= day:
            continue
        pre = vintage_days[bisect_left(vintage_days,day)-1]
        old = [versions[pre][k] for k in sorted(versions[pre])]
        assert len(old)>=21 and pre<day
        stale, recent = old[-1], fmean(old[-21:])
        start = first(target)
        finish = first(target+1)-DAY
        # The first vintage crossing the quarter end fixes both quarterly results.
        beyond = bisect_right(days,finish)
        quarter_results = []
        if beyond < len(days):
            release = queue[days[beyond]][0]
            book = versions[release]
            assert release > finish and all(max(versions[v])<=finish for v in vintage_days if v<release)
            prices = [book[d] for d in sorted(book) if start<=d<=finish]
            if len(prices)>=55:
                quarter_results = [("avg",finish,release,fmean(prices)), ("end",finish,release,prices[-1])]
            else:
                print("Short quarter",period,release,len(prices))
        for delay in (0,1):
            i = bisect_right(days,day)+delay
            if i >= len(days):
                continue
            origin = days[i]
            seen, base = queue[origin]
            assert day < origin <= seen
            outcomes = quarter_results.copy()
            if i+252 < len(days):
                endpoint = days[i+252]
                maturity, value = queue[endpoint]
                outcomes.append(("fixed",endpoint,maturity,value))
            for measure,end,mature,truth in outcomes:
                assert seen<end<=mature
                levels = dict(truth=truth,agg=agg,median=vote,hold=base,stale=stale,recent=recent)
                result = {k:100*math.log(v/base) for k,v in levels.items()}
                yield dict(period=period,measure=measure,delay=delay,day=day,origin=origin,
                           seen=seen,end=end,mature=mature,**result)


def bootstrap(delta,years,length):
    groups = sorted(set(years.tolist()))
    n = len(groups)
    count = np.array([np.count_nonzero(years==k) for k in groups])
    sums = np.array([math.fsum(delta[years==k]) for k in groups])
    rng = np.random.default_rng(20261216)
    exceed = 0
    for start in range(0,99999,5000):
        batch = min(5000,99999-start)
        blocks = rng.integers(n,size=(batch,math.ceil(n/length)))
        idx = ((blocks[:,:,None]+np.arange(length))%n).reshape(batch,-1)[:,:n]
        means = sums[idx].sum(axis=1)/count[idx].sum(axis=1)
        exceed += int(np.count_nonzero(means>=2*delta.mean()))
    return (1+exceed)/100000


def audit(rows,measure,delay):
    sample = [r for r in rows if r["measure"]==measure and r["delay"]==delay]
    years = np.array([r["end"].year for r in sample])
    print(measure,delay,len(sample),sample[0]["period"],sample[-1]["period"],"years",len(set(years)))
    for a,b in (("day","mature"),("origin","mature"),("origin","end")):
        kept = []
        for r in sorted(sample,key=lambda s:s[b]):
            if not kept or kept[-1][b] < r[a]:
                kept.append(r)
        print(a,b,"strictly disjoint",len(kept))
    y = np.array([r["truth"] for r in sample])
    print("Positive, negative",int((y>0).sum()),int((y<0).sum()))
    a = np.abs([r["truth"] - r["agg"] for r in sample])
    for key in REFS:
        b = np.abs([r["truth"] - r[key] for r in sample])
        print(key,"MSE and MAE gains",1-np.sum(a**2)/np.sum(b**2),1-a.sum()/b.sum())
        for length in (1,2):
            p = bootstrap(b*b-a*a,years,length)
            yield dict(measure=measure,delay=delay,ref=key,block=length,n=len(sample),p=p)


def save(name, rows):
    folder = ROOT/"r1609"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w",encoding="utf8",newline="") as stream:
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    versions = documents()
    rows = list(build(versions,quotes(versions),assumptions()))
    checks = []
    for measure,delay in product(("avg","end","fixed"),(0,1)):
        checks.extend(audit(rows,measure,delay))
    print("Rows, tests, passes",len(rows),len(checks),sum(r["p"]*192<=.05 for r in checks))
    print("Minimum p",min(checks,key=lambda r:r["p"]))
    save("independent.csv", rows)
    save("independent_tests.csv",checks)
