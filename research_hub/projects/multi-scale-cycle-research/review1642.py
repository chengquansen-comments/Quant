"""EURO-HICP-RELEASE 1.4. Independent Eurostat archive reconstruction from Atom and calendar entries."""
import csv
import hashlib
import html
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from statistics import median
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
RAW = ROOT/".local/hicp1630"
LOCAL = ZoneInfo("Europe/Luxembourg")
MONTHS = "January February March April May June July August September October November December".split()
ECONOMIC = re.compile(r"\b("+"|".join(MONTHS)+r")\s+(20\d\d)\b",re.I)
TITLES = {"Flash estimate inflation euro area":"flash", "Inflation (HICP)":"full"}


def month(y,m):
    return 12*y+m-1


def stamp(t):
    return f"{t//12:04d}-{t%12+1:02d}"


def period(text):
    match = ECONOMIC.search(re.sub(r"<[^>]*>", " ", html.unescape(text)))
    assert match, text[:100]
    return month(int(match[2]),MONTHS.index(match[1].title())+1)


def checked(name, hash_value):
    b = (RAW/name).read_bytes()
    if hashlib.sha256(b).hexdigest() != hash_value:
        raise ValueError(name)
    return b


def calendar():
    index = json.loads((ROOT/"r1631/sources.json").read_bytes())
    entries = {}
    for year in (2025,2026):
        name = f"events{year}.json"
        for row in json.loads(checked(name,index[name]["sha256"])):
            if row["title"] in TITLES:
                key = (date.fromisoformat(row["start"][:10]),TITLES[row["title"]])
                assert key not in entries
                entries[key] = period(row["period"])
    return entries


def observations():
    events = calendar()
    matched, codes, corrections, headers = set(), set(), [], []
    pairs = defaultdict(dict)
    with (ROOT/"r1637/inputs.csv").open(encoding="utf-8-sig") as stream:
        manifest = {int(r["page"]):r["sha256"] for r in csv.DictReader(stream) if 1<=int(r["page"])<=37}
    for i in range(1,38):
        xml = checked(f"feed{i}.xml",manifest[i])
        for entry in ET.fromstring(xml).findall("{*}entry"):
            day = datetime.fromisoformat(entry.findtext("{*}published").replace("Z","+00:00")).astimezone(LOCAL).date()
            if not date(2007,1,1)<=day<=date(2026,12,15):
                continue
            title = html.unescape(entry.findtext("{*}title",""))
            if "inflation" not in title.lower() or not title.startswith(("Euro area", "Annual inflation")):
                continue
            product, = parse_qs(urlparse(entry.findtext("{*}id")).query)["code"]
            if product == "2-2802211-ap":
                assert day == date(2011,2,28)
            else:
                assert day.strftime("%d%m%Y") in product
            assert product not in codes
            codes.add(product)
            body = entry.findtext("{*}summary","")
            if day < date(2017,8,1):
                kind = "flash" if "expected to be" in body.lower() else "full"
            else:
                kind = "flash" if title.startswith("Euro area") else "full"
            key = (day,kind)
            if date(2025,12,2) <= day <= date(2026,3,18):
                t = events[key]
                headers.append(key)
            else:
                t = period(body)
            if key in events:
                assert events[key] == t
                matched.add(key)
            if "CORRIGENDUM" in body.upper():
                corrections.append((stamp(t),day))
            if not month(2007,1) <= t <= month(2026,10):
                continue
            # The published precision is one tenth of a percentage point.
            value = Decimal(re.search(r"[+-]?\d+(?:\.\d+)?(?=\s*%)",title.replace("\u2212","-"))[0])
            units = value * 10
            assert units == units.to_integral_value() and kind not in pairs[t]
            pairs[t][kind] = (day,int(units))
    assert {"02-02062015-bp","2-2802211-ap"} <= codes
    assert sorted(pairs) == list(range(month(2007,1),month(2026,10)+1))
    assert len(headers) == 8 and matched == {key for key in events if key[0]<=date(2026,12,15)}
    for t in sorted(pairs):
        assert set(pairs[t]) == {"full","flash"}
        assert pairs[t]["flash"][0] < pairs[t]["full"][0]
        if t-1 in pairs:
            assert pairs[t-1]["full"][0] < pairs[t]["flash"][0]
    print("Pairs, calendar checks, dates using calendar periods, corrections:",len(pairs),len(matched),len(headers),sorted(corrections))
    return pairs


def direction(x):
    return (x > 0) - (x < 0)


def replay(data):
    phase = previous = flash_phase = previous_flash = 0
    for t in sorted(data):
        if t-3 not in data:
            continue
        early_day, early = data[t]["flash"]
        final_day, final = data[t]["full"]
        base = data[t-3]["full"][1]
        final_side = direction(final-base)
        flash_side = direction(early-data[t-3]["flash"][1])
        prior, old_flash = phase, flash_phase
        if final_side == previous and final_side:
            phase = final_side
        if flash_side == previous_flash and flash_side:
            flash_phase = flash_side
        warning = int(previous*prior<0)
        def alarm(shift):
            return int(warning and direction(early+shift-base)==previous)
        if prior:
            yield dict(period=stamp(t),flash_day=early_day,full_day=final_day,flash=early/10,full=final/10,
                       prior=prior,phase=phase,real=int(prior*phase<0),quick=alarm(0),
                       pure=int(old_flash*flash_phase<0),pure_side=flash_phase,warning=warning,
                       days=(final_day-early_day).days,minus=alarm(-1),plus=alarm(1))
        previous, previous_flash = final_side, flash_side


def assess(name,rows):
    real = [r for r in rows if r["real"]]
    warnings = [r for r in rows if r["warning"]]
    negative = len(warnings)-len(real)
    assert all(r["warning"] for r in real)
    sides = Counter(r["phase"] for r in real)
    print(name, rows[0]["period"],rows[-1]["period"],"n",len(rows),"turns",len(real),sides,
          "warnings",len(warnings),"nonconfirmations",negative,
          "gate",len(real)>=20 and all(sides[s]>=8 for s in (-1,1)) and negative>=8)
    for k in ("quick","pure","minus","plus","warning"):
        alerts = [r for r in rows if r[k]]
        hits = [r for r in alerts if r["real"] and (k!="pure" or r["pure_side"]==r["phase"])]
        false = [r["period"] for r in alerts if not r["real"]]
        missed = [r["period"] for r in real if r not in hits]
        lead = [r["days"] for r in hits]
        print(k,"alerts",len(alerts),"hits",len(hits),"false",len(false),"missed",len(missed),
              "flash to full days",min(lead),median(lead),max(lead))
        if k in ("quick","minus","plus"):
            print("Brier within warnings",sum((r[k]-r["real"])**2 for r in warnings)/len(warnings),
                  "false",false,"missed",missed,
                  "changes",[r["period"] for r in rows if r[k]!=r["quick"]])


if __name__ == "__main__":
    data = observations()
    rows = list(replay(data))
    assess("continuous",rows)
    assess("through 2025",[r for r in rows if r["period"] <= "2025-12"])
    split = month(2017,8)
    assess("early cold",list(replay({t:v for t,v in data.items() if t<split})))
    assess("late cold",list(replay({t:v for t,v in data.items() if t>=split})))
    folder = ROOT/"r1642"
    folder.mkdir(exist_ok=True)
    with (folder/"independent.csv").open("w",encoding="utf8",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
