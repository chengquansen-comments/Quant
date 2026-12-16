"""ECB-ENERGY-RANK 1.1 independent same-target audit with intact target-year shifts."""
import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import date, timedelta
from io import BytesIO, TextIOWrapper
from pathlib import Path
from statistics import fmean

import numpy as np
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent
FILENAME = "SPF_microdata_by_variable.zip"
END = date(2026,12,16)
TOPICS = ("ASSU_OILUSD","ASSU_USDEUR")
HORIZONS = ("Q_QUARTER_0_AHEAD","Q_QUARTER_3_AHEAD")
KEYS = tuple((name,h) for name in TOPICS for h in HORIZONS)


def incoming(book, name):
    if name not in ("0_Round_dates.csv","6_Assumptions.csv","3_RGDP.csv") or book.namelist().count(name) != 1:
        raise ValueError(name)
    with TextIOWrapper(book.open(name),encoding="utf-8-sig",newline="") as src:
        yield from csv.DictReader(src)


def quarterly(s):
    year,q = map(int,s.split("Q"))
    assert 1 <= q <= 4
    return 4*year+q-1


def measure(values):
    oil0, oil3, usd0, usd3 = [values[k] for k in KEYS]
    assert min(oil0,oil3,usd0,usd3)>0
    change = 100*math.log(oil3/oil0) - 100*math.log(usd3/usd0)
    assert abs(change - 100*math.log((oil3/usd3)/(oil0/usd0))) < 1e-10
    return change


def paths(book):
    official = defaultdict(dict)
    records = defaultdict(lambda: defaultdict(dict))
    for row in incoming(book,"6_Assumptions.csv"):
        key = row["fct_topic"],row["target_period_type"]
        if key not in KEYS or row["table_name"]!="Point" or row["value"] in ("","NA"):
            continue
        person = row["forecaster_id"]
        period = row["ref_round"]
        assert quarterly(row["target_period"]) == quarterly(period) + (3 if key[1]==HORIZONS[1] else 0)
        if person=="AGG":
            cells = official[period]
        elif person.isdigit():
            cells = records[period][int(person)]
        else:
            continue
        assert key not in cells
        cells[key] = float(row["value"])
    result = {}
    for period in sorted(official):
        panel = [measure(fields) for fields in records[period].values() if len(fields)==4]
        if panel and len(official[period]) == 4:
            result[period] = round(fmean(panel),9),round(measure(official[period]),9)
    return result


def survey():
    digest = json.loads((ROOT/"r1522/sources.json").read_bytes())[FILENAME]["sha256"]
    blob = (ROOT/".local/spf1522"/FILENAME).read_bytes()
    if hashlib.sha256(blob).hexdigest()!=digest:
        raise ValueError(FILENAME)
    with ZipFile(BytesIO(blob)) as archive:
        publication = {r["ref_round"]:date.fromisoformat(r["publication_date"])
                       for r in incoming(archive,"0_Round_dates.csv") if r["publication_date"] not in ("", "NA")}
        actual, forecasts = {}, {}
        for row in incoming(archive,"3_RGDP.csv"):
            period = row["ref_round"]
            if row["table_name"]!="Point" or period not in publication or row["fct_topic"]!="RGDP":
                continue
            target = row["target_period"]
            key = row["forecaster_id"],row["target_period_type"]
            if key==("ECB","Q_REFERENCE"):
                assert target not in actual
                actual[target] = publication[period], float(row["value"])
            elif key==("AGG","Q_YEAR_2_AHEAD"):
                assert period not in forecasts
                forecasts[period] = target, float(row["value"])
        indicators = paths(archive)
    return publication, actual, forecasts, indicators


def panel(data, clock):
    publication, actual, forecasts, indicators = data
    with (ROOT/"r1517/calendar.csv").open(encoding="utf-8-sig") as stream:
        decisions = sorted(date.fromisoformat(r["decision"]) for r in csv.DictReader(stream) if r["decision"])
    assert decisions[0]==date(2003,5,15)
    history = []
    for period,origin in sorted(publication.items(),key=lambda r:r[1]):
        if origin - timedelta(days=int(clock=="prior")) < decisions[0]:
            continue
        if period not in indicators or period not in forecasts:
            continue
        target,estimate = forecasts[period]
        if target not in actual:
            continue
        mature,ref = actual[target]
        if not origin < mature < END:
            continue
        n = sum(t < origin for t in history)
        history.append(mature)
        if n < 24:
            continue
        paired,aggregate = indicators[period]
        yield dict(clock=clock, period=period, origin=origin, mature=mature, target=target, year=int(target[:4]),
                   n_train=n, error=round(ref-estimate,5), paired=paired, aggregate=aggregate)


def ranks(values):
    order = sorted(range(len(values)),key=values.__getitem__)
    result = np.empty(len(values))
    i = 0
    while i < len(values):
        j = i+1
        while j < len(values) and values[order[i]] == values[order[j]]:
            j += 1
        result[order[i:j]] = (i+1+j)/2
        i = j
    centered = result-result.mean()
    return centered/np.linalg.norm(centered)


def test(rows, version, sample):
    included = sorted((r for r in rows if sample=="full" or not 2020<=r["year"]<=2023),
                      key=lambda r:quarterly(r["target"]))
    years = sorted({r["year"] for r in included})
    outcome = ranks([r["error"] for r in included])
    factor = ranks([r[version] for r in included])
    groups = [factor[[r["year"] == year for r in included]] for year in years]
    # Reordering entire years preserves the global ranks and their normalization.
    shifts = [float(outcome @ np.concatenate(groups[j:]+groups[:j])) for j in range(len(groups))]
    rho = shifts[0]
    p = sum(x >= rho-1e-12 for x in shifts)/len(groups)
    return dict(clock=rows[0]["clock"],version=version,sample=sample,n=len(included),
                rho=rho,groups=len(groups),p=p)


def save(name,rows):
    folder = ROOT/"r1590"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w",encoding="utf8",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    data = survey()
    output, tests = [], []
    for clock in ("public","prior"):
        rows = list(panel(data,clock))
        separate = []
        for r in rows:
            if not separate or separate[-1]["mature"] < r["origin"]:
                separate.append(r)
        print(clock,rows[0]["period"],rows[-1]["period"],len(rows),len(separate),"nonoverlapping")
        output.extend(rows)
        for version in ("paired","aggregate"):
            for sample in ("full","clean"):
                result = test(rows,version,sample)
                tests.append(result)
                print(result,"adjusted",min(1.,96*result["p"]))
    save("independent.csv",output)
    save("independent_tests.csv",tests)
