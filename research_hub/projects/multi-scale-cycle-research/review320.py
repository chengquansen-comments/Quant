"""R320 independent score of the four pinned R312 forecasts. Offline. Run python -B review320.py."""
from datetime import datetime,timezone,date,time,timedelta
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo
import csv,io,json,math,subprocess,sys,zipfile

PIN = "6c3cfb77702a714d49c69ef048fcfa651e13e55d"
PROTOCOL = "53d357e0430ce2d798e59289bdc73d13b722cfb2"
NY = ZoneInfo("America/New_York")
UTC = timezone.utc
DAY = date(2026,12,14)
START = datetime.combine(DAY,time(),tzinfo=UTC)
READY = START+timedelta(days=1)
WINDOWS = {"BLS-ADVANCE-1.1":(time(8,15),time(8,45)), "MEETING-RANGE-1.0":(time(13,45),time(15,30))}
KEYS = ("BTCUSDT","ETHUSDT")
MODELS = ("U","W","A","S","C","Sx","Cx")


def git(file,ref=PIN):
    return subprocess.check_output(["git","show",ref+":./"+file]).replace(b"\r\n",b"\n")


def pinned():
    receipt = json.loads(git("r312/receipt.json"))
    forecast = git("r312/predictions.csv")
    assert git("freeze312.md",receipt["freeze"])==git("freeze312.md")
    assert git("design313.md",PROTOCOL)==Path("design313.md").read_bytes().replace(b"\r\n",b"\n")
    assert sha256(forecast).hexdigest()==receipt["sha256_lf"]
    assert receipt["origins"]==1 and receipt["rows"]==4 and receipt["scored"]==0
    recorded = datetime.fromisoformat(receipt["recorded_utc"])
    assert datetime.fromisoformat(receipt["recorded_ny"])==recorded
    committed = datetime.fromisoformat(subprocess.check_output(["git","show","-s","--format=%cI",PIN],text=True).strip())
    deadline = datetime.combine(DAY,time(8),tzinfo=NY)
    assert recorded<=committed<deadline and recorded.astimezone(NY).date()==DAY
    forecasts = list(csv.DictReader(io.StringIO(forecast.decode())))
    assert len(forecasts)==4 and {(r["asset"],r["version"]) for r in forecasts}=={(k,v) for k in KEYS for v in WINDOWS}
    for r in forecasts:
        assert r["day"]==str(DAY) and r["observed"]=="2026-12-11" and r["scheduled"]=="0"
        assert r["training_through"]=="2026-09-30" and int(r["n_train"])>=500
        assert all(math.isfinite(float(r[m])) for m in MODELS)
    return forecasts,dict(prediction_commit=PIN,protocol_commit=PROTOCOL,receipt=receipt,
                           commit_utc=committed.astimezone(UTC).isoformat(),deadline_utc=deadline.astimezone(UTC).isoformat(),
                           lead_seconds=(deadline-committed).total_seconds())


def archive(key,interval,day):
    p = Path(".local/hours194",f"{key}-{interval}-{day}.zip")
    digest,name = Path(str(p)+".CHECKSUM").read_text().split()
    buf = p.read_bytes()
    assert name==p.name and sha256(buf).hexdigest()==digest
    with zipfile.ZipFile(io.BytesIO(buf)) as z:
        assert z.namelist()==[p.stem+".csv"] and z.infolist()[0].file_size<3000000
        rows = list(csv.DictReader(io.StringIO(z.read(z.namelist()[0]).decode("utf8"))))
    step = {"1m":60000,"1d":86400000}[interval]
    assert len(rows)==86400000//step
    t0 = int(datetime.combine(day,time(),tzinfo=UTC).timestamp())*1000
    prices = []
    for i,row in enumerate(rows):
        assert int(row["open_time"])==t0+i*step and int(row["close_time"])==t0+(i+1)*step-1
        o,h,l,c = (Decimal(row[v]) for v in ["open","high","low","close"])
        assert all(x.is_finite() for x in (o,h,l,c)) and 0<l<=min(o,c)<=max(o,c)<=h
        prices.append((o,h,l,c))
    return prices,digest


def ohlc(rows):
    return rows[0][0],max(v[1] for v in rows),min(v[2] for v in rows),rows[-1][3]


def score(key,minute,r):
    begin,end = [datetime.combine(DAY,x,tzinfo=NY).astimezone(UTC) for x in WINDOWS[r["version"]]]
    lo,hi = [int((t-START).total_seconds()/60) for t in (begin,end)]
    assert 0<=lo<hi<=1440 and hi-lo in (30,105)
    _,high,low,_ = ohlc(minute[lo:hi])
    assert high>low
    ratio = high/low
    target = math.log(math.log(float(ratio)))
    errors = {m:float(r[m])-target for m in MODELS}
    return dict(asset=key,version=r["version"],day=str(DAY),start_utc=begin.isoformat(),end_exclusive_utc=end.isoformat(),
                minutes=hi-lo,high=float(high),low=float(low),ratio=float(ratio),ratio_decimal=str(ratio),y=target,
                squared={m:e*e for m,e in errors.items()},absolute={m:abs(e) for m,e in errors.items()})


def run():
    if datetime.now(UTC)<READY:
        raise RuntimeError("UTC day has not closed")
    forecasts,meta = pinned()
    summary = []
    audit = {}
    for k in KEYS:
        _,prior = archive(k,"1m",date(2026,12,11))
        assert prior==meta["receipt"]["inputs"][k]
        minute,h1 = archive(k,"1m",DAY)
        daily,h2 = archive(k,"1d",DAY)
        assert ohlc(minute)==daily[0]
        audit[k] = dict(sha256_1m=h1,sha256_1d=h2,sha256_prior=prior,minute_rows=len(minute),
                        daily_ohlc=[str(x) for x in daily[0]],daily_ohlc_exact=True)
        summary.extend(score(k,minute,r) for r in forecasts if r["asset"]==k)
    return dict(origins=1,status="ORDINARY_DAY_ONLY",environment=sys.version,metadata=meta,
                maturity_utc=READY.isoformat(),audit=audit,rows=summary)


if __name__=="__main__":
    result = run()
    Path("r320").mkdir(exist_ok=True)
    Path("r320/independent.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(result["metadata"]["commit_utc"],result["metadata"]["lead_seconds"])
    for row in result["rows"]:
        print(row["asset"],row["version"],row["ratio"],row["y"],row["squared"],row["absolute"])
