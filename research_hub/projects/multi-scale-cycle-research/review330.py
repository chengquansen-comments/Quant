"""R330 independent reproduction. Run python -B review330.py, OPENBLAS_NUM_THREADS=1."""
from datetime import date,datetime,time,timezone
from pathlib import Path
from hashlib import sha256
from collections import defaultdict
import csv,gzip,json,zipfile,io,subprocess
import numpy as np
import pandas as pd
from review309 import NY,HALF,calendar,SIP,MONTHS,EPOCH,ENV
from review30 import smooth,fit,bootstrap

LOCK = "17fea6709638a04345bed7a23494bb74e5e04402"
PRE = Path("H:/Quant/data/local/soxs_template/v7_hourly_inputs/sip_proxy_v1")
ASSETS = ["SOXS","SOXL","SPY"]
FIRST,LAST = date(2020,1,2),date(2026,7,28)
ENV = dict(ENV,invocation="python -B review330.py")


def inputs():
    for name in ("freeze330.md","design327.md","dispersion327.py","opening329.py","review309.py",
                 "review30.py","r66/checks.json","r173/pages.csv","soxs.sha256","snapshot.json",
                 "r34/tentative.csv","r306/notices.csv","r156/releases.csv","r327/coverage.csv"):
        b = subprocess.check_output(["git","show",LOCK+":./"+name])
        assert b.replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    p = Path(".local/bars.csv")
    assert sha256(p.read_bytes()).hexdigest()==json.loads(Path("snapshot.json").read_bytes())["inputs"]["bars"]
    with p.open(encoding="utf8") as f:
        days = [date.fromisoformat(r["day"]) for r in csv.DictReader(f) if r["symbol"]=="SOXX" and r["quality"]=="PASS"]
    days = [d for d in days if FIRST<=d<=LAST and d not in HALF]
    announced,_ = calendar(days)
    with open("r34/tentative.csv",encoding="utf8") as f:
        fed = {date.fromisoformat(r["scheduled"]) for r in csv.DictReader(f) if r["published"]<r["scheduled"]}
    assert len(fed)==88
    p = Path(".local/soxs.csv")
    assert sha256(p.read_bytes()).hexdigest()==Path("soxs.sha256").read_text().strip()
    with p.open(encoding="utf8") as f:
        records = [(date.fromisoformat(r["day"]),float(r["close"])) for r in csv.DictReader(f)]
    c = 1/np.array([v for d,v in records])
    lc = np.log(c)
    ret = np.diff(lc,prepend=np.nan)
    ew = np.sqrt(smooth(ret**2))
    prior = {}
    for i in range(62,len(records)-1):
        d = records[i+1][0]
        prior[d] = records[i][1],[np.sqrt(np.mean(np.minimum(ret[i-29:i+1],0)**2)),
                      lc[i]-lc[i-21],np.log(c[i]/max(c[i-62:i+1])),ew[i],ret[i-20:i+1].std(ddof=1)]
    return days,announced,fed,prior


def valid(r):
    return r["n"]>0 and 0<r["l"]<=min(r["c"],r["o"])<=max(r["c"],r["o"])<=r["h"]


def stocks():
    meta = json.loads((PRE/"manifest.json").read_bytes())
    assert len(meta["files"])==20 and meta["timeframe"]=="30Min"
    pre,reg = {},{}
    for name,h in meta["files"].items():
        p = Path(name)
        assert p.parent.resolve()==PRE.resolve()
        b = p.read_bytes()
        assert sha256(b).hexdigest()==h
        raw = json.loads(gzip.decompress(b))
        assert all(raw["request"][k]==v for k,v in {"feed":"sip","adjustment":"split","timeframe":"30Min"}.items())
        for page in raw["pages"]:
            for key,bars in page["bars"].items():
                for r in bars:
                    t = datetime.fromisoformat(r["t"]).astimezone(NY)
                    if t.time()==time(8,30) and valid(r):
                        idx = (t.date(),key)
                        assert idx not in pre or pre[idx]==r
                        pre[idx] = r
    m = (SIP/"manifest.json").read_bytes()
    assert sha256(m).hexdigest()==json.loads(Path("r66/checks.json").read_bytes())["manifest"]
    for p in json.loads(m)["pages"]:
        b = (SIP/p["path"]).read_bytes()
        assert sha256(b).hexdigest()==p["sha256"]
        records = json.loads(b)["bars"]["SOXS"]
        assert len(records)==p["rows"]
        for r in records:
            t = datetime.fromisoformat(r["t"]).astimezone(NY)
            if t.hour==9 and t.minute in (30,45) and valid(r):
                idx = (t.date(),t.minute)
                assert idx not in reg or reg[idx]==r
                reg[idx] = r
    return pre,reg


