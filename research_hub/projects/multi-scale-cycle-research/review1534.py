"""ECB-SAME-TARGET-LEAD 1.1: independent same-year revision replay without exporting individual records."""
import csv
import hashlib
import json
import math
from bisect import bisect_right
from collections import defaultdict
from datetime import date, timedelta
from io import BytesIO, TextIOWrapper
from pathlib import Path
from statistics import fmean
from zipfile import ZipFile

import numpy as np


ROOT = Path(__file__).resolve().parent
LAST_ORIGIN = date(2026, 9, 10)
HASHES = {
    "r1497/independent_inputs.csv": "664cff4d2b7adc549077cdb129c8ab763f59d9f3feaa0d72a1c69a7549cc22af",
    "r1516/dates.csv": "ba8cacb9016bb1b10df82a29ab2d699d865dac6651c3caf524ffac86a5bf638b",
    "r1217/map.csv": "7fae30a1393e5b711c13a3f20af637d7fee11be37be3d8e626fa27acbe6c7277",
    "r1522/sources.json": "1beed025e2fc9065b5222a905980e82d967e403717a756196d131545eb0d1d91",
}
TYPES = {f"A_YEAR_{k}_AHEAD" for k in (0, 1, 2)}
MEMBERS = ("0_Round_dates.csv","1_HICP.csv","3_RGDP.csv")
PAIRS = (("Sx","S"), ("Cx","C")) + tuple((a,b) for a in ("Sx","Cx") for b in ("U","zero","hold","seasonal"))


def quarter(text):
    year, q = map(int,text.split("Q"))
    assert 1 <= q <= 4
    return 4*year + q-1


def label(q):
    return f"{q//4}Q{q%4+1}"


def read(name):
    data = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != HASHES[name]:
        raise ValueError(name)
    return data.decode("utf8")


def table(name):
    return csv.DictReader(read(name).splitlines())


