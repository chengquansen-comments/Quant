"""R319 independent pre-release extreme and close checks. Run python -B review319.py."""
from pathlib import Path
from datetime import date, datetime
from collections import Counter
from hashlib import sha256
from bisect import bisect_left
import json, csv, subprocess, sys
import numpy as np
from review309 import DAY,NY,SIP,HALF,calendar,stock

LOCK = "91ebe4d5665255b32554e67b6f66615d7345ae91"
SPLIT = date(2025,1,1)
COLS = ["d","u","d2","u2","signed"]


def inputs():
    for file in ("freeze319.md","freeze309.md","review309.py","snapshot.json","soxs.sha256",
                 "r66/checks.json","r156/releases.csv","r306/notices.csv","r34/tentative.csv"):
        frozen = subprocess.check_output(["git","show",LOCK+":./"+file])
        assert frozen.replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
    p=Path(".local/bars.csv")
    assert sha256(p.read_bytes()).hexdigest()==json.loads(Path("snapshot.json").read_bytes())["inputs"]["bars"]
    with p.open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    days = [date.fromisoformat(r["day"]) for r in rows if r["symbol"]=="SOXX" and
            "2020-01-02"<=r["day"]<="2026-10-21" and r["quality"]=="PASS"]
    days = [d for d in days if d not in HALF]
    p=Path(".local/soxs.csv")
    assert sha256(p.read_bytes()).hexdigest()==Path("soxs.sha256").read_text().strip()
    with p.open(encoding="utf8") as f:
        close = {date.fromisoformat(r["day"]):float(r["close"]) for r in csv.DictReader(f)}
    assert close=={date.fromisoformat(r["day"]):float(r["close"]) for r in rows if r["symbol"]=="SOXS"}
    prev = dict(zip(list(close)[1:],list(close.values())[:-1]))
    with open("r156/releases.csv",encoding="utf8") as f:
        actual = {date.fromisoformat(r["day"]):r["name"] for r in csv.DictReader(f) if r["verified"]=="True"}
    with open("r34/tentative.csv",encoding="utf8") as f:
        fed = {date.fromisoformat(r["scheduled"]) for r in csv.DictReader(f)}
    assert len(fed)==88
    return days,prev,actual


