"""R267 independent replay. Set OPENBLAS_NUM_THREADS=1 before python -B review267.py."""
from datetime import date
from pathlib import Path
from hashlib import sha256
import json, csv, sys, os, subprocess
import numpy as np
import duckdb
import pandas as pd
from review202 import read_month, ROOT, START
from review30 import DAY, FIRST, LAST, fit

LOCK = "375068a419a61402fb3317a4308cfea59791655c"
COINS = ("BTCUSDT","ETHUSDT")
COLUMNS = ["y","U","latest","priorweek","S","C","Sfull","Cfull","Sweekend","Cweekend"]
ENV = dict(python=sys.version,executable=sys.executable,numpy=np.__version__,pandas=pd.__version__,
           duckdb=duckdb.__version__,OPENBLAS_NUM_THREADS=os.getenv("OPENBLAS_NUM_THREADS"),
           invocation="python -B review267.py")


def daily():
    for file in ("design264.md","freeze267.md","freeze235.md","joint264.py","joint265.py",
                 "snapshot.json","r173/pages.csv","r173/quality.csv","review202.py","review30.py"):
        blob = subprocess.check_output(["git","show",LOCK+":./"+file])
        assert blob.replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
    m = (ROOT/"data_center/normalized/manifest.json").read_bytes()
    assert sha256(m).hexdigest()==json.loads(Path("snapshot.json").read_bytes())["manifest_sha256"]
    files = [str(ROOT/"data_center"/x) for x in json.loads(m)["files"]["bars"]]
    db = duckdb.connect(config={"threads":2})
    rows = db.execute("""select symbol,session,close from read_parquet(?) where
                source='binance' and quality='PASS' and market='mark' and interval='1d'
                and symbol in ('BTCUSDT','ETHUSDT')""",[files]).fetchall()
    mark = {(k,date.fromisoformat(str(day))):close for k,day,close in rows}
    assert len(mark)==len(rows)
    return mark


def paths(k,mark):
    with open("r173/pages.csv",encoding="utf8") as f:
        pages = {r["month"]:r["sha"] for r in csv.DictReader(f) if r["symbol"]==k}
    assert len(pages)==82
    result,stats,mismatch,gaps,errors = {},{},{},[],[]
    for ym,digest in sorted(pages.items()):
        for d,a in read_month(k,ym,digest):
            counts = stats.setdefault(d.year,[0,0,0,0])
            counts[0]+=1
            if a is None:
                gaps.append(str(d))
                continue
            counts[1]+=1
            close = mark.get((k,d))
            if close is None or not np.isclose(close,a[-1,1],rtol=1e-10,atol=1e-8):
                counts[2]+=1
                mismatch[str(d)] = dict(daily=close,minute=a[-1,1])
                continue
            errors.append(abs(a[-1,1]/close-1))
            counts[3]+=1
            sample = np.r_[a[0,0],a[4::5,1]]
            assert len(sample)==289 and d not in result
            result[d] = np.log(sample[1:]/sample[:-1])
    with open("r173/quality.csv",encoding="utf8") as f:
        ref = {int(r["year"]):[int(r[c]) for c in ("n","valid","mismatch","kept")]
               for r in csv.DictReader(f) if r["asset"]==k}
    assert stats==ref
    return result,dict(pages=len(pages),used=len(result),bad_minutes=gaps,close_mismatch=mismatch,
                       max_kept_close_ratio_error=float(max(errors)))


def joint():
    refs = daily()
    (a,aa),(b,bb) = [paths(k,refs) for k in COINS]
    data = {}
    errors = []
    for d in sorted(set(a)&set(b)):
        x,y = a[d],b[d]
        vx,vy,xy = x@x,y@y,x@y
        pair = (x-y)@(x-y)
        check = vx+vy-2*xy
        assert np.isclose(pair,check,atol=1e-18,rtol=1e-11)
        errors.append(abs(pair-check))
        rho = xy/np.sqrt(vx*vy)
        assert -1<rho<1
        data[d] = np.array([np.arctanh(rho),.5*np.log(pair),.5*np.log(vx),.5*np.log(vy)])
    return data,dict(BTCUSDT=aa,ETHUSDT=bb,common=len(data),max_identity_error=float(max(errors)))


def design(data,k,lag):
    col = 0 if k=="z" else 1
    order = [col,2,3,1-col]
    dates,rows = [],[]
    for target_day in sorted(data):
        d = target_day-DAY
        week_before = target_day-7*DAY
        if week_before not in data:
            continue
        dates_needed = [d-(lag+n)*DAY for n in range(30)]
        if not all(t in data for t in dates_needed):
            continue
        block = np.array([data[t] for t in dates_needed])[:,order]
        features = np.stack([block[0],block[:7].mean(axis=0),block.mean(axis=0)],axis=1).ravel()
        w = target_day.weekday()
        rows.append([*features,*np.eye(7)[w],float(w>=5),data[week_before][col],data[target_day][col]])
        dates.append(d)
    return np.array(dates),np.array(rows)


