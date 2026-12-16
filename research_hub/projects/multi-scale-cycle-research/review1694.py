"""EA-MONEY-CREDIT 1.2 independent reconstruction from ECB monetary developments releases."""
import csv
import hashlib
import html
import math
import re
from collections import Counter
from datetime import date
from itertools import product
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium

ROOT = Path(__file__).resolve().parent
RAW = ROOT/".local/monetary1681"
INDEX = {
    "r1688/sources.csv":"bf2d27a112023dc3aae9fa1c674ffeeb08c2f2b336d4abcb215f3113ef23d0f6",
    "r1682/inputs.csv":"b33f2f5dc2338ab5c2884310d662cfa71f640ae95e5a0774b0b993bda19da7f6",
    "r1681/calendar.csv":"671dfe7dff9d5b16c559d6076cf956709a97a1f8dd9d0e0fa4a179e4e335d0e8",
}
MONTHS = "January February March April May June July August September October November December".split()
AXES = ("M3", "M1", "HH", "NFC")
NAMES = ("M3", "M1", "loans to households", "loans to non-financial corporations")
PAIRS = (("Sx","S"),("Cx","C"),("Cx","zero"),("Cx","U"),("Cx","carry"))


def month(text):
    year,m = map(int,text.split("-"))
    assert 1<=m<=12
    return 12*year + m-1


def label(t):
    return f"{t//12:04d}-{t%12+1:02d}"


def records(path):
    raw=(ROOT/path).read_bytes().replace(b"\r\n",b"\n")
    if hashlib.sha256(raw).hexdigest()!=INDEX[path]:
        raise ValueError(path)
    return csv.DictReader(raw.decode("utf-8-sig").splitlines())


def original(r):
    p = RAW/r["file"]
    raw = p.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=r["sha256"]:
        raise ValueError(p.name)
    if p.suffix == ".pdf":
        doc = pdfium.PdfDocument(raw)
        try:
            page = doc[0]
            body = page.get_textpage().get_text_bounded()
        finally:
            doc.close()
    else:
        assert p.suffix==".html"
        text = re.sub(r"<(script|style)\b.*?</\1>"," ",raw.decode("utf8"),flags=re.S|re.I)
        body = html.unescape(re.sub(r"<[^>]*>", " ",text))
    body = body.translate(str.maketrans({chr(cp): "-" for cp in (0x2212,0x2010,0x2011,0x2012,0x2013,0x2014,0xfe63,0xff0d)}))
    return re.sub(r"\s+", " ",body).strip()


def extract(record):
    t = month(record["period"])
    text = original(record)
    header, *headlines = re.split("annual growth rate",text,maxsplit=5,flags=re.I)
    assert len(headlines)>=4
    dates = re.findall(r"(\d{1,2}) ([A-Za-z]+) (20\d\d)",header)
    dd,mm,yy = dates[-1]
    day = date(int(yy),MONTHS.index(mm.title())+1,int(dd))
    assert f"{MONTHS[t%12]} {t//12}".lower() in header.lower(), (record["file"], header[-160:])
    result = {}
    for key, term, headline in zip(AXES,NAMES,headlines[:4],strict=True):
        part = re.split("Components of|Monetary aggregates and",headline,flags=re.I)[0]
        assert term.lower() in part.lower(), (record["file"],key,part)
        # The revised comparison value is used. Parentheses quote the superseded release.
        part = re.sub(r"\(revised from[^)]*\)", "", part, flags=re.I)
        # Normalize a separated sign too. The December 2023 M3 summary uses U+2011.
        part = re.sub(r"([+-])\s+(?=\d)", r"\1", part)
        rates = [float(s) for s in re.findall(r"([+-]?\d+(?:\.\d+)?)\s*%", part)]
        if "unchanged" in part.lower():
            assert len(rates)==1 or (len(rates)==2 and rates[0]==rates[1])
            now, old = rates[0],rates[0]
        else:
            assert len(rates)==2, (record["file"],key,part)
            now,old = rates
        assert MONTHS[t%12].lower() in part.lower(), (record["file"],key,part)
        if "increased to" in part.lower():
            assert now > old, (record["file"],key,part)
        if "decreased to" in part.lower():
            assert now < old, (record["file"],key,part)
        if record["period"] == "2023-12" and key=="M3":
            body = re.search(r"The annual growth rate of the broad monetary aggregate M3 increased to ([+-]?[0-9.]+)% in December 2023 from ([+-]?[0-9.]+)% in November",text)
            assert body and (now,old)==tuple(map(float,body.groups()))
        result[key] = now,old
    return t,day,result


