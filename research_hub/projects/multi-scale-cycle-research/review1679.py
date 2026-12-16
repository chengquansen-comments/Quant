"""EA-NEWS-ASSETS 1.1. Independent Luxembourg release and BTC USD spot risk reconstruction."""
import csv
import hashlib
import json
import math
import sys
from bisect import bisect_left, bisect_right
from datetime import date, datetime, time, timedelta, timezone
from io import BytesIO, TextIOWrapper
from pathlib import Path
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import duckdb
import numpy as np


ROOT = Path(__file__).resolve().parent
UTC = timezone.utc
LUX = ZoneInfo("Europe/Luxembourg")
ASOF = datetime(2026,12,16,tzinfo=ZoneInfo("Asia/Shanghai")).astimezone(UTC)
DAY = timedelta(days=1)
FIELDS = ("im","iq","py","pq","pending","provisional","rate","net","bank","demand")
PAIRS = (("Sx","S"),("Cx","C"),("Cx","U"),("Cx","hold"),("Cx","Sx"))


def checked(path,digest,normalize=False):
    b = path.read_bytes()
    if normalize:
        b = b.replace(b"\r\n",b"\n")
    if hashlib.sha256(b).hexdigest()!=digest:
        raise ValueError(path.name)
    return b


def releases():
    body = checked(ROOT/"r1652/production.csv", "ed3365bcae8bd64f86af07fe3bd910622638c6170c7f4d2e86176c6a901356eb",True)
    rates = {r["day"]:float(r["rate"]) for r in csv.DictReader(body.decode("utf8").splitlines())}
    days = sorted(rates)
    body = checked(ROOT/"r1672/information.csv","cbb24d552124a0456a869447075a08ceec3873c0f40786d53694cbbec330cb41",True)
    events = {}
    for r in csv.DictReader(body.decode("utf8").splitlines()):
        if r["source"]!="I" or r["delay"]!="0":
            continue
        d = r["origin"]
        t = date.fromisoformat(d)
        i = days.index(d)
        assert t not in events and rates[d] == float(r["news"]) and r["I"] == days[i-1]
        assert rates[days[i-1]] == float(r["im"])
        trailing = math.fsum(100*math.log1p(rates[k]/100) for k in days[i-3:i])
        assert abs(trailing-float(r["iq"])) < 1e-9
        assert all(r[k] <= d for k in ("P","M","C"))
        events[t] = (rates[d],[float(r[k]) for k in FIELDS])
    return events


def fx():
    source = json.loads((ROOT/"r1215/inputs.json").read_bytes())
    data = checked(ROOT/".local/eurofx1215.zip",source["sha256"])
    values = {}
    with ZipFile(BytesIO(data)) as archive:
        with TextIOWrapper(archive.open("eurofxref-hist.csv"),encoding="utf-8-sig") as stream:
            for row in csv.DictReader(stream):
                d = date.fromisoformat(row["Date"])
                val = float(row["USD"])
                assert val > 0 and math.isfinite(val) and d not in values
                values[d] = val
    assert len(values)==source["days"]
    dates = sorted(values)
    return dates, [values[d] for d in dates]


def market():
    root = Path(sys.executable).resolve().parents[2]
    snapshot = json.loads((ROOT/"snapshot.json").read_bytes())
    manifest = checked(root/"normalized/manifest.json",snapshot["manifest_sha256"])
    files = [str(root/path) for path in json.loads(manifest)["files"]["bars"]]
    with duckdb.connect(":memory:") as db:
        records = db.execute("""
            SELECT session,open,high,low,close,volume,quality,close_time
            FROM read_parquet(?) WHERE source='binance' AND market='spot' AND interval='1d' AND symbol='BTCUSDT'
            ORDER BY session
        """,[files]).fetchall()
    days, closes, px, invalid = [], [], [], []
    for session,op,hi,lo,close,qty,quality,ts in records:
        d = date.fromisoformat(session)
        cutoff = datetime.combine(d,time(23,59,59,999000),UTC)
        assert not days or days[-1]+DAY == d
        valid = (quality=="PASS" and 0<lo<=min(op,close)<=max(op,close)<=hi and qty>=0
                 and np.isfinite([op,hi,lo,close,qty]).all() and datetime.fromtimestamp(ts/1000,UTC)==cutoff)
        if not valid:
            invalid.append(session)
        days.append(d)
        closes.append(cutoff)
        px.append(100*math.log(close) if valid else np.nan)
    print("Daily BTC sessions",len(days),days[0],days[-1],"excluded",invalid)
    return days,closes,np.array(px)


def after_day(d):
    return datetime.combine(d+DAY,time.min,LUX).astimezone(UTC)


