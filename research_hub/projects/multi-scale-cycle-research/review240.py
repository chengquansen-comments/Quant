"""Independent R240 audit. Run as for review102.py. Never imports the main model.
Uses original SEC archive payloads plus the reviewer's R102 raw path reconstruction,
R23 BFGS solver and R70 direct circular resampling.
"""
import base64
from bisect import bisect_left, bisect_right
import csv
from datetime import date, datetime, time
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from zoneinfo import ZoneInfo

import numpy as np
from review23 import predict
from review70 import bootstrap
from review102 import build, daily, DATA

LOCK = "c9fabb1f277a076f7600eb755d2fe5273c435f10"


def frozen(path):
    raw = subprocess.check_output(["git", "show", LOCK+":./"+path])
    assert raw.replace(b"\r\n", b"\n") == Path(path).read_bytes().replace(b"\r\n", b"\n")
    return raw


def submissions():
    spec = json.loads(frozen("r238/sources.json"))
    filings = {}
    duplicates = 0
    files = 0
    for name, refs in spec.items():
        symbol, = {r["symbol"] for r in refs.values()}
        folder = DATA / "raw" / ("honghao2027_sec_"+symbol.lower())
        src, = folder.rglob(name)
        with gzip.open(src, "rt", encoding="utf8") as fp:
            payload = json.load(fp)["payload"]
        assert set(payload)-{"companyfacts"} == set(refs)
        for key, ref in refs.items():
            files += 1
            raw = base64.b64decode(payload[key]["bytes_base64"], validate=True)
            assert sha256(raw).hexdigest() == ref["sha"] == payload[key]["sha256"]
            doc = json.loads(raw)
            table = doc["filings"]["recent"] if "filings" in doc else doc
            dates = table["filingDate"]
            assert (len(dates),min(dates),max(dates)) == (ref["n"],ref["first"],ref["last"])
            for accession, filed, accepted, form, items in zip(
                    table["accessionNumber"], dates, table["acceptanceDateTime"],
                    table["form"], table["items"], strict=True):
                if "2016-12-20" <= filed <= "2026-10-21":
                    row = symbol, filed, accepted, form, items
                    if accession in filings:
                        assert filings[accession] == row
                        duplicates += 1
                    filings[accession] = row
    ny = ZoneInfo("America/New_York")
    events = []
    for symbol, filed, accepted, form, items in filings.values():
        if form != "8-K" or "2.02" not in items.split(","):
            continue
        if symbol == "AVGO" and filed < "2018-06-01":
            continue
        assert accepted.endswith("Z")
        events.append((datetime.fromisoformat(accepted).astimezone(ny),symbol))
    assert {sym for _,sym in events} == {"ADI","AMD","AVGO","MU","NVDA","ON","TXN"}
    return sorted(events), dict(gzip_files=len(spec),payloads=files,unique_accessions=len(filings),
                                duplicates=duplicates,eligible_filings=len(events))


def event_days():
    events, counts = submissions()
    stamps = [r[0] for r in events]
    days, *_ = daily()
    ny = ZoneInfo("America/New_York")
    selected = set()
    companies = {}
    for previous, current in zip(days[:-1],days[1:],strict=True):
        if current < "2017-01-01":
            continue
        start = datetime.combine(date.fromisoformat(previous),time(16),ny)
        stop = datetime.combine(date.fromisoformat(current),time(8,20),ny)
        eligible = events[bisect_left(stamps,start):bisect_right(stamps,stop)]
        if eligible:
            selected.add(current)
            for sym in {symbol for _,symbol in eligible}:
                companies[sym] = companies.get(sym,0)+1
    counts.update(selected_sessions=len(selected),company_days=companies)
    return selected, counts


