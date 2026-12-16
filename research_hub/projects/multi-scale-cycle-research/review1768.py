"""EA-HOUSING-FIXATION 1.1. Independent new-business mortgage rate extraction by initial fixation."""
import csv
import hashlib
import html
import re
from collections import Counter
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from statistics import fmean, median

import pypdfium2 as pdfium


ROOT = Path(__file__).resolve().parent
RAW = ROOT/".local/mir1748"
MONTHS = "January February March April May June July August September October November December".split()


def records(name):
    with (ROOT/name).open(encoding="utf-8-sig",newline="") as stream:
        yield from csv.DictReader(stream)


def month(ym):
    y,m = map(int,ym[:7].split("-"))
    assert 1 <= m <= 12
    return 12*y + m-1


def label(t):
    return f"{t//12:04d}-{t%12+1:02d}"


def dates():
    calendar = {month(r["period"]):(date.fromisoformat(r["day"]),r["file"]) for r in records("r1748/archive.csv")}
    # Read only the two authorized fields in each hash register.
    hashes = {r["period"]+".pdf":r["sha256"] for r in records("r1763/reports.csv")}
    hashes.update({r["file"]:r["sha256"] for r in records("r1750/inputs.csv")})
    assert set(calendar)==set(range(month("2003-11"), month("2026-10")+1))
    assert all(calendar[t-1][0]<calendar[t][0] for t in sorted(calendar)[1:])
    return calendar, hashes


def reversals():
    previous = 0
    actions = sorted((date.fromisoformat(r["decision"]),Decimal(r["net"])) for r in records("r1500/policy.csv"))
    for day,net in actions:
        if not net:
            continue
        side = 1 if net>0 else -1
        if side*previous<0 and day>date(2003,11,30):
            yield day,side
        previous = side


def issue_day(text, t):
    candidates = re.findall(r"\b(\d{1,2}) ([A-Za-z]+) (20\d\d)\b",text)
    dd,mm,yy = candidates[-1]
    assert f"{MONTHS[t%12]} {t//12}".lower() in text.lower(), (label(t),text[:180])
    return date(int(yy),MONTHS.index(mm.title())+1,int(dd))


def pdf_rates(data, t):
    book = pdfium.PdfDocument(data)
    try:
        pages = [re.sub(r"\s+"," ",p.get_textpage().get_text_bounded()).strip() for p in book]
    finally:
        book.close()
    publication = issue_day(pages[0][:130],t)
    table = "Table 1" if t<month("2011-05") else "Table 4"
    page, = [s for s in pages if table in s[:100] and "new business" in s.lower() and "For house purchase" in s]
    excerpt = page.split("For house purchase",1)[1].split("For other purpose",1)[0]
    assert "floating rate" in excerpt.lower() and re.search(r"over (?:10|ten) years",excerpt,re.I)
    assert excerpt.lower().count("initial rate fixation")==4
    # Thirteen monthly observations in each of four bands, with the newest value at the right.
    values = [Decimal(v) for v in re.findall(r"\d+\.\d{2}",excerpt)]
    assert len(values)==52, (label(t),excerpt)
    return publication,values[12],values[51]


def html_rates(data, t):
    source = re.sub(r"<(script|style)\b.*?</\1>", " ",data.decode("utf8"), flags=re.S|re.I)
    text = re.sub(r"\s+", " ",html.unescape(re.sub(r"<[^>]+>", " ",source)))
    before, body = text.split("Bank interest rates for households",1)
    publication = issue_day(before,t)
    area = body.split("Bank interest rates for households",1)[0]
    assert "new loans" in area and "loans for house purchase" in area
    rates = re.findall(r"fixation period of (up to one year|over ten years)[^%]{0,120}?([0-9]+\.[0-9]+)\s*%",area,re.I)
    assert [k.lower() for k,v in rates] == ["up to one year","over ten years"], (label(t),rates)
    return publication, Decimal(rates[0][1]), Decimal(rates[1][1])


def construct():
    calendar, hashes = dates()
    turns = list(reversals())
    verified = Counter()
    @lru_cache(None)
    def get(t):
        day,name = calendar[t]
        path = RAW/name
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=hashes[name]:
            raise ValueError(name)
        method = pdf_rates if path.suffix==".pdf" else html_rates
        published,short,long = method(raw,t)
        assert published==day, (name,published,day)
        verified[path.suffix]+=1
        return short,long
    rows = []
    for i,(day,side) in enumerate(turns):
        next_turn = turns[i+1][0] if i+1<len(turns) else date.max
        event = month(str(day))
        known = max(m for m,(d,_) in calendar.items() if d<=day)
        base_short,base_long = get(event)
        prior_short,prior_long = get(known)
        assert calendar[known][0]<=day<calendar[known+1][0]
        for h in (1,3,6,12):
            target = event+h
            status = ("pending" if target>month("2026-10") else
                      "next_episode" if calendar[target][0]>=next_turn else "complete")
            row = dict(decision=day,side=side,h=h,month=label(target),status=status,known=label(known),
                       base_short=base_short,base_long=base_long,prior_short=prior_short,prior_long=prior_long,
                       target_short=None,target_long=None,reported=None,more=None,more_public=None)
            if status=="complete":
                short,long = get(target)
                assert day < calendar[event][0] < calendar[target][0] < next_turn
                row.update(target_short=short,target_long=long,reported=calendar[target][0],
                           more=side*100*((short-base_short)-(long-base_long)),
                           more_public=side*100*((short-prior_short)-(long-prior_long)))
            rows.append(row)
    print("Checked release dates and fingerprints",dict(verified))
    return rows


def diagnostics(rows):
    print("Statuses",Counter(r["status"] for r in rows))
    for h in (1,3,6,12):
        sample = [r for r in rows if r["h"]==h and r["status"]=="complete"]
        for key in ("more","more_public"):
            values = [float(r[key]) for r in sample]
            print(h,key,"positive / total",sum(v>0 for v in values),len(values),"mean, median, omit best two",
                  fmean(values),median(values),fmean(sorted(values)[:-2]),"nonpositive",
                  [(str(r["decision"]),str(r[key])) for r in sample if r[key]<=0])


if __name__=="__main__":
    rows=construct()
    assert len(rows)==28
    diagnostics(rows)
    folder=ROOT/"r1768"
    folder.mkdir(exist_ok=True)
    with (folder/"independent.csv").open("w",encoding="utf8",newline="") as stream:
        out=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
