"""Independent R250. Run as for review23.py. No network or three-leg model.
Only the reviewer's BFGS routine and explicit circular sampler are reused.
"""
from collections import defaultdict
import csv
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

import duckdb
import numpy as np
from review23 import predict
from review70 import checked, bootstrap

LOCK = "dbf660a26140ac4000cda64afd5ed181e002e0c7"
DATA = Path("H:/Quant/data/local/data_center")
FIRST = date(2021,9,1)
END = date(2025,9,4)
DAY = timedelta(days=1)
WEEK = timedelta(days=7)
ASSETS = ("BTCUSDT","ETHUSDT","SOLUSDT")


def frozen(path):
    raw = subprocess.check_output(["git","show",LOCK+":./"+path])
    assert raw.replace(b"\r\n",b"\n") == Path(path).read_bytes().replace(b"\r\n",b"\n")
    return raw


def records(path):
    return csv.DictReader(frozen(path).decode().splitlines())


def utc(ms):
    return datetime.fromtimestamp(int(ms)/1000,timezone.utc)


def binance_r22():
    info = json.loads(frozen("snapshot.json"))
    meta = json.loads(checked(DATA/"normalized/manifest.json",info["manifest_sha256"]))
    db = duckdb.connect(config={"threads":3})
    db.read_parquet([str(DATA/f) for f in meta["files"]["observations"]]).create_view("observed")
    rows = db.execute("""SELECT instrument_id,observation_time,published_at,value FROM observed
        WHERE series='funding_rate' AND quality='PASS'
          AND instrument_id IN ('binance:usdm:BTCUSDT','binance:usdm:ETHUSDT')
        ORDER BY observation_time,instrument_id""").fetchall()
    db.close()
    slots = {k:defaultdict(dict) for k in ASSETS[:2]}
    for instrument,ms,pub,value in rows:
        key = instrument.split(":")[-1]
        t = utc(ms)
        target = slots[key][t.date()]
        assert ms==pub and t.minute==0 and t.hour in (0,8,16) and t.hour not in target
        assert np.isfinite(value)
        target[t.hour] = value
    # Separately reproduce the R22 pandas serialization hash in the frozen data-center stack.
    ref = json.loads(frozen("r22/input.json"))
    code = """
import pandas as pd,json,sys,hashlib
rows=json.load(sys.stdin)
df=pd.DataFrame(rows,columns=["name","ms","pub","value"])
df["key"]=df.name.str.split(":").str[-1]
df["slot"]=pd.to_datetime(df.ms,unit="ms").dt.floor("h")
wide=df.pivot(index="slot",columns="key",values="value")
index=pd.date_range("2017-08-17","2026-10-21",name="day")
a=wide.resample("D").sum(min_count=3).reindex(index).shift().rolling(7).sum()
print(hashlib.sha256(a.to_csv(lineterminator=chr(10)).encode()).hexdigest())
"""
    digest = subprocess.check_output([str(DATA/".venv/Scripts/python.exe"),"-I","-B","-c",code],
                                     input=json.dumps(rows).encode()).decode().strip()
    assert digest==ref["sha256"],digest
    return slots


def binance_sol():
    slots = defaultdict(dict)
    previous, bad_days, counter = None, set(), 0
    for r in records("r248/binance.csv"):
        if r["asset"]!="SOLUSDT" or r["file"][-11:-4] > "2025-09":
            continue
        path = Path(".local/month248")/r["file"]
        assert Path(str(path)+".CHECKSUM").read_text().split()[0] == r["sha"]
        with ZipFile(io.BytesIO(checked(path,r["sha"]))) as z:
            name, = z.namelist()
            data = list(csv.DictReader(z.read(name).decode().splitlines()))
        assert len(data)==int(r["n"])
        counter += 1
        for row in data:
            t = utc(row["calc_time"])
            assert t.minute==0 and t.strftime("%Y-%m")==r["file"][-11:-4]
            ts = t.replace(second=0,microsecond=0)
            interval, value = int(row["funding_interval_hours"]),float(row["last_funding_rate"])
            assert interval in (2,4,8) and np.isfinite(value)
            if previous is not None:
                gap = (ts-previous).total_seconds()/3600
                assert gap in (2,4,8)
                if interval!=gap:
                    bad_days.add(t.date())
            assert t.hour not in slots[t.date()]
            slots[t.date()][t.hour] = (value,interval)
            previous = ts
    assert counter==49 and bad_days=={date(2022,11,10)}
    return slots,bad_days,counter