def predict(data,k,lag):
    ds,a = design(data,k,lag)
    schema = {}
    for tag,extra in [("",[]),("full",list(range(12,19))),("weekend",[19])]:
        for base,n in [("S",3),("C",12)]:
            schema[base+tag] = list(range(n))+extra
    parts,train = [],{}
    for y in range(2024,2027):
        for m in (1,4,7,10):
            q = date(y,m,1)
            u = date(y,m+3,1) if m<10 else date(y+1,1,1)
            tr = a[ds<q-DAY]
            te = a[(ds>=q)&(ds<u)&(ds<=LAST)]
            assert len(tr)>=500
            train[str(q)]=len(tr)
            parts.append(np.column_stack([te[:,-1],np.full(len(te),tr[:,-1].mean()),te[:,0],te[:,-2]]
                         +[fit(tr,te,v)[0] for v in schema.values()]))
    ix = ds[(ds>=FIRST)&(ds<=LAST)]
    rows = np.vstack(parts)
    assert len(rows)==len(ix)
    path = Path(f".local/review267-{k}"+("-lag" if lag else "")+".csv")
    with path.open("w",encoding="utf8",newline="") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["day",*COLUMNS])
        writer.writerows([d,*r] for d,r in zip(ix,rows))
    return ix,dict(zip(COLUMNS,rows.T)),train


def pvalue(gain,length):
    n = len(gain)
    starts = np.random.default_rng(20261214).integers(n,size=(19999,(n+length-1)//length))
    hits = 0
    mean = gain.mean()
    for s in range(0,len(starts),250):
        b = starts[s:s+250]
        idx = (b[:,:,None]+np.arange(length))%n
        replicate = gain[idx.reshape(len(b),-1)[:,:n]].mean(axis=1)
        hits += int(sum(replicate-mean>=mean))
    return (hits+1)/20000


def score(k,tag,main,delayed,audit):
    ds,pred,tr = main
    ds1,late,tr1 = delayed
    e = {c:np.abs(pred[c]-pred["y"]) for c in COLUMNS[1:]}
    a = {c:r*r for c,r in e.items()}
    lag = {c:float(np.mean((late[c]-late["y"])**2)) for c in COLUMNS[1:]}
    mse = {c:float(v.mean()) for c,v in a.items()}
    year = np.array([d.year for d in ds])
    weekend = sum((d+DAY).weekday()>=5 for d in ds)
    tests = {}
    for b in ["S","C"]:
        x = b+tag
        diff = a[b]-a[x]
        def skill(mask):
            return float(diff[mask].sum()/a[b][mask].sum())
        annual = {str(y):skill(year==y) for y in sorted(set(year))}
        min_year = min(skill(year!=y) for y in set(year))
        sums = np.convolve(diff,np.ones(28),mode="valid")
        _,i,j = max((sums[h]+sums[l],h,l) for h in range(len(sums)-28)
                    for l in range(h+28,len(sums)))
        keep = np.ones(len(ds),dtype=bool)
        keep[i:i+28] = keep[j:j+28] = False
        trim = np.ones(len(ds),dtype=bool)
        trim[np.argsort(diff)[-3:]] = False
        mae = float(1-e[x].sum()/e[b].sum())
        lag_skill = 1-lag[x]/lag[b]
        for block in (28,84):
            p = pvalue(diff,block)
            adj = min(1.,16*p)
            ok = dict(skill=skill(slice(None))>=.01,mae=mae>0,annual=min(annual.values())>0,
                      min_year=min_year>0,drop=skill(keep)>0,trim=skill(trim)>0,
                      lag=lag_skill>0,adjusted=adj<=.05)
            if b=="C":
                ok["vs_controls"] = mse[x]<min(mse[t] for t in ["S","C","U","latest","priorweek"])
            tests[f"{b}_{block}"] = dict(skill=skill(slice(None)),mae=mae,annual=annual,min_year=min_year,
                drop=skill(keep),starts=[str(ds[i]),str(ds[j])],trim=skill(trim),lag_skill=lag_skill,
                p=p,adjusted=adj,failed=[c for c,v in ok.items() if not v],
                full_vs_weekend=1-mse[b+"full"]/mse[b+"weekend"])
    status = "REJECTED" if any(t["failed"] for t in tests.values()) else "HISTORICAL_LIMITED"
    if len(ds)<800 or min(weekend,len(ds)-weekend)<150 or len(set(year))<3:
        status = "BLOCKED"
    return dict(n=len(ds),lag_n=len(ds1),status=status,tests=tests,freeze=LOCK,weekend_n=weekend,
                mse=mse,lag_mse=lag,training=tr,lag_training=tr1,audit=audit,environment=ENV,
                method="Independent Agent, raw mark slots, explicit UTC panels, augmented least squares and circular resampling")


if __name__=="__main__":
    data,audit = joint()
    print(audit,flush=True)
    results = {}
    for k in ["z","q"]:
        now,late = [predict(data,k,lag) for lag in (0,1)]
        for tag in ["full","weekend"]:
            r = results[k+"-"+tag] = score(k,tag,now,late,audit)
            print(k,tag,r["status"],r["n"],r["lag_n"],[(s,v["skill"],v["lag_skill"],v["adjusted"],v["failed"]) for s,v in r["tests"].items()],flush=True)
    Path("r267").mkdir(exist_ok=True)
    Path("r267/independent.json").write_text(json.dumps(results,indent=2,allow_nan=False)+"\n",encoding="utf8")
