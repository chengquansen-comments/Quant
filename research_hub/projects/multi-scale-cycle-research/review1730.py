"""HICP-BEFORE-FLASH 1.1. Independent historical replay and fixed forward calculation."""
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
from urllib.parse import parse_qs, urlparse
from zipfile import ZipFile

import numpy as np


ROOT = Path(__file__).resolve().parent
HASHES = {
    "r1637/earlier.csv": "1d9098956213127a5fb09e1d12113a120f79631341c3a316caff57e81b888433",
    "r1631/published.csv": "67ad4733c4aa40cdf93977bd900949a9cb87d33e465aa0701d31e27297d568af",
    "r1652/production.csv": "ed3365bcae8bd64f86af07fe3bd910622638c6170c7f4d2e86176c6a901356eb",
    "r1696/long.csv": "7c6e9eef639f4e28de880671efd51223eec33f95cfad1269798ea1adc3a32575",
    "r1601/archive.csv": "d8699b71ab2f2fc63704146f5172f7b6b40e6b041dc25500599740649e97640a",
}
PAIRS = (("Sx","S"), ("Cx","C"), ("Sx","zero"), ("Cx","zero"), ("Cx","U"), ("Cx","inverse"), ("Cx","Sx"))
DAY = timedelta(days=1)


def month(ym):
    y,m = map(int,ym.split("-"))
    assert 1 <= m <= 12
    return 12*y+m-1


def stamp(m):
    return f"{m//12:04d}-{1+m%12:02d}"


FORWARD = month("2026-12")
OMIT = {month("2026-01"), month("2026-02"), month("2026-03")}


def table(filename):
    b = (ROOT/filename).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(b).hexdigest()!=HASHES[filename]:
        raise ValueError(filename)
    return csv.DictReader(b.decode("utf-8-sig").splitlines())


def macro():
    price = {}
    flash = {}
    for old, file in ((True,"r1637/earlier.csv"),(False,"r1631/published.csv")):
        for r in table(file):
            if (r["period"]<="2017-07") != old:
                continue
            dt = date.fromisoformat(r["day"])
            t, value = month(r["period"]),float(r["value"])
            assert dt not in price and r["release"] in ("FLS","FIN")
            pending = int(r["release"]=="FLS")
            price[dt] = t,value,pending
            if pending:
                assert t not in flash
                flash[t] = dt,value
    industry = {date.fromisoformat(r["day"]):(month(r["period"]), float(r["rate"])) for r in table("r1652/production.csv")}
    money = defaultdict(dict)
    for r in table("r1696/long.csv"):
        if r["current"] and r["axis"] in ("M1","M3"):
            dt = date.fromisoformat(r["day"])
            assert r["axis"] not in money[dt]
            money[dt][r["axis"]] = float(r["current"])
    return price, flash, industry, money


def fx():
    registry = json.loads((ROOT/"r1215/inputs.json").read_bytes())
    raw = (ROOT/".local/eurofx1215.zip").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=registry["sha256"]:
        raise ValueError("EUR/USD source mismatch")
    levels = {}
    with ZipFile(BytesIO(raw)) as archive:
        with TextIOWrapper(archive.open("eurofxref-hist.csv"),encoding="utf-8-sig") as stream:
            for r in csv.DictReader(stream):
                d = date.fromisoformat(r["Date"])
                assert d not in levels and float(r["USD"])>0
                levels[d] = float(r["USD"])
    assert len(levels)==registry["days"]
    return levels


def energy():
    usd = fx()
    fixes = sorted(usd)
    vintages = {}
    for rec in table("r1601/archive.csv"):
        raw = (ROOT/".local/crude1583"/rec["file"]).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=rec["sha256"]:
            raise ValueError(rec["file"])
        source = csv.reader(raw.decode("utf-8-sig").splitlines())
        header = next(source)
        assert header[0]=="observation_date"
        columns = []
        for name in header[1:]:
            series, stamp_id = name.split("_")
            day = datetime.strptime(stamp_id,"%Y%m%d").date()
            assert series==rec["series"]=="DCOILBRENTEU" and day not in vintages
            vintages[day] = {}
            columns.append(day)
        assert len(columns)==int(rec["n"])
        assert list(map(str,columns))==parse_qs(urlparse(rec["url"]).query)["vintage_date"][0].split(",")
        for row in source:
            d = date.fromisoformat(row[0])
            for day, raw_price in zip(columns,row[1:],strict=True):
                if raw_price not in ("", "."):
                    assert d <= day and d not in vintages[day] and float(raw_price)>0
                    fix = fixes[bisect_right(fixes,d)-1]
                    assert fix<=d
                    vintages[day][d] = float(raw_price)/usd[fix]
    changes = {}
    for day, observations in sorted(vintages.items()):
        recent = max(observations)
        old = max(d for d in observations if d<=recent-28*DAY)
        changes[day] = 100*math.log(observations[recent]/observations[old])
    return changes