def scoring(days):
    announced,_ = calendar(days)
    values,audit = stock(days)
    x = np.array([values[d] for d in days])
    valid = []
    for i,d in enumerate(days):
        if d not in announced or not np.isfinite(x[i,0]):
            continue
        if all(np.isfinite(x[max(0,i-w):i]).sum(axis=0).min()>=n for w,n in [(1,1),(5,4),(21,15)]):
            valid.append(d)
    scored = {}
    for d in valid:
        q=date(d.year,1+3*((d.month-1)//3),1)
        if bisect_left(valid,q)>=500:
            scored[d] = announced[d]
    return scored


def premarket():
    raw = (SIP/"manifest.json").read_bytes()
    assert sha256(raw).hexdigest()==json.loads(Path("r66/checks.json").read_bytes())["manifest"]
    bars = {}
    for page in json.loads(raw)["pages"]:
        b = (SIP/page["path"]).read_bytes()
        assert sha256(b).hexdigest()==page["sha256"]
        for row in json.loads(b)["bars"]["SOXS"]:
            t = datetime.fromisoformat(row["t"].replace("Z","+00:00")).astimezone(NY)
            if t.hour==8 and t.minute in (15,30):
                key = (t.date(),t.minute)
                assert key not in bars or bars[key]==row
                bars[key]=row
    return bars


def ratios(d,prev,bars):
    a,b = bars[d,15],bars[d,30]
    assert min(a["n"],b["n"])>0 and prev[d]>0
    assert all(0<t["l"]<=t["c"]<=t["h"] and t["l"]<=t["o"]<=t["h"] for t in (a,b))
    fac = 1.00036/prev[d]
    values = []
    for ref in (a["c"],b["o"]):
        values.extend([fac*max(0,ref-b["l"]),fac*max(0,b["h"]-ref)])
    values.append((b["c"]-a["c"])/prev[d])
    return np.array(values)


def summary(groups):
    result = {}
    for j,key in enumerate(COLS):
        x = np.array([v[j] for v in groups.values()])
        keep = np.argsort(x)[:-2]
        pos = x[x>0]
        result[key] = dict(n=len(x),positive=int(sum(x>0)),negative=int(sum(x<0)),mean=float(x.mean()),
            median=float(np.median(x)),remove_two=float(x[keep].mean()) if len(keep) else None,
            top2_positive_share=float(np.sort(pos)[-2:].sum()/pos.sum()) if len(pos) else None,
            nonpositive=[str(d) for d,v in zip(groups,x) if v<=0])
    return result


def quality(dates,bars):
    second = [bars[d,30] for d in dates]
    vwap = [r for r in second if r.get("vw") is not None and r["vw"]>0]
    return dict(n=len(second),min_trades=min(r["n"] for r in second),min_volume=min(r["v"] for r in second),
                nonpositive_volume=[str(d) for d in dates if bars[d,30]["v"]<=0],
                covered_vwap=len(vwap),vwap_outside=sum(not r["l"]<=r["vw"]<=r["h"] for r in vwap),
                zero_width=sum(r["h"]==r["l"] for r in second),
                min_first_trades=min(bars[d,15]["n"] for d in dates),min_first_volume=min(bars[d,15]["v"] for d in dates))


def paired(scored,actual,prev,bars):
    week=7*DAY
    pairs = {}
    controls = Counter()
    planned = [d for d,on in scored.items() if on]
    for d in planned:
        if scored.get(d-week)==0 and scored.get(d+week)==0:
            controls.update([d-week,d+week])
            pairs[d] = ratios(d,prev,bars)-.5*(ratios(d-week,prev,bars)+ratios(d+week,prev,bars))
    report = dict(scored=len(scored),scheduled=len(planned),paired=len(pairs),
        unpaired=[str(d) for d in planned if d not in pairs],
        missed_release=[str(d) for d in pairs if d not in actual],
        planned_not_released=[str(d) for d in planned if d not in actual],
        actual_by_type=dict(Counter(actual.get(d,"no_release") for d in pairs)),
        affected_controls=[str(d) for d in controls if d in actual],
        control_slots=sum(controls.values()),unique_controls=len(controls),
        reused={str(d):n for d,n in controls.items() if n>1},
        checks=dict(event=quality(list(pairs),bars),controls=quality(list(controls),bars)),
        estimates=summary(pairs),
        by_year={str(y):summary({d:v for d,v in pairs.items() if d.year==y}) for y in sorted(set(d.year for d in pairs))})
    return pairs,report


if __name__=="__main__":
    days,prev,actual = inputs()
    scored = scoring(days)
    bars = premarket()
    out = dict(freeze=LOCK,method="R309 independent eligibility and original SIP rows. Natural weeks within each era, no actual-release prefilter.",
               environment=dict(python=sys.version,numpy=np.__version__,invocation="python -B review319.py"))
    with Path(".local/review319.csv").open("w",encoding="utf8",newline="") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["day"]+COLS)
        for period in ("early","late"):
            schedule = {d:v for d,v in scored.items() if (d<SPLIT)==(period=="early")}
            pairs,r = paired(schedule,actual,prev,bars)
            out[period]=r
            writer.writerows([d,*v] for d,v in pairs.items())
            print(period,r["scored"],r["scheduled"],r["paired"],r["missed_release"],r["reused"],r["checks"])
            for k,v in r["estimates"].items():
                print(k,*(v[j] for j in ["positive","negative","mean","median","remove_two","top2_positive_share"]))
    Path("r319").mkdir(exist_ok=True)
    Path("r319/independent.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