def mark(k,days):
    ix = defaultdict(list)
    for d in days:
        t = datetime.combine(d,time(8,30),tzinfo=NY).astimezone(timezone.utc)
        assert t.date()==d
        ix[d.strftime("%Y-%m")].append((d,int(t.timestamp()/60)))
    with open("r173/pages.csv",encoding="utf8") as f:
        pages = {r["month"]:r["sha"] for r in csv.DictReader(f) if r["symbol"]==k}
    assert len(pages)==82
    result = {}
    for ym,digest in sorted(pages.items()):
        p = (MONTHS/k/"1m" if ym>="2020-12" else Path(".local/mark173"))/f"{k}-1m-{ym}.zip"
        h,name = Path(str(p)+".CHECKSUM").read_text().split()
        buf = p.read_bytes()
        assert digest==h==sha256(buf).hexdigest() and name==p.name
        with zipfile.ZipFile(io.BytesIO(buf)) as z:
            assert z.namelist()==[p.stem+".csv"]
            payload = z.read(z.namelist()[0])
        a = pd.read_csv(io.BytesIO(payload),header=None,skiprows=int(payload.startswith(b"open_time")),usecols=[0,1,2,3,4,6])
        assert (a[0]%60000==0).all() and (a[6]-a[0]==59999).all()
        a.index = a[0]//60000
        a = a[~a.index.duplicated(keep=False)]
        for d,start in ix[ym]:
            x = a.reindex(np.arange(start,start+30))[[1,2,3,4]].to_numpy()
            if np.isfinite(x).all() and (x>0).all():
                result[d] = np.diff(np.log(np.r_[x[0,0],x[:,3]]))
    return result


def panel():
    days,announced,fed,prior = inputs()
    pre,reg = stocks()
    btc,eth = [mark(k,days) for k in ("BTCUSDT","ETHUSDT")]
    crypto = {}
    for d in set(btc)&set(eth):
        v = .5*(btc[d]+eth[d])
        if v@v>0:
            crypto[d] = .5*np.log(v@v)
    with open("r327/coverage.csv",encoding="utf8") as f:
        for row in csv.DictReader(f):
            both = [d for d in days if d.year==int(row["year"]) and all((d,k) in pre for k in ASSETS) and d in crypto]
            assert len(both)==int(row["common"]) and sum(d in announced for d in both)==int(row["calendar"])
    y = np.full(len(days),np.nan)
    for i,d in enumerate(days):
        if (d,"SOXS") in pre and (d,30) in reg and (d,45) in reg:
            hi = max(reg[d,30]["h"],reg[d,45]["h"])
            y[i] = max(0.,np.log(hi/pre[d,"SOXS"]["c"]))
    ds,rows = [],[]
    for i,d in enumerate(days):
        if not np.isfinite(y[i]) or d not in announced or d not in crypto or not all((d,k) in pre for k in ASSETS):
            continue
        means = []
        for n,m in [(1,1),(5,4),(21,15)]:
            s = y[max(0,i-n):i]
            s = s[np.isfinite(s)]
            if len(s)>=m:
                means.append(s.mean())
        if len(means)!=3:
            continue
        g = np.log(pre[d,"SOXS"]["c"]/prior[d][0])
        span = [np.log1p(10000*np.log(pre[d,k]["h"]/pre[d,k]["l"])) for k in ASSETS]
        rows.append([g,abs(g),announced[d],float(d in fed),*np.eye(5)[d.weekday()],*means,
                     *prior[d][1],*span,crypto[d],y[i]])
        ds.append(d)
    return np.array(ds),np.array(rows)