def inputs(raw, oil, cut, wait):
    prices, flash, industry, money = raw
    reports = sorted(prices)
    factory, liquidity, editions = map(sorted,(industry,money,oil))
    for t in range(month("2012-07"),FORWARD+1):
        if t in OMIT or (t==FORWARD and cut!=15):
            continue
        origin = date(t//12,t%12+1,cut)
        visible = {}
        day = None
        for day in reports[:bisect_right(reports,origin)]:
            ref, latest, pending = prices[day]
            visible[ref] = latest
        assert day<=origin and ref < t
        trend = round(latest-visible[ref-3],5)
        inverse = round(visible[ref-12]-visible[t-12],5)
        i = bisect_right(factory,origin)
        previous = [industry[d] for d in factory[i-3:i]]
        assert len(previous)==3 and previous[-1][0]==previous[1][0]+1==previous[0][0]+2
        growth = math.fsum(100*math.log1p(v/100) for _,v in previous)
        liquid = money[liquidity[bisect_right(liquidity,origin)-1]]
        cutoff = origin-wait*DAY
        old_cutoff = cutoff.replace(year=cutoff.year-1)
        oil_day = editions[bisect_left(editions,cutoff)-1]
        old_day = editions[bisect_left(editions,old_cutoff)-1]
        assert oil_day<cutoff and old_day<old_cutoff
        change = oil[oil_day]-oil[old_day]
        x = [latest,trend,pending,t-ref,previous[-1][1],growth,liquid["M1"],liquid["M3"],inverse,change]
        if t==FORWARD:
            mature,truth = None,None
        else:
            mature,value = flash[t]
            assert origin < mature
            truth = value-latest
        yield dict(target=stamp(t),origin=origin,mature=mature,oil_day=oil_day,old_day=old_day,
                   change=change,truth=truth,latest=latest,inverse=inverse,x=x)


def score(cases,cut,wait):
    columns = dict(S=list(range(4)),C=list(range(9)),Sx=[0,1,2,3,9],Cx=list(range(10)))
    prior = []
    for current in cases:
        training = [r for r in prior if r["mature"]<current["origin"]]
        if current["truth"] is not None:
            prior.append(current)
        if len(training)<36:
            continue
        y = np.array([r["truth"] for r in training])
        x = np.array([r["x"] for r in training])
        assert x.shape[1]==10 and np.isfinite(x).all() and np.isfinite(y).all()
        out = dict(target=current["target"],cut=cut,wait=wait,origin=current["origin"],mature=current["mature"],
                   oil_day=current["oil_day"],old_day=current["old_day"],n_train=len(y),change=current["change"],
                   truth=current["truth"],zero=0.,U=float(y.mean()),inverse=current["inverse"])
        for key,idx in columns.items():
            train = x[:,idx]
            mu,sd = train.mean(axis=0),train.std(axis=0)
            sd[sd<1e-12]=1.
            design = np.vstack([(train-mu)/sd,2*np.eye(len(idx))])
            response = np.r_[y-y.mean(),np.zeros(len(idx))]
            beta = np.linalg.lstsq(design,response,rcond=None)[0]
            out[key] = float(y.mean()+(np.asarray(current["x"])[idx]-mu)/sd @ beta)
        if out["truth"] is None:
            fwd = {k:out[k] for k in ("target","cut","wait")}
            fwd["latest"] = current["latest"]
            for k in columns:
                fwd[k] = out[k]+current["latest"]
            yield fwd
        else:
            yield out


def bootstrap(delta,years,block):
    keys=np.unique(years)
    sums=np.array([math.fsum(delta[years==k]) for k in keys])
    counts=np.array([np.count_nonzero(years==k) for k in keys])
    n=len(keys)
    rng=np.random.default_rng(20261216)
    exceed=0
    for start in range(0,99999,5000):
        size=min(5000,99999-start)
        draws=rng.integers(n,size=(size,math.ceil(n/block)))
        idx=((draws[:,:,None]+np.arange(block))%n).reshape(size,-1)[:,:n]
        sample=sums[idx].sum(axis=1)/counts[idx].sum(axis=1)
        exceed+=int((sample>=2*delta.mean()).sum())
    return (1+exceed)/100000


def tests(rows,cut,wait):
    years=np.array([int(r["target"][:4]) for r in rows])
    print(cut,wait,len(rows),rows[0]["target"],rows[-1]["target"],len(set(years)))
    for model,ref in PAIRS:
        a,b=(np.abs([r["truth"]-r[k] for r in rows]) for k in (model,ref))
        print(model,ref,"MSE MAE",round(1-(a@a)/(b@b),6),round(1-a.sum()/b.sum(),6))
        for block in (1,2):
            p=bootstrap(b*b-a*a,years,block)
            yield dict(cut=cut,wait=wait,model=model,ref=ref,block=block,n=len(rows),p=p)


def save(name,rows):
    folder=ROOT/"r1730"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w",encoding="utf8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    raw,oil=macro(),energy()
    print("Validated Brent editions",len(oil))
    output,checks,forward=[],[],[]
    for cut,wait in product((15,25),(0,7)):
        data=list(inputs(raw,oil,cut,wait))
        rows=list(score(data,cut,wait))
        if cut==15:
            forward.append(rows.pop())
        assert all(r["target"]<"2026-12" for r in rows)
        output.extend(rows)
        checks.extend(tests(rows,cut,wait))
    save("independent.csv",output)
    save("independent_tests.csv",checks)
    save("independent_forward.csv",forward)
    print("History, forward, tests",len(output),len(forward),len(checks))
    for cut,wait in product((15,25),(0,7)):
        group=[t for t in checks if t["cut"]==cut and t["wait"]==wait]
        print(cut, wait, "adjusted successes",sum(t["p"]*112<=.05 for t in group), "min/max p",
              min(t["p"] for t in group),max(t["p"] for t in group))