def reports():
    expected={r["period"]:date.fromisoformat(r["day"]) for r in records("r1681/calendar.csv")}
    data, mismatches = {}, []
    for name in ("r1688/sources.csv","r1682/inputs.csv"):
        for row in records(name):
            t,d,pairs = extract(row)
            assert t not in data and len(pairs)==4
            if expected[label(t)]!=d:
                mismatches.append((label(t),d,expected[label(t)]))
            data[t]=(d,pairs)
    assert sorted(data)==list(range(month("2016-06"),month("2026-10")+1))
    assert all(data[t-1][0]<data[t][0] for t in sorted(data)[1:])
    print("Release date discrepancies",mismatches)
    for key in AXES:
        changed=sum(data[t][1][key][1]!=data[t-1][1][key][0] for t in sorted(data)[1:])
        print(key,"prior month restatements",changed)
    return data


def monthly(data,source,target,h):
    for t,(d,values) in sorted(data.items()):
        u = 12*d.year + d.month - 1 + h
        if u not in data:
            continue
        mature, later = data[u]
        assert mature > d
        x=[]
        for key in AXES:
            current,prior = values[key]
            x.extend([current,round(current-prior,5)])
        truth = later[target][0]-values[target][0]
        yield dict(day=d,month=label(u),mature=mature,truth=truth,x=x)


def predictions(panel,source,target,h):
    x = np.array([r["x"] for r in panel])
    y = np.array([r["truth"] for r in panel])
    mature = np.array([r["mature"] for r in panel])
    def pair(key):
        i=2*AXES.index(key)
        return [i,i+1]
    s = pair(target)
    c = [i for key in AXES if key!=source for i in pair(key)]
    models = dict(S=s,C=c,Sx=s+pair(source),Cx=list(range(8)))
    for i,r in enumerate(panel):
        keep = mature < r["day"]
        n = int(keep.sum())
        if n<24:
            continue
        assert max(mature[keep]) < r["day"] < r["mature"] and not keep[i]
        row = dict(source=source,target=target,h=h,day=r["day"],month=r["month"],mature=r["mature"],
                   n_train=n,truth=r["truth"],zero=0.,U=float(y[keep].mean()),carry=x[i,s[1]])
        for model,cols in models.items():
            train=x[keep][:,cols]
            mu,sd=train.mean(axis=0),train.std(axis=0)
            sd[sd<1e-12]=1
            matrix=np.vstack([(train-mu)/sd,2*np.eye(len(cols))])
            rhs=np.r_[y[keep]-row["U"],np.zeros(len(cols))]
            beta=np.linalg.lstsq(matrix,rhs,rcond=None)[0]
            row[model]=float(row["U"]+(x[i,cols]-mu)/sd@beta)
        yield row


def bootstrap(delta,years,length):
    keys = np.unique(years)
    sums = np.array([math.fsum(delta[years==k]) for k in keys])
    totals = np.array([np.count_nonzero(years==k) for k in keys])
    n = len(keys)
    rng = np.random.default_rng(20261216)
    exceed = 0
    for offset in range(0,99999,5000):
        batch=min(5000,99999-offset)
        starts=rng.integers(n,size=(batch,math.ceil(n/length)))
        ix=((starts[:,:,None]+np.arange(length))%n).reshape(batch,-1)[:,:n]
        means=sums[ix].sum(axis=1)/totals[ix].sum(axis=1)
        exceed+=int(np.count_nonzero(means>=2*delta.mean()))
    return (1+exceed)/100000


def tests(rows,source,target,h):
    years=np.array([r["mature"].year for r in rows])
    selected=[]
    for r in sorted(rows,key=lambda item:item["mature"]):
        if not selected or selected[-1]["mature"]<r["day"]:
            selected.append(r)
    print(source,target,h,"n, unique, separated",len(rows), len({r["month"] for r in rows}),len(selected))
    for model,ref in PAIRS:
        a,b=(np.abs([r["truth"]-r[k] for r in rows]) for k in (model,ref))
        print(model,ref,"MSE and MAE gain",round(1-(a@a)/(b@b),6),round(1-a.sum()/b.sum(),6))
        for length in (1,2):
            yield dict(source=source,target=target,h=h,model=model,ref=ref,block=length,n=len(rows),
                       p=bootstrap(b*b-a*a,years,length))


def save(name,rows):
    folder=ROOT/"r1694"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w",encoding="utf8",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    source_data=reports()
    inputs=[dict(period=label(t),day=d,axis=key,current=values[key][0],prior=values[key][1])
            for t,(d,values) in sorted(source_data.items()) for key in AXES]
    output,checks=[],[]
    for (source,target),h in product((("HH","NFC"),("M1","HH")),(1,3,6,12)):
        panel=list(monthly(source_data,source,target,h))
        rows=list(predictions(panel,source,target,h))
        output.extend(rows)
        checks.extend(tests(rows,source,target,h))
    print("Inputs, predictions, tests, passes",len(inputs),len(output),len(checks),sum(r["p"]*480<=.05 for r in checks))
    print("Minimum p",min(checks,key=lambda t:t["p"]))
    save("independent_inputs.csv",inputs)
    save("independent.csv",output)
    save("independent_tests.csv",checks)