def bybit():
    source = [*records("r246/files.csv"),*records("r248/bybit.csv")]
    out = {}
    counts = {}
    for asset in ASSETS:
        start = FIRST if asset=="SOLUSDT" else date(2020,1,1)
        limit = 1792627199999
        data = defaultdict(dict)
        last = None
        count = 0
        for row in source:
            if row["asset"]!=asset:
                continue
            assert int(row["end_ms"]) == limit
            path = Path(".local/fund246",f"{asset}-{limit}.json")
            page = json.loads(checked(path,row["sha256"]))
            count += 1
            assert len(page)==int(row["n"])
            for trade in page:
                ms = int(trade["fundingRateTimestamp"])
                assert trade["symbol"]==asset and ms<=limit
                limit = ms-1
                t = utc(ms)
                if t.date()<start:
                    continue
                assert t.minute==t.second==t.microsecond==0
                if asset=="SOLUSDT" and last is not None:
                    assert (last-t).total_seconds()/3600 in (2,8)
                last=t
                rate = float(trade["fundingRate"])
                assert np.isfinite(rate) and t.hour not in data[t.date()]
                data[t.date()][t.hour] = rate
        assert (utc(limit).date()<start or not page) and start<=min(data)<=FIRST
        out[asset] = data
        counts[asset]=count
    return out,counts


def daily_pressure(btceth,sol,by,bad,flex):
    result = {}
    for offset in range((END-FIRST).days):
        d = FIRST+offset*DAY
        regular = {0,8,16}
        if d in bad or not sol[d] or not by["SOLUSDT"][d]:
            continue
        if not all(set(venue[k][d])==regular for venue in (btceth,by) for k in ASSETS[:2]):
            continue
        if not flex and (set(sol[d])!=regular or set(by["SOLUSDT"][d])!=regular or
                         any(interval!=8 for value,interval in sol[d].values())):
            continue
        rates = [sum(btceth[k][d].values()) for k in ASSETS[:2]]
        rates.append(sum(value for value,interval in sol[d].values()))
        second = [sum(by[k][d].values()) for k in ASSETS]
        result[d] = np.array([rates,second])
    return result


def prices():
    meta = json.loads(frozen("basket.json"))
    assert meta["seam"]==str(END)
    data = checked(Path(".local/basket.csv"),meta["panel_sha"])
    rows = []
    for row in csv.DictReader(data.decode().splitlines()):
        if row["day"]>str(END):
            break
        rows.append(row)
    days = [date.fromisoformat(r["day"]) for r in rows]
    assert days==[FIRST+DAY*i for i in range((END-FIRST).days+1)]
    c = np.array([float(r["basket"]) for r in rows])
    legs = np.array([[float(r[k]) for k in ("eth","sol")] for r in rows])
    assert np.allclose(np.diff(np.log(c)),np.diff(np.log(legs),axis=0).mean(axis=1),rtol=0,atol=1e-12)
    return days,c


def make_panel(days,c,fees):
    returns = np.diff(np.log(c),prepend=np.nan)
    ew = returns[1]**2
    panel = {}
    for i in range(1,len(c)-7):
        ew = .94*ew+.06*returns[i]**2
        if i<62 or any(d not in fees for d in days[i-7:i]):
            continue
        # Seven completed UTC days, lagged, never use current-day settlements.
        sums = sum(fees[d] for d in days[i-7:i])
        b,y = sums[:,0]-(sums[:,1]+sums[:,2])/2
        features = [np.log(c[i]/c[i-21]), np.log(c[i]/max(c[i-62:i+1])), returns[i-20:i+1].std(ddof=1),
                    np.linalg.norm(np.minimum(returns[i-29:i+1],0))/np.sqrt(30), np.sqrt(ew),
                    b, y-b, y]
        event = any(c[k]/c[i]<=1-.07 for k in range(i+1,i+8))
        panel[days[i]] = (features,float(event))
    return panel


def forecast(panel):
    t = np.array(sorted(panel))
    x = np.array([panel[d][0] for d in t])
    y = np.array([panel[d][1] for d in t])
    starts = [date(year,m,1) for year in range(2021,2026) for m in (1,4,7,10)]
    specs = dict(T=[0],EWMA=[4],S0=[3],C0=list(range(5)))
    for key in ("S","C"):
        specs[key] = specs[key+"0"]+[5]
        specs[key+"x"] = specs[key]+[6]
        specs[key+"y"] = specs[key+"0"]+[7]
    pred = {k:np.full(len(t),np.nan) for k in ("U","T","EWMA","S0","C0","S","C","Sx","Cx","Sy","Cy")}
    sizes = {}
    for q,stop in zip(starts,starts[1:]+[date(2026,1,1)]):
        tr = t<q-WEEK
        use = (t>=q)&(t<stop)
        if tr.sum()<500 or not use.any():
            continue
        assert t[tr][-1]+WEEK < q <= t[use][0]
        sizes[str(q)] = int(tr.sum())
        pred["U"][use] = y[tr].mean()
        for k,fields in specs.items():
            pred[k][use] = predict(x[tr][:,fields],y[tr],x[use][:,fields])
    result = {d:{k:v[i] for k,v in pred.items()} for i,d in enumerate(t) if np.isfinite(pred["U"][i])}
    return result,sizes


