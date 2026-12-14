"""R147 independent replay. Run locally with python -B review147.py, NumPy, DuckDB."""
from pathlib import Path
from datetime import date
from hashlib import sha256
import subprocess, csv, json, gzip
import duckdb
import numpy as np
from review30 import panel,fit,bootstrap,FIRST,LAST,DAY

LOCK = "d2ccec0826aab85c96cf4f58e49e284ed4073c45"
ROOT = Path("H:/Quant/data/local/data_center")
KEYS = ["BTCUSDT","ETHUSDT"]


def inputs():
    for filename in ["freeze147.md","design145.md","counts146.py","calendar28.py","stress31.py",
                     "review30.py","snapshot.json","screen.py","range.sha256","validate30.py",
                     "conditional23.py",*[f"r143/{s}.json" for s in KEYS]]:
        original = subprocess.check_output(["git","show",LOCK+":./"+filename])
        assert original.replace(b"\r\n",b"\n")==Path(filename).read_bytes().replace(b"\r\n",b"\n")
    metadata = json.loads(Path("snapshot.json").read_bytes())
    manifest = (ROOT/"normalized/manifest.json").read_bytes()
    assert sha256(manifest).hexdigest()==metadata["manifest_sha256"]
    files = [str(ROOT/x) for x in json.loads(manifest)["files"]["bars"]]
    db = duckdb.connect(config={"threads":2})
    rows = db.execute("""select symbol,session,open_time,close_time,close,quote_volume,quality,raw_ref
      from read_parquet(?) where source='binance' and market='spot' and adjustment='raw' and interval='1d'
      and symbol in ('BTCUSDT','ETHUSDT') order by symbol,session""",[files]).fetchall()
    price = {}
    for name,digest in [("range",Path("range.sha256").read_text().strip()),("bars",metadata["inputs"]["bars"])]:
        p = Path(".local",name+".csv")
        assert sha256(p.read_bytes()).hexdigest()==digest
        with p.open(encoding="utf8") as f:
            price[name] = list(csv.DictReader(f))
    return rows,price


def activity(rows,key):
    pages = {}
    digest = sha256(b"day,q,n,balance\n")
    series = {}
    mismatches = []
    for sym,session,t,end,close,quote,quality,raw in rows:
        if sym!=key:
            continue
        d = date.fromisoformat(str(session))
        assert t==(d-date(1970,1,1)).days*86400000 and d not in series
        if raw not in pages:
            p = ROOT/raw
            blob = gzip.decompress(p.read_bytes()) if p.suffix==".gz" else p.read_bytes()
            assert sha256(blob).hexdigest()==p.name.split(".")[0]
            payload = json.loads(blob)
            assert payload["request"]["symbol"]==key
            pages[raw] = {int(row[0]):row for row in payload["payload"]}
            assert len(pages[raw])==len(payload["payload"])
        bar = pages[raw][t]
        assert int(bar[6])==end and float(bar[4])==close
        q,n = float(bar[7]),int(bar[8])
        mismatches.append(abs(q-quote))
        assert np.isclose(q,quote,rtol=1e-12,atol=1e-8)
        if quality!="PASS":
            digest.update(f"{d},,,\n".encode())
            series[d] = [np.nan,np.nan]
            continue
        assert n>0 and q>0 and 0<=float(bar[10])<=q and end==t+86399999
        balance = 2*float(bar[10])/q-1
        digest.update(f"{d},{q},{float(n)},{balance}\n".encode())
        series[d] = [q,n]
    assert digest.hexdigest()==json.loads(Path("r143",key+".json").read_bytes())["sha256"]
    dates = list(series)
    assert all(b-a==DAY for a,b in zip(dates,dates[1:]))
    raw = np.array(list(series.values()))
    ratios = {}
    for i in range(28,len(dates)):
        window = raw[i-28:i+1]
        if np.isfinite(window).all():
            ratios[dates[i]] = np.log(window[-1]/np.median(window[:-1],axis=0))
    return ratios,dict(total=len(dates),complete=int(np.isfinite(raw[:,0]).sum()),
                       pages=len(pages),max_quote_difference=max(mismatches),sha256=digest.hexdigest())


