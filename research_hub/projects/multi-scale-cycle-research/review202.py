"""R202 independent mark-volatility path replay. Local files only. Run python -B review202.py."""
from datetime import date
from pathlib import Path
from hashlib import sha256
from calendar import monthrange
import csv, json, subprocess, zipfile, io
import numpy as np
import pandas as pd
import duckdb
from review30 import DAY,FIRST,LAST,panel,fit,bootstrap

LOCK = "d15db1adcc3057d7ef6ece7416a80834e2b7b632"
ROOT = Path("H:/Quant/data/local")
MONTHS = ROOT/"market_research/crypto_intraday/volume_continuation_inputs/monthly/markPriceKlines"
START = date(2020,1,1)
EPOCH = date(1970,1,1)
KEYS = ("BTCUSDT","ETHUSDT")


def inputs():
    for file in ["freeze202.md","design200.md","design173.md","minute173.py","timing201.py",
                 "calendar28.py","review30.py","validate30.py","conditional23.py","screen.py",
                 "snapshot.json","range.sha256","r173/pages.csv","r173/quality.csv",
                 *[f"r174/{k}.json" for k in KEYS]]:
        frozen = subprocess.check_output(["git","show",LOCK+":./"+file])
        assert frozen.replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
    meta = json.loads(Path("snapshot.json").read_bytes())
    manifest = (ROOT/"data_center/normalized/manifest.json").read_bytes()
    assert sha256(manifest).hexdigest()==meta["manifest_sha256"]
    files = [str(ROOT/"data_center"/x) for x in json.loads(manifest)["files"]["bars"]]
    db = duckdb.connect(config={"threads":2})
    close = db.execute("""select symbol,session,close from read_parquet(?) where source='binance'
        and market='mark' and quality='PASS' and interval='1d' and symbol in ('BTCUSDT','ETHUSDT')""",
        [files]).fetchall()
    marks = {(k,date.fromisoformat(str(t))):v for k,t,v in close}
    assert len(marks)==len(close)
    src = {}
    for name,digest in [("range",Path("range.sha256").read_text().strip()),("bars",meta["inputs"]["bars"])]:
        p = Path(".local",name+".csv")
        assert sha256(p.read_bytes()).hexdigest()==digest
        with p.open(encoding="utf8") as f:
            src[name] = list(csv.DictReader(f))
    return src,marks


def read_month(k,ym,expected):
    p = (MONTHS/k/"1m" if ym>="2020-12" else Path(".local/mark173"))/f"{k}-1m-{ym}.zip"
    digest,filename = Path(str(p)+".CHECKSUM").read_text().split()
    buf = p.read_bytes()
    assert filename==p.name and sha256(buf).hexdigest()==digest==expected
    with zipfile.ZipFile(io.BytesIO(buf)) as z:
        assert z.namelist()==[p.stem+".csv"] and z.infolist()[0].file_size<30000000
        data = z.read(z.namelist()[0])
    a = pd.read_csv(io.BytesIO(data),header=None,skiprows=int(data.startswith(b"open_time")),usecols=[0,1,4,6])
    start = date.fromisoformat(ym+"-01")
    assert (a[0]%60000==0).all() and (a[6]-a[0]==59999).all()
    offset = a[0].to_numpy()//60000-(start-EPOCH).days*1440
    days = monthrange(start.year,start.month)[1]
    assert offset.min()>=0 and offset.max()<days*1440
    counts = np.bincount(offset,minlength=days*1440).reshape(days,1440)
    prices = np.full((days*1440,2),np.nan)
    prices[offset] = a[[1,4]].to_numpy()
    for i,x in enumerate(prices.reshape(days,1440,2)):
        d = start+i*DAY
        if d<=LAST+DAY:
            yield d,x if (counts[i]==1).all() and np.isfinite(x).all() and (x>0).all() else None


def paths(k,marks):
    with open("r173/pages.csv",encoding="utf8") as f:
        pages = {r["month"]:r["sha"] for r in csv.DictReader(f) if r["symbol"]==k}
    assert len(pages)==82
    rv,energy,stats = {},{},{}
    for ym,digest in sorted(pages.items()):
        for d,x in read_month(k,ym,digest):
            counters = stats.setdefault(d.year,[0,0,0,0])
            counters[0]+=1
            if x is None:
                continue
            counters[1]+=1
            if not np.isclose(x[-1,1],marks.get((k,d),np.nan),rtol=1e-10,atol=1e-8):
                counters[2]+=1
                continue
            counters[3]+=1
            snaps = np.r_[x[0,0],x[4::5,1]]
            assert len(snaps)==289
            r = np.log(snaps[1:]/snaps[:-1])
            v = np.array([z@z for z in np.split(r,3)])
            assert min(v)>0
            rv[d] = .5*np.log(r@r)
            energy[d] = v
    with open("r173/quality.csv",encoding="utf8") as f:
        expected = {int(r["year"]):[int(r[c]) for c in ("n","valid","mismatch","kept")]
                    for r in csv.DictReader(f) if r["asset"]==k}
    assert stats==expected
    prior = pd.read_csv(".local/mark173/"+k+".csv",index_col=0,parse_dates=[0])
    assert sha256(prior.to_csv(lineterminator="\n").encode()).hexdigest()==json.loads(Path("r174",k+".json").read_bytes())["sha256"]
    assert set(rv)==set(prior.rv.dropna().index.date)
    err = max(abs(rv[t.date()]-v) for t,v in prior.rv.dropna().items())
    assert err<1e-11
    return rv,energy,dict(pages=len(pages),kept=len(rv),max_rv_difference=err,annual_counts=stats)


