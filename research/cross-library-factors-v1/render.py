"""Publish only derived historical diagnostics, without uploading the local market ledger."""
import argparse
import csv
import gzip
import hashlib
import io
import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from audit import ASSETS, HERE, P, ROOT, check, digest, load, summarize

JOINT = json.loads((HERE/"joint_protocol.json").read_bytes())


def clusters(days, series, period, assets, level, state):
    first, last = (days.index(day) for day in P[period])
    next_day = first+1
    events = []
    hits = 0
    for i in range(first+1,last+1):
        names = []
        for asset in assets:
            channel = series["trend.breakout_distance/"+asset]
            if channel[i-1]<=level<channel[i]:
                names.append(asset)
        hits += len(names)
        if not names or i<next_day:
            continue
        flags = [series["risk.vol_term/"+asset][i-1]<state for asset in names]
        label = "compressed" if all(flags) else "mixed" if any(flags) else "control"
        events.append((days[i],label))
        next_day = i+JOINT["span_days"]
    counts = Counter(label for _,label in events)
    years = {year:Counter(label for day,label in events if day[:4]==year)
             for year in sorted({day[:4] for day in days[first:last+1]})}
    return dict(raw=hits,groups=len(events),counts=counts,years=years)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",type=Path,default=ROOT/"data/local/cross-library-factors/v1")
    parser.add_argument("--published",action="store_true",help="Verify the published factor series without a local ledger")
    args=parser.parse_args()
    packed=HERE/"daily.csv.gz"
    if args.published:
        result=json.loads((HERE/"diagnostics.json").read_bytes())
        raw=gzip.decompress(packed.read_bytes())
        check(hashlib.sha256(raw).hexdigest()==result["daily_sha256"],"Published panel changed")
        check(result["joint_sha256"]==digest(HERE/"joint_protocol.json"),"Joint protocol changed")
        first=date.fromisoformat(P["warmup_start"])
        days=[(first+timedelta(days=i)).isoformat() for i in range(result["sessions"])]
        check(days[-1]==P["review"][1],"Incomplete panel")
    else:
        result=json.loads((args.input/"audit.json").read_bytes())
        days,_,verified=load()
        check(verified==result["inputs"],"Evidence input mismatch")
        raw=(args.input/"daily.csv").read_bytes()
    check(result["protocol_sha256"]==JOINT["parent_sha256"]==digest(HERE/"protocol.json"),"Protocol mismatch")
    records=list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    check(set(records[0])==set(result["series"])|{"day_utc20"},"Unexpected fields")
    check([r["day_utc20"] for r in records]==days,"Calendar mismatch")
    series={key:[float(r[key]) if r[key] else None for r in records] for key in result["series"]}
    summaries,pairs=summarize(days,series)
    check(summaries==result["series"] and pairs==result["pairs"],"Summary mismatch")
    grouped={"all":ASSETS, **{a:[a] for a in ASSETS}}
    joint=[]
    for level in JOINT["channel"]:
        for state in JOINT["compression"]:
            joint.append(dict(level=level,state=state,periods={
                period:{name:clusters(days,series,period,assets,level,state) for name,assets in grouped.items()}
                for period in ("design","review")}))
    if args.published:
        check(joint==result["joint"],"Event count mismatch")
        print("Verified daily panel, coverage, paired ranks and all nine event tables")
        return
    result.update(joint=joint,joint_sha256=digest(HERE/"joint_protocol.json"),
                  daily_sha256=hashlib.sha256(raw).hexdigest())
    packed.write_bytes(gzip.compress(raw,mtime=0))
    for row in joint:
        print(row["level"],row["state"],row["periods"]["review"]["all"]["counts"])
    catalog=json.loads((HERE/"catalog.json").read_bytes())
    check([x["id"] for x in catalog["factors"]]==[s[0] for g in P["families"] for s in g["specs"]],"Catalog mismatch")
    encoded=json.dumps(result,ensure_ascii=False,separators=(",",":"),allow_nan=False)
    (HERE/"diagnostics.json").write_text(encoded+"\n",encoding="utf-8")
    if (HERE/"template.html").exists():
        data=json.dumps(dict(catalog=catalog,audit=result),ensure_ascii=False,separators=(",",":"),allow_nan=False)
        template=(HERE/"template.html").read_text(encoding="utf-8")
        (HERE/"index.html").write_text(template.replace("__RESEARCH_DATA__",data.replace("<","\\u003c")),encoding="utf-8")


if __name__=="__main__":
    main()