def windows(events,fx_days,usd,days,closes,px,schedule):
    def risk(a,b):
        return .5*math.log(float(np.mean(np.diff(px[a:b+1])**2)))
    for t,(news,macro) in sorted(events.items()):
        release = after_day(t)
        if release<=closes[0] or release>=closes[-1]:
            continue
        j = bisect_left(closes,release)-1
        i = bisect_right(closes,release)
        origin = {"first":i,"close":i+1,"day":bisect_right(closes,after_day(t+DAY))}[schedule]
        end = origin+30
        if j<63 or end>=len(days):
            continue
        if not np.isfinite(px[j-63:j+1]).all() or not np.isfinite(px[origin:end+1]).all():
            continue
        assert closes[j]<release<closes[i] and days[end]-days[origin]==30*DAY
        mature = closes[end]+timedelta(hours=72)
        if mature >= ASOF:
            continue
        k = bisect_left(fx_days,t)-1
        assert k>=21 and fx_days[k]<t<=fx_days[k+1]
        prices = []
        for n in (21,5,63):
            prices.extend([px[j]-px[j-n],risk(j-n,j)])
        x = [*prices,100*math.log(usd[k]/usd[k-21]),*macro,news]
        yield dict(day=t,release=release,origin=days[origin],end=days[end],mature=mature,
                   news=news,truth=risk(origin,end),hold=prices[1],x=x)


def score(data,schedule):
    y = np.array([r["truth"] for r in data])
    x = np.asarray([r["x"] for r in data])
    assert x.shape[1]==18 and np.isfinite(x).all() and np.isfinite(y).all()
    maturity = np.array([r["mature"] for r in data])
    designs = dict(S=[0,1,7,8],C=list(range(17)),Sx=[0,1,7,8,17],Cx=list(range(18)))
    for i,r in enumerate(data):
        use = maturity < r["release"]
        n = int(use.sum())
        if n<24:
            continue
        assert max(maturity[use])<r["release"]<r["mature"]
        out = dict(schedule=schedule,day=r["day"],origin=r["origin"],end=r["end"],n_train=n,
                   news=r["news"],truth=r["truth"],U=float(y[use].mean()),hold=r["hold"])
        for key,idx in designs.items():
            train = x[use][:,idx]
            mu,sd = train.mean(axis=0),train.std(axis=0)
            sd[sd<1e-12]=1
            a = np.vstack([(train-mu)/sd, 2*np.eye(len(idx))])
            b = np.r_[y[use]-out["U"],np.zeros(len(idx))]
            coef = np.linalg.lstsq(a,b,rcond=None)[0]
            out[key] = float(out["U"]+(x[i,idx]-mu)/sd @ coef)
        yield out


def bootstrap(delta,years,length):
    groups = np.unique(years)
    totals = np.array([math.fsum(delta[years==k]) for k in groups])
    count = np.array([np.count_nonzero(years==k) for k in groups])
    rng = np.random.default_rng(20261216)
    exceed,n = 0,len(groups)
    for offset in range(0,99999,5000):
        m = min(5000,99999-offset)
        starts = rng.integers(n,size=(m,math.ceil(n/length)))
        ix = ((starts[:,:,None]+np.arange(length))%n).reshape(m,-1)[:,:n]
        means = totals[ix].sum(axis=1)/count[ix].sum(axis=1)
        exceed += int(np.count_nonzero(means>=2*delta.mean()))
    return (1+exceed)/100000


def compare(rows, schedule):
    years = np.array([r["day"].year for r in rows])
    disjoint = []
    for row in rows:
        if not disjoint or disjoint[-1]["end"] <= row["origin"]:
            disjoint.append(row)
    print(schedule,len(rows),rows[0]["day"],rows[-1]["day"],"years",len(set(years)),"disjoint",len(disjoint))
    for model,ref in PAIRS:
        a,b = (np.abs([r["truth"]-r[key] for r in rows]) for key in (model,ref))
        print(model,ref,"MSE MAE",round(1-(a@a)/(b@b),7),round(1-a.sum()/b.sum(),7))
        for length in (1,2):
            p = bootstrap(b*b-a*a,years,length)
            yield dict(schedule=schedule,model=model,ref=ref,block=length,n=len(rows),p=p)


def write(name,rows):
    folder = ROOT/"r1679"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w", encoding="utf8",newline="") as stream:
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    sources = (releases(),*fx(),*market())
    paths,tests = {},[]
    for schedule in ("first","close","day"):
        cases = list(windows(*sources,schedule))
        paths[schedule] = list(score(cases,schedule))
        tests.extend(compare(paths[schedule],schedule))
    assert len(paths["close"])==len(paths["day"])
    for a,b in zip(paths["close"],paths["day"]):
        assert all(a[key]==b[key] for key in a if key!="schedule")
    output = [row for group in paths.values() for row in group]
    write("independent.csv",output)
    write("independent_tests.csv",tests)
    print("Verified releases, rows, tests, passes",len(sources[0]),len(output),len(tests),sum(t["p"]*19800<=.05 for t in tests))
    print("Minimum p",min(tests,key=lambda t:t["p"]))