def spf():
    name = "SPF_microdata_by_variable.zip"
    source = json.loads(read("r1522/sources.json"))[name]
    data = (ROOT / ".local/spf1522" / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != source["sha256"]:
        raise ValueError(name)
    calendar, values = {}, {}
    with ZipFile(BytesIO(data)) as book:
        # The archive also has absolute paths. Read only the exact relative members into memory.
        for member in MEMBERS:
            assert book.namelist().count(member) == 1
            with TextIOWrapper(book.open(member),encoding="utf-8-sig",newline="") as text:
                if member == MEMBERS[0]:
                    for row in csv.DictReader(text):
                        q = quarter(row["ref_round"])
                        if "NA" not in (row["publication_date"], row["start_date"]):
                            first = date.fromisoformat(row["start_date"])
                            published = date.fromisoformat(row["publication_date"])
                            assert first <= published and q not in calendar
                            calendar[q] = first, published
                else:
                    topic = member.split("_")[1].split(".")[0]
                    estimates = defaultdict(dict)
                    for row in csv.DictReader(text):
                        if row["table_name"] != "Point" or row["target_period_type"] not in TYPES:
                            continue
                        person = row["forecaster_id"]
                        if not person.isdigit():
                            continue
                        assert row["fct_topic"] == topic
                        q = quarter(row["ref_round"])
                        year = int(row["target_period"])
                        forecast = float(row["value"])
                        cell = estimates[q,year]
                        assert int(person) not in cell and math.isfinite(forecast)
                        cell[int(person)] = forecast
                    values[topic] = dict(estimates)
    return calendar, values


def upstream():
    surveys = {quarter(r["period"]): [int(r[k]) for k in ("supplyB3","demandB3","supplyF3","demandF3")]
               for r in table("r1497/independent_inputs.csv")}
    released = {quarter(r["period"]): date.fromisoformat(r["resolved"])
                for r in table("r1516/dates.csv") if r["resolved"]}
    by_day = defaultdict(list)
    for r in table("r1217/map.csv"):
        by_day[date.fromisoformat(r["decision"])].append(
            (date.fromisoformat(r["effective"]),float(r["delta"]),float(r["level"])))
    actions = {}
    for d, rows in sorted(by_day.items()):
        net = math.fsum(row[1] for row in rows)
        if abs(net) > 1e-12:
            actions[d] = (net,max(rows,key=lambda r:r[0])[2])
    return surveys, released, actions


def comparison(source, q1, q2, year):
    before, after = source.get((q1,year),{}), source.get((q2,year),{})
    common = before.keys() & after.keys()
    if not common:
        return None
    level = fmean(after.values())
    fixed = level - fmean(before.values())
    within = fmean(after[k] - before[k] for k in common)
    return level, fixed, within


def panel(calendar, panels, surveys, released, actions):
    decisions = sorted(actions)
    for q in sorted(surveys):
        if q not in released or q-1 not in surveys or q not in calendar or q+2 not in calendar:
            continue
        origin = max(released[q], calendar[q][1])
        if origin > LAST_ORIGIN:
            continue
        start, mature = calendar[q+2]
        if start <= origin or q-1 not in calendar or calendar[q-1][1] > origin:
            continue
        year = q//4 + 1
        recent = comparison(panels["RGDP"], q-1, q, year)
        prices = comparison(panels["HICP"], q-1, q, year)
        future = comparison(panels["RGDP"], q, q+2, year)
        if recent is None or prices is None or future is None:
            continue
        level = actions[decisions[bisect_right(decisions, origin)-1]][1]
        prior = math.fsum(net for d,(net,_) in actions.items() if origin-timedelta(days=93) < d <= origin)
        x = [recent[0], recent[1], 8-(q%4+1), *surveys[q][:2],
             prices[0], prices[1], recent[2], prices[2], level, prior, *surveys[q-1][2:], *surveys[q][2:]]
        assert origin < start <= mature and len(x)==15
        yield dict(q=q, year=year, origin=origin, mature=mature, x=x, all=future[1], within=future[2])


def predictions(data, method):
    x = np.array([r["x"] for r in data])
    y = np.array([r[method] for r in data])
    quarters = np.array([r["q"] for r in data])
    dates = np.array([r["mature"] for r in data])
    assert np.isfinite(x).all() and np.isfinite(y).all()
    assert all(a["origin"]<b["origin"] for a,b in zip(data,data[1:]))
    models = dict(S=list(range(5)), C=list(range(13)), Sx=[*range(5),13,14], Cx=list(range(15)))
    for i, r in enumerate(data):
        keep = dates < r["origin"]
        n = int(keep.sum())
        if n < 24:
            continue
        seasonal = keep & ((quarters%4)==r["q"]%4)
        assert seasonal.any() and not keep[i] and max(dates[keep]) < r["origin"]
        avg = y[keep].mean()
        out = dict(period=label(r["q"]), year=r["year"], origin=r["origin"], mature=dates[i],
                   last=max(dates[keep]), n_train=n, method=method, y=y[i], U=avg, zero=0,
                   hold=x[i,1 if method=="all" else 7], seasonal=y[seasonal].mean())
        for key,cols in models.items():
            train = x[keep][:,cols]
            mean = train.mean(axis=0)
            sd = train.std(axis=0,ddof=0)
            sd[sd<1e-12]=1
            matrix = np.vstack([(train-mean)/sd, 2*np.eye(len(cols))])
            target = np.r_[y[keep]-avg,np.zeros(len(cols))]
            coef = np.linalg.lstsq(matrix,target,rcond=None)[0]
            out[key] = float(avg+(x[i,cols]-mean)/sd @ coef)
        yield out


def bootstrap(delta, years, length):
    ordered = np.unique(years)
    sums = np.array([math.fsum(delta[years==year]) for year in ordered])
    counts = np.array([np.count_nonzero(years==year) for year in ordered])
    n = len(ordered)
    rng = np.random.default_rng(20261216)
    exceed = 0
    for start in range(0,99999,5000):
        batch = min(5000,99999-start)
        starts = rng.integers(n,size=(batch, math.ceil(n/length)))
        idx = ((starts[:,:,None]+np.arange(length))%n).reshape(batch,-1)[:,:n]
        means = sums[idx].sum(axis=1)/counts[idx].sum(axis=1)
        exceed += int((means>=2*delta.mean()).sum())
    return (exceed+1)/100000


def assess(rows):
    years = np.array([r["year"] for r in rows])
    print(rows[0]["method"],len(rows),len(set(years)), rows[0]["period"],rows[-1]["period"])
    for model,ref in PAIRS:
        a,b = (np.abs([r[k]-r["y"] for r in rows]) for k in (model,ref))
        print(model,ref,"MSE, MAE gains",1-np.sum(a*a)/np.sum(b*b),1-a.sum()/b.sum())
        if rows[0]["method"]=="within":
            for block in (1,2):
                p = bootstrap(b*b-a*a, years,block)
                yield dict(model=model,ref=ref,block=block,n=len(rows),p=p)


def save(filename, rows):
    folder = ROOT / "r1534"
    folder.mkdir(exist_ok=True)
    with (folder/filename).open("w", encoding="utf8",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    cases = list(panel(*spf(), *upstream()))
    print("Complete cases",len(cases))
    output, tests = [], []
    for method in ("all","within"):
        rows = list(predictions(cases,method))
        output.extend(rows)
        tests.extend(assess(rows))
    assert len(tests)==20
    print("Tests",len(tests),"adjusted passes",sum(r["p"]*240<=.05 for r in tests),"min",min(r["p"] for r in tests))
    save("independent.csv",output)
    save("independent_tests.csv",tests)