def compare(t, a, b, sep):
    def gain(mask):
        return 1-b[mask].sum()/a[mask].sum()
    d = a-b
    yr = np.array([day.year for day in t])
    annual = {str(k):gain(yr==k) for k in sorted(set(yr))}
    omitted = {str(k):gain(yr!=k) for k in sorted(set(yr))}
    sums = [d[i:i+28].sum() for i in range(len(d)-27)]
    pairs = ((i,j) for j in range(28,len(sums)) for i in range(j-27))
    i,j = max(pairs,key=lambda p:sums[p[0]]+sums[p[1]])
    keep = np.ones(len(t),dtype=bool)
    keep[i:i+28] = keep[j:j+28] = False
    for length in (28,84):
        result = bootstrap(d,length)
        result.update(skill=gain(slice(None)),adjusted=min(1.,32*result["p"]),annual=annual,
                      omitted=omitted,omit2=gain(keep),starts=[str(t[i]),str(t[j])],nonoverlap=gain(sep))
        yield length,result


def audit():
    for name in ("freeze250.md","design248.md","design246.md","freeze235.md","basket248.py","fund247.py",
                 "fund246.py","screen.py","signals21.py","review23.py","review70.py"):
        frozen(name)
    days,c = prices()
    btceth = binance_r22()
    sol,bad,count = binance_sol()
    by,pages = bybit()
    main,alt = [make_panel(days,c,daily_pressure(btceth,sol,by,bad,flex)) for flex in (False,True)]
    assert main.keys() <= alt.keys()
    extra = sorted(alt.keys()-main.keys())
    left,nleft = forecast(main)
    right,nright = forecast(alt)
    t = sorted(left.keys()&right.keys())
    assert all(main[d]==alt[d] for d in t)
    assert max(extra)+WEEK < t[0] and t[-1]+WEEK<=END
    y = np.array([main[d][1] for d in t])
    pred = {prefix+k:np.array([results[d][k] for d in t]) for prefix,results in (("",left),("alt_",right))
            for k in results[t[0]]}
    with Path(".local/review250.csv").open("w",encoding="utf8",newline="") as fp:
        writer = csv.writer(fp,lineterminator="\n")
        writer.writerow(["day","y",*pred])
        writer.writerows(zip(t,y,*pred.values(),strict=True))
    losses = {k:np.square(v-y) for k,v in pred.items()}
    scores = {k:v.mean() for k,v in losses.items()}
    limit,sep = date.min,[]
    for i,d in enumerate(t):
        if d>=limit:
            sep.append(i)
            limit=d+WEEK
    tests = {}
    for prefix in ("","alt_"):
        for key in ("S","C","S0","C0"):
            base = key if key.endswith("0") else prefix+key
            ext = prefix+key[0]+"x"
            for length,stats in compare(t,losses[base],losses[ext],sep):
                tests[f"{prefix}{key}_{length}"] = dict(base=base,extension=ext,**stats)
    blocked = len(sep)<100 or y[sep].sum()<30
    primary = [tests[f"{label}_{size}"] for label in ("S","C") for size in (28,84)]
    hurdles = [scores["Cx"] < scores[k] for k in left[t[0]] if k not in ("Sx","Cx")]
    for item in primary:
        annual = item["annual"]
        hurdles.extend((item["skill"]>=.01, item["adjusted"]<=.05, item["omit2"]>0,
                        min(item["omitted"].values())>0, len(annual)>=3,
                        sum(v>0 for v in annual.values())>len(annual)/2))
    status = "BLOCKED" if blocked else ("REJECTED" if not all(hurdles) else "HISTORICAL_ONLY")
    spans = []
    for d in extra:
        if not spans or d>spans[-1][-1]+DAY:
            spans.append([])
        spans[-1].append(d)
    windows = [dict(first=str(block[0]),last=str(block[-1]),n=len(block),
                    events=int(sum(alt[d][1] for d in block))) for block in spans]
    result = dict(freeze=LOCK, status=status, n=len(t), events=int(y.sum()), first=str(t[0]), last=str(t[-1]),
                  separated=len(sep), separated_events=int(y[sep].sum()), loss=scores, tests=tests,
                  method="Independent Agent. Two-leg basket, raw UTC slots and local SHA checks, BFGS, explicit circular sampling.",
                  strict_rows=len(main), alternative_rows=len(alt), extra_n=len(extra), extra_first=str(extra[0]),
                  extra_last=str(extra[-1]), extra_ranges=windows, extra_events=int(sum(alt[d][1] for d in extra)),
                  same_scored_inputs=True, strict_training=nleft, alternative_training=nright,
                  sol_monthly_archives=count, bybit_pages=pages)
    Path("r250").mkdir(exist_ok=True)
    Path("r250/independent.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(json.dumps({k:v for k,v in result.items() if k!="tests"}))
    print({k:(v["skill"],v["adjusted"]) for k,v in tests.items()})


if __name__=="__main__":
    audit()