def forecast(ds,x,ratios,lag):
    a,dates = [],[]
    for dt,row in zip(ds,x):
        prior = dt-lag*DAY
        if prior in ratios:
            a.append([*row[:8],*np.eye(7)[(dt+DAY).weekday()],*ratios[prior],row[-1]])
            dates.append(dt)
    a,dates = np.array(a),np.array(dates)
    ix = dates[(dates>=FIRST)&(dates<=LAST)]
    assert list(ix)==[FIRST+j*DAY for j in range(1024)]
    cols = {}
    for k,b in [("C",list(range(8))),("HAR",[0,1,2])]:
        for suffix,z in [("",[]),("q",[15]),("n",[16]),("qn",[15,16])]:
            cols[k+suffix] = b+list(range(8,15))+z
    records,training = [],{}
    for year in range(2024,2027):
        for m in (1,4,7,10):
            q = date(year,m,1)
            end = date(year,m+3,1) if m!=10 else date(year+1,1,1)
            tr = a[dates<q-DAY]
            te = a[(dates>=q)&(dates<end)&(dates<=LAST)]
            assert len(tr)>=500
            training[str(q)] = len(tr)
            records.append(np.column_stack([te[:,-1]]+[fit(tr,te,c)[0] for c in cols.values()]))
    allrows = np.vstack(records)
    assert len(allrows)==len(ix)
    return ix,dict(zip(["y",*cols],allrows.T)),training


def compare(base,alt,delayed,ds):
    delta = base-alt
    def skill(mask):
        return float(delta[mask].sum()/base[mask].sum())
    years = np.array([d.year for d in ds])
    annual = {str(y):skill(years==y) for y in sorted(set(years))}
    min_year = min(skill(years!=y) for y in set(years))
    sums = np.convolve(delta,np.ones(28),mode="valid")
    _,i,j = max((sums[k]+sums[m],k,m) for k in range(len(sums)-28) for m in range(k+28,len(sums)))
    keep = np.ones(len(base),dtype=bool)
    keep[i:i+28] = keep[j:j+28] = False
    omit2 = skill(keep)
    weekend = np.array([(d+DAY).weekday()>=5 for d in ds])
    boot = {}
    for b in (28,84):
        p = bootstrap(delta,b)["p"]
        boot[str(b)] = dict(p=p,adjusted=min(1.,p*16))
    checks = dict(gain=skill(slice(None))>=.01,annual=min(annual.values())>0,min_year=min_year>0,
                  omit2=omit2>0,weekend=skill(weekend)>=-.01,weekday=skill(~weekend)>=-.01,
                  lag=delayed>0,p28=boot["28"]["adjusted"]<=.05,p84=boot["84"]["adjusted"]<=.05)
    return dict(skill=skill(slice(None)),years=annual,min_year=min_year,omit2=omit2,lag=delayed,
                weekend=skill(weekend),weekday=skill(~weekend),starts=[str(ds[i]),str(ds[j])],
                bootstrap=boot,failed=[k for k,v in checks.items() if not v])


def run(key,rows,price):
    ratios,audit = activity(rows,key)
    dates,x = panel(price,key)
    ds,pred,tr = forecast(dates,x,ratios,0)
    ds1,other,tr1 = forecast(dates,x,ratios,1)
    assert np.array_equal(ds,ds1) and np.array_equal(pred["y"],other["y"])
    with Path(".local/review147-"+key+".csv").open("w",encoding="utf8",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        extra = {"lag_"+k:v for k,v in other.items() if k!="y"}
        w.writerow(["day",*pred,*extra])
        w.writerows(zip(ds,*pred.values(),*extra.values()))
    losses = {k:(v-pred["y"])**2 for k,v in pred.items() if k!="y"}
    lag = {k:float(np.mean((v-other["y"])**2)) for k,v in other.items() if k!="y"}
    tests = {k:compare(losses[k],losses[k+"q"],1-lag[k+"q"]/lag[k],ds) for k in ("C","HAR")}
    weekend = sum((d+DAY).weekday()>=5 for d in ds)
    status = "REJECTED" if any(t["failed"] for t in tests.values()) else "HISTORICAL_PREDICTIVE"
    if min(weekend,len(ds)-weekend)<150 or len(set(d.year for d in ds))<3 or len(ds)!=1024:
        status = "BLOCKED"
    return dict(freeze=LOCK,status=status,n=len(ds),weekend_n=weekend,tests=tests,training=tr,lag_training=tr1,
                mse={k:float(v.mean()) for k,v in losses.items()},lag_mse=lag,raw=audit,
                method="Independent Agent, raw Binance archive, direct rolling medians, augmented least squares, explicit circular blocks")


if __name__=="__main__":
    rows,price = inputs()
    out = {k:run(k,rows,price) for k in KEYS}
    Path("r147").mkdir(exist_ok=True)
    Path("r147/independent.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
    for k,v in out.items():
        print(k,v["status"],v["raw"],v["tests"])