def predict():
    ds,a = panel()
    cols = {"gap":[0,1]}
    for j,n in enumerate((0,1,3,4)):
        for name,length in [("S",12),("C",17)]:
            cols[name+str(j)] = list(range(length))+list(range(17,17+n))
    parts,counts = [],{}
    for year in [2025,2026]:
        for m in [1,4,7,10]:
            q = date(year,m,1)
            end = date(year+1,1,1) if m==10 else date(year,m+3,1)
            tr = a[ds<q]
            te = a[(ds>=q)&(ds<end)]
            if not len(te):
                continue
            assert len(tr)>=500
            counts[str(q)] = len(tr)
            parts.append(np.column_stack([te[:,-1],te[:,2],np.full(len(te),tr[:,-1].mean())]+
                         [np.maximum(0,fit(tr,te,c)[0]) for c in cols.values()]))
    dates = ds[ds>=date(2025,1,1)]
    rows = np.vstack(parts)
    assert len(rows)==len(dates)
    keys = ["y","scheduled","U",*cols]
    with Path(".local/review330.csv").open("w",encoding="utf8",newline="") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["day",*keys])
        writer.writerows([d,*r] for d,r in zip(dates,rows))
    return dates,dict(zip(keys,rows.T)),counts


def evaluate():
    dates,z,training = predict()
    err = {k:abs(v-z["y"]) for k,v in z.items() if k not in ("y","scheduled")}
    loss = {k:v**2 for k,v in err.items()}
    mse = {k:float(v.mean()) for k,v in loss.items()}
    tests = {}
    years = np.array([d.year for d in dates])
    for name in ["S","C"]:
        b,x = name+"0",name+"1"
        diff = loss[b]-loss[x]
        def gain(mask):
            return float(diff[mask].sum()/loss[b][mask].sum())
        annual = {str(year):gain(years==year) for year in sorted(set(years))}
        omit = min(gain(years!=year) for year in set(years))
        mae = float(1-err[x].sum()/err[b].sum())
        block = np.convolve(diff,np.ones(28),mode="valid")
        _,i,j = max((block[k]+block[t],k,t) for k in range(len(block)-28) for t in range(k+28,len(block)))
        keep = np.ones(len(dates),dtype=bool)
        keep[i:i+28] = keep[j:j+28] = False
        trim = np.ones(len(dates),dtype=bool)
        trim[np.argsort(err["U"])[-3:]] = False
        for l in (28,84):
            p = bootstrap(diff,l)["p"]
            adj = min(1.,24*p)
            checks = dict(gain=gain(slice(None))>=.01,mae=mae>0,
                          years=sum(v>0 for v in annual.values())>len(annual)/2,omit=omit>0,
                          drop=gain(keep)>0,trim=gain(trim)>0,p=adj<=.05)
            if name=="C":
                checks["controls"] = mse[x]<min(mse[k] for k in ["U","gap","S0","C0"])
            tests[name+"_"+str(l)] = dict(skill=gain(slice(None)),adjusted=adj,raw=p,annual=annual,
                       mae=mae,omit=omit,drop=gain(keep),trim=gain(trim),starts=[str(dates[i]),str(dates[j])],
                       removed=[str(d) for d in dates[~trim]],failed=[k for k,v in checks.items() if not v])
    status = "BLOCKED" if len(set(years))<3 else ("REJECTED" if any(t["failed"] for t in tests.values()) else "HISTORICAL_LIMITED")
    return dict(freeze=LOCK,status=status,n=len(dates),events=int(z["scheduled"].sum()),first=str(dates[0]),last=str(dates[-1]),
                tests=tests,training=training,mse=mse,environment=ENV,
                method="Independent Agent, raw R209 and R66 candles, R173 local minute slots only, augmented least squares")


if __name__=="__main__":
    result = evaluate()
    Path("r330").mkdir(exist_ok=True)
    Path("r330/independent.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(result)
