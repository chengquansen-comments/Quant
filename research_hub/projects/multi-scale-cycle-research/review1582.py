"""ECB-SPF-DIRECT 1.1. Independent EUR/USD replay, using the third-quarter-ahead assumption."""
import csv
import hashlib
import json
import math
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import date, timedelta
from io import BytesIO, TextIOWrapper
from pathlib import Path
from statistics import fmean, median
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parent
ASOF = date(2026, 12, 16)
DAY = timedelta(days=1)
PAIRS = (("agg","hold"),("agg","median"),("agg","recent"),("median","hold"),
         ("Sx","S"),("Sx","hold"),("Cx","C"),("Cx","hold"))


def verified(filename, fingerprint):
    raw = (ROOT / filename).read_bytes()
    if hashlib.sha256(raw).hexdigest() != fingerprint:
        raise ValueError(filename)
    return raw


def quarter(period):
    y,q = map(int,period.split("Q"))
    assert 1 <= q <= 4
    return 4*y + q-1


def begin(q):
    return date(q//4, 3*(q%4)+1, 1)


def surveys():
    index = json.loads((ROOT/"r1522/sources.json").read_bytes())
    name = "SPF_microdata_by_variable.zip"
    raw = verified(".local/spf1522/"+name,index[name]["sha256"])
    rounds, published, panel = {}, {}, defaultdict(dict)
    with ZipFile(BytesIO(raw)) as archive:
        for key in ("0_Round_dates.csv", "6_Assumptions.csv"):
            assert archive.namelist().count(key)==1
        with TextIOWrapper(archive.open("0_Round_dates.csv"),encoding="utf-8-sig",newline="") as f:
            for row in csv.DictReader(f):
                period = row["ref_round"]
                if period >= "2002Q1" and row["publication_date"] not in ("","NA"):
                    assert period not in rounds
                    rounds[period] = (date.fromisoformat(row["end_date"]), date.fromisoformat(row["publication_date"]))
        with TextIOWrapper(archive.open("6_Assumptions.csv"),encoding="utf-8-sig",newline="") as f:
            for row in csv.DictReader(f):
                period = row["ref_round"]
                if (period not in rounds or row["table_name"] != "Point" or row["fct_topic"] != "ASSU_USDEUR"
                        or row["target_period_type"] != "Q_QUARTER_3_AHEAD"):
                    continue
                key = row["forecaster_id"]
                if key != "AGG" and not key.isdigit():
                    continue
                value = float(row["value"])
                target = quarter(row["target_period"])
                assert target == quarter(period)+3 and math.isfinite(value) and value > 0
                if key == "AGG":
                    assert period not in published
                    published[period] = (target,value)
                else:
                    assert int(key) not in panel[period]
                    panel[period][int(key)] = value
    assert set(rounds) == set(published) == set(panel)
    out = []
    for period,(close,release) in sorted(rounds.items()):
        assert close <= release
        target, aggregate = published[period]
        out.append((period, close, release, target, aggregate, median(panel[period].values())))
    return out


def market():
    index = json.loads((ROOT/"r1215/inputs.json").read_bytes())
    raw = verified(".local/eurofx1215.zip",index["sha256"])
    rates = {}
    with ZipFile(BytesIO(raw)) as archive:
        with TextIOWrapper(archive.open("eurofxref-hist.csv"),encoding="utf-8-sig",newline="") as f:
            for row in csv.DictReader(f):
                d = date.fromisoformat(row["Date"])
                price = float(row["USD"])
                assert d not in rates and math.isfinite(price) and price > 0
                rates[d] = price
    dates = sorted(rates)
    assert (len(dates),str(dates[0]),str(dates[-1])) == (index["days"],index["first"],index["end"])
    return dates, np.array([rates[d] for d in dates])


def log_ratio(a,b):
    return 100*math.log(a/b)


def build(records, days, levels, measure):
    changes = 100*np.log(levels[1:]/levels[:-1])
    for period, close, release, target, agg, vote in records:
        i = bisect_right(days,release)
        k = bisect_right(days,close)-1
        if i >= len(days) or i < 63 or k < 0:
            continue
        assert days[k] <= close < days[k+1] and days[i-1] <= release < days[i]
        if measure == "fixed":
            if i+252 >= len(days):
                continue
            end, realized = days[i+252], levels[i+252]
            mature = end + 3*DAY
        else:
            first, end = begin(target), begin(target+1)-DAY
            mature = end + 7*DAY
            if mature >= ASOF:
                continue
            left, right = bisect_left(days,first),bisect_right(days,end)
            assert i < left < right and days[right-1]<=end<=days[-1]
            realized = fmean(levels[left:right]) if measure == "avg" else levels[right-1]
        if mature >= ASOF:
            continue
        origin = days[i]
        x = []
        for n in (21,5,63):
            window = changes[i-n:i]
            change = math.fsum(window)
            assert math.isclose(change,log_ratio(levels[i],levels[i-n]),abs_tol=1e-10)
            x.extend((change, .5*math.log(float(np.mean(window**2)))))
        estimate = log_ratio(agg,levels[i])
        x.extend((log_ratio(levels[i],levels[k]),(release-close).days,estimate))
        yield dict(period=period,origin=origin,end=end,mature=mature,truth=log_ratio(realized,levels[i]),
                   agg=estimate,median=log_ratio(vote,levels[i]),recent=log_ratio(fmean(levels[i-20:i+1]),levels[i]),
                   hold=0.,x=x)


def predict(data,measure):
    x = np.array([r["x"] for r in data])
    y = np.array([r["truth"] for r in data])
    maturity = np.array([r["mature"] for r in data])
    assert np.isfinite(x).all() and np.isfinite(y).all()
    designs = dict(S=[0,1],C=list(range(8)),Sx=[0,1,8],Cx=list(range(9)))
    for i,r in enumerate(data):
        keep = maturity < r["origin"]
        n = int(keep.sum())
        if n < 24:
            continue
        assert max(maturity[keep]) < r["origin"] < r["end"] < r["mature"] < ASOF
        out = dict(period=r["period"],measure=measure,origin=r["origin"],end=r["end"],n_train=n)
        out.update((k,r[k]) for k in ("truth","agg","median","recent","hold"))
        ybar = y[keep].mean()
        for key,cols in designs.items():
            train = x[keep][:,cols]
            center,sd = train.mean(axis=0),train.std(axis=0)
            sd[sd<1e-12]=1
            z = (train-center)/sd
            a = np.vstack([z,2*np.eye(len(cols))])
            b = np.r_[y[keep]-ybar, np.zeros(len(cols))]
            beta = np.linalg.lstsq(a,b,rcond=None)[0]
            out[key] = float(ybar+(x[i,cols]-center)/sd @ beta)
        yield out


def bootstrap(delta,years,length):
    keys = np.unique(years)
    totals = np.array([math.fsum(delta[years==k]) for k in keys])
    counts = np.array([np.count_nonzero(years==k) for k in keys])
    rng = np.random.default_rng(20261216)
    n = len(keys)
    exceed = 0
    for offset in range(0,99999,5000):
        batch = min(5000,99999-offset)
        start = rng.integers(n,size=(batch,math.ceil(n/length)))
        idx = ((start[:,:,None]+np.arange(length))%n).reshape(batch,-1)[:,:n]
        statistic = totals[idx].sum(axis=1)/counts[idx].sum(axis=1)
        exceed += int(np.count_nonzero(statistic >= 2*delta.mean()))
    return (1+exceed)/100000


def tests(rows):
    measure = rows[0]["measure"]
    years = np.array([r["end"].year for r in rows])
    for lag in (0,3 if measure == "fixed" else 7):
        until, n = date.min,0
        for row in rows:
            if until < row["origin"]:
                until = row["end"] + lag*DAY
                n += 1
        print(measure,len(rows),rows[0]["period"],rows[-1]["period"],"years",len(set(years)),"lag",lag,"separate",n)
    for model,ref in PAIRS:
        a,b = (np.abs([r["truth"]-r[name] for r in rows]) for name in (model,ref))
        print(model,ref,"gains",1-np.sum(a**2)/np.sum(b**2),1-a.mean()/b.mean())
        for length in (1,2):
            p = bootstrap(b**2-a**2,years,length)
            yield dict(measure=measure,model=model,ref=ref,block=length,n=len(rows),p=p)


def save(name,rows):
    folder = ROOT/"r1582"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w",encoding="utf8",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    feeds = (surveys(), *market())
    output,checks = [],[]
    for measure in ("avg","end","fixed"):
        data = list(build(*feeds,measure))
        rows = list(predict(data,measure))
        output.extend(rows)
        checks.extend(tests(rows))
    save("independent.csv",output)
    save("independent_tests.csv",checks)
    print("Total forecasts, tests, passes:",len(output),len(checks),sum(t["p"]*768<=.05 for t in checks))
    print("Minimum p",min(checks,key=lambda t:t["p"]))
