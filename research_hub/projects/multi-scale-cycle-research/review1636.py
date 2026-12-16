"""EURO-HICP-RELEASE 1.2. Independent reconstruction using only Eurostat Atom and calendar snapshots."""
import csv
import hashlib
import html
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path
from statistics import fmean, median
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / ".local/hicp1630"
MONTHS = "January February March April May June July August September October November December".split()
PERIOD = re.compile(r"\b(" + "|".join(MONTHS) + r")\s+(20\d\d)\b")
TITLES = {"Flash estimate inflation euro area":"flash", "Inflation (HICP)":"full"}
FIRST, LAST = date(2017,8,1), date(2026,12,15)


def number(year, month):
    return year*12 + month-1


def label(t):
    return f"{t//12:04d}-{t%12+1:02d}"


def parse_month(text):
    match = PERIOD.search(text)
    if not match:
        raise ValueError(text[:140])
    return number(int(match[2]), MONTHS.index(match[1])+1)


def read():
    index = json.loads((ROOT/"r1631/sources.json").read_bytes())
    def verified(name):
        data = (SOURCE/name).read_bytes()
        if hashlib.sha256(data).hexdigest() != index[name]["sha256"]:
            raise ValueError(name)
        return data

    calendar = {}
    for year in (2025, 2026):
        for r in json.loads(verified(f"events{year}.json")):
            if r["title"] in TITLES:
                key = date.fromisoformat(r["start"][:10]), TITLES[r["title"]]
                assert key not in calendar
                calendar[key] = parse_month(r["period"])

    paired = defaultdict(dict)
    checked, covered, corrected = set(), [], []
    for i in range(1,17):
        feed = ET.fromstring(verified(f"feed{i}.xml"))
        for item in feed.findall("{*}entry"):
            published = date.fromisoformat(item.findtext("{*}published")[:10])
            title = html.unescape(item.findtext("{*}title"))
            if not FIRST <= published <= LAST or "inflation" not in title.lower():
                continue
            code, = parse_qs(urlparse(item.findtext("{*}id")).query)["code"]
            assert published.strftime("%d%m%Y") in code
            if title.startswith("Euro area"):
                kind = "flash"
            elif title.startswith("Annual inflation"):
                kind = "full"
            else:
                raise ValueError(title)
            headline = re.search(r"[+-]?\d+(?:\.\d+)?(?=\s*%)", title.replace("\u2212","-"))
            value = Decimal(headline[0])
            assert value == value.quantize(Decimal("0.1"))
            key = published, kind
            if date(2025,12,2) <= published <= date(2026,3,18):
                t = calendar[key]
                covered.append(key)
            else:
                summary = html.unescape(item.findtext("{*}summary"))
                t = parse_month(re.sub(r"<[^>]*>", " ", summary))
            if key in calendar:
                assert t == calendar[key], (key,label(t),label(calendar[key]))
                checked.add(key)
            if "CORRIGENDUM" in item.findtext("{*}summary").upper():
                corrected.append((label(t),published))
            assert kind not in paired[t], (published, label(t), kind)
            paired[t][kind] = (published,value)
    assert checked == {key for key in calendar if key[0] <= LAST}
    complete = {t:pair for t,pair in paired.items() if len(pair)==2}
    assert sorted(complete) == list(range(number(2017,8), number(2026,10)+1))
    print("Months, pairs, calendar checks, calendar-only months by release", len(paired),len(complete),len(checked),len(covered))
    print("Unpaired",[(label(t),list(row)) for t,row in sorted(paired.items()) if len(row)!=2])
    assert sorted(t for t,_ in corrected)==["2026-01","2026-02"]
    print("Corrections",sorted(corrected))
    return complete


def sign(a,b):
    change = (a-b).quantize(Decimal("0.1"))
    return int(change>0)-int(change<0)


def update(previous, reading, phase):
    return reading if previous==reading and reading!=0 else phase


def replay(pairs):
    phase = pure_phase = previous = previous_flash = 0
    for t in sorted(pairs):
        if t-3 not in pairs:
            continue
        flash_day, flash = pairs[t]["flash"]
        full_day, actual = pairs[t]["full"]
        assert pairs[t-1]["full"][0] < flash_day < full_day
        old_actual = pairs[t-3]["full"][1]
        official = sign(actual, old_actual)
        provisional = sign(flash, old_actual)
        only_flash = sign(flash, pairs[t-3]["flash"][1])
        prior, pure_prior = phase, pure_phase
        warning = int(previous*prior < 0)
        quick = int(warning and previous == provisional)
        phase = update(previous, official, prior)
        pure_phase = update(previous_flash, only_flash, pure_prior)
        if prior:
            yield dict(period=label(t), flash_day=flash_day, full_day=full_day, flash=flash, full=actual,
                       prior=prior, phase=phase, real=int(phase*prior < 0), quick=quick,
                       pure=int(pure_phase*pure_prior < 0), pure_side=pure_phase, warning=warning,
                       days=(full_day-flash_day).days)
        previous, previous_flash = official, only_flash


def stats(rows, pairs, key):
    alarms = [r for r in rows if r[key]]
    hits = [r for r in alarms if r["real"] and (key!="pure" or r["phase"]==r["pure_side"])]
    false = [r["period"] for r in alarms if not r["real"]]
    delta = [r["days"] for r in hits]
    if key=="warning":
        prior = [number(*map(int,r["period"].split("-")))-1 for r in hits]
        delta = [(r["full_day"]-pairs[t]["full"][0]).days for r,t in zip(hits,prior)]
    print(key,dict(hits=len(hits), alerts=len(alarms), false=len(false), wrong_side=len(alarms)-len(hits)-len(false),
                   hit_lead=(min(delta),median(delta),max(delta)), avg_days=fmean(delta)))
    print("False dates",false)
    print("Missed dates",[r["period"] for r in rows if r["real"] and r not in hits])


def audit(rows, pairs):
    real = [r for r in rows if r["real"]]
    sides = Counter(r["phase"] for r in real)
    supported = len(real)>=20 and all(sides[s]>=8 for s in (-1,1))
    print("n, first, final, confirmed, sides, status",len(rows),rows[0]["period"],rows[-1]["period"],
          len(real),dict(sides),"SUPPORTED" if supported else "BLOCKED")
    print("All flash-to-full day gaps:", min(r["days"] for r in rows),median(r["days"] for r in rows),
          max(r["days"] for r in rows))
    for key in ("quick","pure","warning"):
        stats(rows,pairs,key)


if __name__=="__main__":
    pairs=read()
    rows=list(replay(pairs))
    folder=ROOT/"r1636"
    folder.mkdir(exist_ok=True)
    with (folder/"independent.csv").open("w",encoding="utf8",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    audit(rows,pairs)
    audit([r for r in rows if r["period"] <= "2025-12"], pairs)
