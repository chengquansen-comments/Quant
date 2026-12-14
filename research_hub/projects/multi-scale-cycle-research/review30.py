"""R30 independent replay. Run with Python, NumPy and Git from this directory."""
import csv
from datetime import date, timedelta
from pathlib import Path
from hashlib import sha256
import json, subprocess
import numpy as np

LOCK = "8196a25480ee484dce1aed3cbe9acf007f41111c"
DAY = timedelta(days=1)
FIRST, LAST = date(2024,1,1), date(2026,10,20)


def load():
    for name in ("design28.md","freeze30.md","calendar28.py","screen.py","conditional23.py",
                 "range.sha256","snapshot.json"):
        frozen = subprocess.check_output(["git","show",LOCK+":./"+name])
        assert frozen.replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    result = {}
    for name, digest in [("range",Path("range.sha256").read_text().strip()),
                         ("bars",json.loads(Path("snapshot.json").read_bytes())["inputs"]["bars"])]:
        p = Path(".local",name+".csv")
        assert sha256(p.read_bytes()).hexdigest()==digest
        with p.open(encoding="utf8") as f:
            result[name] = list(csv.DictReader(f))
    return result


def smooth(x):
    y = np.full_like(x,np.nan)
    a = None
    weight = 1.
    for i,v in enumerate(x):
        if a is not None:
            weight *= .94
        if np.isfinite(v):
            a = v if a is None else (weight*a+.06*v)/(weight+.06)
            weight = 1.
        if a is not None:
            y[i] = a
    return y


def panel(source,key):
    dates, close = [], []
    for r in source["bars"]:
        if r["symbol"]!=key:
            continue
        d = date.fromisoformat(r["day"])
        assert not dates or d==dates[-1]+DAY
        dates.append(d)
        close.append(float(r["close"]) if r["quality"]=="PASS" else np.nan)
    v = {}
    for r in source["range"]:
        if r["symbol"]!=key:
            continue
        d = date.fromisoformat(r["day"])
        hi,lo = float(r["high"]),float(r["low"])
        assert hi>lo>0 and d not in v
        v[d] = np.log(np.log(hi/lo))
    amp = np.array([v.get(d,np.nan) for d in dates])
    c = np.array(close)
    assert np.array_equal(np.isnan(c),np.isnan(amp))
    lc = np.log(c)
    ret = np.diff(lc,prepend=np.nan)
    ew = np.sqrt(smooth(ret**2))
    ema = smooth(amp)
    rows, ds = [], []
    for i in range(62,len(c)-1):
        if not np.isfinite(c[i-62:i+2]).all():
            continue
        ds.append(dates[i])
        rows.append([amp[i],amp[i-6:i+1].mean(),amp[i-29:i+1].mean(),
                     lc[i]-lc[i-21],np.log(c[i]/max(c[i-62:i+1])),
                     ret[i-20:i+1].std(ddof=1),np.sqrt(np.mean(np.minimum(ret[i-29:i+1],0)**2)),
                     ew[i],float(dates[i+1].weekday() in (5,6)),ema[i],amp[i+1]])
    return np.array(ds),np.array(rows)


def fit(training,test,cols):
    x = training[:,cols]
    avg, scale = x.mean(axis=0),x.std(axis=0)
    z = np.clip((x-avg)/scale,-5,5)
    design = np.column_stack((np.ones(len(x)),z))
    penalty = np.diag([0.]+[np.sqrt(10.)]*len(cols))
    w = np.linalg.lstsq(np.vstack((design,penalty)),
                        np.r_[training[:,-1],np.zeros(len(cols)+1)],rcond=None)[0]
    pred = w[0]+np.clip((test[:,cols]-avg)/scale,-5,5)@w[1:]
    return pred,float(w[-1]/scale[-1])