def replay():
    eligible, counts = event_days()
    t, end, raw, y, _ = build()
    assert min(t)>="2017-01-01"
    event = np.array([s in eligible for s in t])
    dow = np.array([date.fromisoformat(s).weekday() for s in t])
    assert set(dow) == set(range(5))
    g = raw[:,5]
    x = np.column_stack((raw, abs(g), g*g, np.eye(5)[dow], event))
    simple, complex_cols, week = [3,5], list(range(8)), list(range(8,13))
    cols = dict(gap=[5],raw_S=simple,raw_C=complex_cols,S=simple+week,C=complex_cols+week,
                Splus=simple+week+[13],Cplus=complex_cols+week+[13])
    starts = [f"{yr}-{m:02}-01" for yr in range(2023,2027) for m in (1,4,7,10)]
    test = (t>=starts[0]) & event
    pred = {k:[] for k in ["U","UE",*cols]}
    sizes = {}
    for q,stop in zip(starts,starts[1:]+["2027-01-01"]):
        train = end<q
        use = (t>=q)&(t<stop)&event
        assert train.sum()>=500 and end[train][-1]<q
        sizes[q] = dict(all=int(train.sum()),filing=int((train&event).sum()),test=int(use.sum()))
        if not use.any():
            continue
        pred["U"].extend([y[train].mean()]*int(use.sum()))
        pred["UE"].extend([y[train&event].mean()]*int(use.sum()))
        for name, fields in cols.items():
            pred[name].extend(predict(x[train][:,fields],y[train],x[use][:,fields]))
    with Path(".local/review240.csv").open("w",encoding="utf8",newline="") as fp:
        writer = csv.writer(fp,lineterminator="\n")
        writer.writerow(["day","y",*pred])
        writer.writerows(zip(t[test],y[test],*pred.values(),strict=True))
    losses = {k:np.square(y[test]-p) for k,p in pred.items()}
    return t[test],end[test],y[test],losses,counts,sizes


def audit():
    for name in ("freeze240.md","design238.md","filing238.py","release158.py","morning101.py",
                 "review23.py","review70.py","review102.py"):
        frozen(name)
    t,end,y,loss,coverage,sizes = replay()
    separated, last = [], ""
    for origin, stop, val in zip(t,end,y,strict=True):
        if origin>last:
            separated.append(val)
            last=stop
    tests, failed = {}, []
    years = np.array([d[:4] for d in t])
    for label in ("S","C"):
        a,b = loss[label],loss[label+"plus"]
        delta = a-b
        def gain(mask):
            return 1-b[mask].sum()/a[mask].sum()
        skill = gain(slice(None))
        annual = {str(k):gain(years==k) for k in sorted(set(years))}
        top = np.argsort(-delta,kind="stable")[:2]
        days = np.ones(len(t),dtype=bool)
        days[top] = False
        sums = [delta[i:i+10].sum() for i in range(len(t)-9)]
        pairs = ((i,j) for j in range(10,len(sums)) for i in range(j-9))
        i,j = max(pairs,key=lambda p:sums[p[0]]+sums[p[1]])
        keep = np.ones(len(t),dtype=bool)
        keep[i:i+10] = keep[j:j+10] = False
        checks = dict(skill=skill>=.01,annual=min(annual.values())>0,
                      drop_two=gain(days)>0,omit_two_blocks=gain(keep)>0)
        failed.extend(label+"."+k for k,v in checks.items() if not v)
        for length in (5,15):
            result = bootstrap(delta,length)
            result["adjusted"] = min(1.,8*result["p"])
            key = f"{label}_{length}"
            if result["adjusted"]>.05:
                failed.append(key+".adjusted")
            tests[key] = dict(skill=skill,annual=annual,drop_two=gain(days),dropped=t[top].tolist(),
                              omit_two_blocks=gain(keep),starts=[t[i],t[j]],**result)
    brier = {k:v.mean() for k,v in loss.items()}
    failed.extend("Cplus_vs_"+k for k in ("U","UE","gap","raw_S","raw_C","S","C")
                  if brier["Cplus"]>=brier[k])
    blocked = len(separated)<100 or sum(separated)<30
    status = "BLOCKED" if blocked else ("REJECTED" if failed else "HISTORICAL_ONLY")
    out = dict(freeze=LOCK,status=status,n=len(t),events=int(y.sum()),first=t[0],last=t[-1],
               separated=len(separated),separated_events=int(sum(separated)),coverage=coverage,
               method="Independent Agent. SHA-checked SEC submissions, local NY windows, "
                      "raw SIP and daily paths, BFGS, jointly optimal disjoint block deletion, direct circular sampling.",
               training=sizes,brier=brier,tests=tests,failed=failed)
    Path("r240").mkdir(exist_ok=True)
    Path("r240/independent.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(json.dumps({k:v for k,v in out.items() if k!="training"}))


if __name__=="__main__":
    audit()