def features(spot,key,rv,energy):
    ds,prices = panel(spot,key)
    inputs = {}
    for d,row in zip(ds,prices):
        history = np.array([rv.get(d-i*DAY,np.nan) for i in range(30)])
        if not np.isfinite(history).all():
            continue
        v = energy[d]
        inputs[d] = [rv[d],history[:7].mean(),history.mean(),*row[3:8],row[0],
                     v[0]/v.sum(),v[2]/v.sum(),*(.5*np.log(v))]
    return inputs


def predict(values,rv,lag):
    ds = sorted(d for d in values if d-lag*DAY in values and d+DAY in rv)
    a = np.array([values[d-lag*DAY]+list(np.eye(7)[(d+DAY).weekday()])+[rv[d+DAY]] for d in ds])
    dates = np.array(ds)
    cols = {}
    for name,base in [("C",list(range(9))),("HAR",list(range(3)))]:
        for suffix,extra in [("",[]),("early",[9]),("late",[10]),("all",[11,12,13])]:
            cols[name+suffix] = base+list(range(14,21))+extra
    counts,parts = {},[]
    for y in range(2024,2027):
        for m in (1,4,7,10):
            q = date(y,m,1)
            end = date(y,m+3,1) if m<10 else date(y+1,1,1)
            tr = a[dates<q-DAY]
            te = a[(dates>=q)&(dates<end)&(dates<=LAST)]
            assert len(tr)>=500
            counts[str(q)] = len(tr)
            parts.append(np.column_stack([te[:,-1],te[:,0]]+[fit(tr,te,c)[0] for c in cols.values()]))
    rows = np.vstack(parts)
    ix = dates[(dates>=FIRST)&(dates<=LAST)]
    assert len(rows)==len(ix) and np.array_equal(rows[:,0],[rv[d+DAY] for d in ix])
    return ix,dict(zip(["y","today",*cols],rows.T)),counts


def test(base,alt,ds,delayed,mse,name):
    gain = base-alt
    def skill(mask):
        return float(gain[mask].sum()/base[mask].sum())
    years = np.array([d.year for d in ds])
    weekend = np.array([(d+DAY).weekday()>=5 for d in ds])
    annual = {str(y):skill(years==y) for y in sorted(set(years))}
    min_year = min(skill(years!=y) for y in set(years))
    sums = np.convolve(gain,np.ones(28),mode="valid")
    _,i,j = max((sums[k]+sums[m],k,m) for k in range(len(sums)-28)
                for m in range(k+28,len(sums)))
    keep = np.ones(len(ds),dtype=bool)
    keep[i:i+28] = keep[j:j+28] = False
    omit2 = skill(keep)
    boot = {}
    for b in (28,84):
        p = bootstrap(gain,b)["p"]
        boot[str(b)] = dict(p=p,adjusted=min(1.,16*p))
    checks = dict(gain=skill(slice(None))>=.01,annual=min(annual.values())>0,
                  first=alt.mean()<mse[name+"early"],last=alt.mean()<mse[name+"late"],
                  today=alt.mean()<mse["today"],omit2=omit2>0,min_year=min_year>0,
                  weekend=skill(weekend)>=-.01,weekday=skill(~weekend)>=-.01,
                  p28=boot["28"]["adjusted"]<=.05,p84=boot["84"]["adjusted"]<=.05)
    return dict(skill=skill(slice(None)),years=annual,min_year=min_year,omit2=omit2,lag=delayed,
                starts=[str(ds[i]),str(ds[j])],weekday=skill(~weekend),weekend=skill(weekend),
                bootstrap=boot,failed=[k for k,v in checks.items() if not v])


def replay(k,spot,marks):
    rv,energy,audit = paths(k,marks)
    x = features(spot,k,rv,energy)
    ds,raw,tr = predict(x,rv,0)
    ds1,lag,tr1 = predict(x,rv,1)
    assert set(ds1)<=set(ds)
    with Path(".local/review202-"+k+".csv").open("w",encoding="utf8",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        keys = ["y","C","Call","HAR","HARall"]
        w.writerow(["day"]+keys)
        w.writerows(zip(ds,*(raw[j] for j in keys)))
    loss = {j:(v-raw["y"])**2 for j,v in raw.items() if j!="y"}
    mse = {j:float(v.mean()) for j,v in loss.items()}
    lag_mse = {j:float(np.mean((v-lag["y"])**2)) for j,v in lag.items() if j!="y"}
    tests = {n:test(loss[n],loss[n+"all"],ds,1-lag_mse[n+"all"]/lag_mse[n],mse,n) for n in ("C","HAR")}
    weekend_n = sum((d+DAY).weekday()>=5 for d in ds)
    status = "REJECTED" if any(t["failed"] for t in tests.values()) else "HISTORICAL_PREDICTIVE"
    if len(ds)<800 or len(set(d.year for d in ds))<3 or min(weekend_n,len(ds)-weekend_n)<150:
        status = "BLOCKED"
    return dict(status=status,n=len(ds),lag_n=len(ds1),weekend_n=weekend_n,freeze=LOCK,mse=mse,
                lag_mse=lag_mse,training=tr,lag_training=tr1,tests=tests,audit=audit,
                method="Independent Agent, exact minute slots, five-minute mark ratios, augmented least squares and explicit circular blocks")


if __name__=="__main__":
    spot,marks = inputs()
    out = {}
    for key in KEYS:
        v = out[key] = replay(key,spot,marks)
        print(key,v["status"],v["n"],v["lag_n"],v["audit"]["max_rv_difference"],v["tests"],flush=True)
    Path("r202").mkdir(exist_ok=True)
    Path("r202/independent.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