def bootstrap(d,block):
    rng = np.random.default_rng(20261214)
    n = len(d)
    reps = 19999
    cnt = 0
    for start in range(0,reps,200):
        starts = rng.integers(n,size=(min(reps-start,200),(n+block-1)//block))
        ids = (starts[:,:,None]+np.arange(block))%n
        means = d[ids.reshape(len(starts),-1)[:,:n]].mean(axis=1)
        cnt += int(sum(means-d.mean()>=d.mean()))
    p = (cnt+1)/20000
    return {"p":p,"adjusted":min(1.,8*p)}


def compare(base,alt,years,weekend):
    gain = base-alt
    def skill(mask):
        return float(gain[mask].sum()/base[mask].sum())
    annual = {str(y):skill(years==y) for y in np.unique(years)}
    omitted = min(skill(years!=y) for y in np.unique(years))
    idx = np.arange(len(base))
    omit28 = min(skill((idx>i)|(idx<=i-28)) for i in idx)
    sums = np.convolve(gain,np.ones(28),mode="valid")
    _,i,j = max((sums[k]+sums[m],k,m) for k in range(len(sums)-28)
                 for m in range(k+28,len(sums)))
    omit2 = skill(((idx<i)|(idx>=i+28))&((idx<j)|(idx>=j+28)))
    groups = [skill(weekend==v) for v in [0,1]]
    boot = {str(b):bootstrap(gain,b) for b in [28,84]}
    total = skill(slice(None))
    passed = (total>=.01 and len(annual)>=3 and min(annual.values())>0 and
              min(omitted,omit28,omit2)>0 and min(groups)>=-.01 and
              all(x["adjusted"]<=.05 for x in boot.values()))
    return dict(skill=total,years=annual,weekday=groups[0],weekend=groups[1],min_year=omitted,
                min28=omit28,omit_two=omit2,bootstrap=boot,passed=passed)


def check(source,key):
    dates,a = panel(source,key)
    ds = dates[(dates>=FIRST)&(dates<=LAST)]
    assert ds.tolist()==[FIRST+i*DAY for i in range((LAST-FIRST).days+1)]
    pieces,shifts,counts = [],{},{}
    names = ["y","weekend","today","mean7","ema","U","calendar","C","X","HAR","Hplus"]
    for year in range(2024,2027):
        for month in range(1,13,3):
            q = date(year,month,1)
            end = date(year+1,1,1) if month==10 else date(year,month+3,1)
            tr = a[dates<q-DAY]
            te = a[(dates>=q)&(dates<end)&(dates<=LAST)]
            assert len(tr)>=500
            counts[str(q)] = len(tr)
            mean = [tr[tr[:,8]==g,-1].mean() for g in [0,1]]
            columns = [te[:,-1],te[:,8],te[:,0],te[:,1],te[:,9],
                       np.full(len(te),tr[:,-1].mean()),np.take(mean,te[:,8].astype(int))]
            shifts[str(q)] = {}
            for name,cols in [("C",list(range(8))),("X",list(range(9))),
                              ("HAR",[0,1,2]),("Hplus",[0,1,2,8])]:
                pred,k = fit(tr,te,cols)
                columns.append(pred)
                if name in ("X","Hplus"):
                    shifts[str(q)][name] = k
            pieces.append(np.column_stack(columns))
    rows = np.vstack(pieces)
    with Path(".local/review30-"+key+".csv").open("w",encoding="utf8",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(["day"]+names)
        w.writerows([d,*r] for d,r in zip(ds,rows))
    losses = {k:(rows[:,i]-rows[:,0])**2 for i,k in enumerate(names) if i>=2}
    mse = {k:float(v.mean()) for k,v in losses.items()}
    years = np.array([d.year for d in ds])
    tests = {k:compare(losses[k],losses[x],years,rows[:,1]) for k,x in [("C","X"),("HAR","Hplus")]}
    n = int(rows[:,1].sum())
    passed = (all(k["passed"] for k in tests.values()) and
              max(max(x.values()) for x in shifts.values())<0 and
              mse["X"]<min(v for k,v in mse.items() if k not in ("X","Hplus")))
    status = "HISTORICAL_PREDICTIVE" if passed else "REJECTED"
    if min(n,len(ds)-n)<150:
        status = "BLOCKED"
    return dict(freeze=LOCK,status=status,n=len(ds),weekend_n=n,mse=mse,training=counts,
                tests=tests,shifts=shifts,method="Independent Agent, direct ranges, augmented least squares, explicit blocks")


if __name__=="__main__":
    source = load()
    out = {k:check(source,k) for k in ("BTCUSDT","ETHUSDT")}
    Path("r30").mkdir(exist_ok=True)
    Path("r30/independent.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
    for k,r in out.items():
        print(k,r["status"],r["mse"],r["tests"])
