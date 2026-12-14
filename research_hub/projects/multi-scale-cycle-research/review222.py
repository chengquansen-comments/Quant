"""R222 independent UTC mark-path and DVOL replay. Run python -B review222.py."""
from datetime import date
from pathlib import Path
from hashlib import sha256
import csv, json, subprocess
import numpy as np
from review202 import inputs,paths,EPOCH
from review30 import DAY,fit,bootstrap

LOCK = "224b7308b5fc3db0a50fae609acb4890a6182d47"
START = date(2021,7,1)
HORIZON = DAY*30


def options():
    for name in ("freeze222.md","design220.md","implied221.py","options61.py","calendar28.py",
                 "review30.py","review202.py","r61/BTC.json","r173/pages.csv","r174/BTCUSDT.json",
                 "snapshot.json","r221/scores_by_loss.csv"):
        frozen = subprocess.check_output(["git","show",LOCK+":./"+name])
        assert frozen.replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    data = {}
    duplicates = 0
    for suffix in ("","1","2","3"):
        doc = json.loads(Path(".local/BTC61"+suffix+".json").read_bytes())
        assert not doc["testnet"] and doc["result"]["continuation"] is None
        for t,o,h,l,c in doc["result"]["data"]:
            assert t%86400000==0 and 0<l<=o<=h and l<=c<=h
            dt = EPOCH+DAY*(t//86400000)
            if dt in data:
                assert data[dt]==(o,h,l,c)
                duplicates += 1
            data[dt] = (o,h,l,c)
    digest = sha256(b"date,open,high,low,close\n")
    for dt,(o,h,l,c) in sorted(data.items()):
        digest.update(f"{dt},{float(o)},{float(h)},{float(l)},{float(c)}\n".encode())
    assert digest.hexdigest()==json.loads(Path("r61/BTC.json").read_bytes())["sha256"]
    assert duplicates==3
    return {d+DAY:(v[3]/100)**2 for d,v in data.items() if START<=d<=date(2026,10,20)}


def sample():
    iv = options()
    spot,marks = inputs()
    _,blocks,audit = paths("BTCUSDT",marks)
    daily = {d:v.sum() for d,v in blocks.items()}
    close = {date.fromisoformat(r["day"]):float(r["close"]) for r in spot["bars"]
             if r["symbol"]=="BTCUSDT" and r["quality"]=="PASS"}
    ds,rows = [],[]
    for d in sorted(iv):
        if d not in close or d-HORIZON not in close:
            continue
        x = np.array([daily.get(d+j*DAY,np.nan) for j in range(-89,31)])
        if not np.isfinite(x).all():
            continue
        assert len(x)==120
        past = x[:90]
        target = 365*x[90:].mean()
        ds.append(d)
        rows.append([np.log(365*past[-30:].mean()),np.log(365*past[-7:].mean()),np.log(365*past.mean()),
                     np.log(close[d]/close[d-HORIZON]),np.log(iv[d]),np.log(target)])
    return np.array(ds),np.array(rows),audit


def replay(ds,a):
    models = dict(S=[0],Splus=[0,4],C=[0,1,2,3],Cplus=[0,1,2,3,4])
    groups = {}
    for i,d in enumerate(ds):
        q = date(d.year,1+3*((d.month-1)//3),1)
        groups.setdefault(q,[]).append(i)
    training = {}
    out = []
    for q,indices in groups.items():
        tr = a[ds<q-HORIZON]
        if len(tr)<500:
            continue
        training[str(q)] = len(tr)
        te = a[indices]
        means = {}
        logs = {}
        for name,cols in models.items():
            pred,_ = fit(tr,np.vstack((tr,te)),cols)
            smear = np.exp(tr[:,-1]-pred[:len(tr)]).mean()
            logs[name] = pred[len(tr):]
            means[name] = np.exp(logs[name])*smear
        for i,j in enumerate(indices):
            lag,iv,target = np.exp(te[i,[0,4,5]])
            row = dict(day=ds[j],target=target,lag=lag,iv=iv,blend=.5*(lag+iv))
            row.update({k:v[i] for k,v in means.items()})
            row.update({"log_"+k:v[i] for k,v in logs.items()})
            row.update(U=np.exp(tr[:,-1]).mean(),log_U=tr[:,-1].mean())
            out.append(row)
    with Path(".local/review222.csv").open("w",encoding="utf8",newline="") as f:
        w = csv.DictWriter(f,fieldnames=list(out[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    return {k:np.array([row[k] for row in out]) for k in out[0]},training


def select(ds,offset):
    take = []
    next_day = ds[0]+offset*DAY
    for i,d in enumerate(ds):
        if d>=next_day:
            take.append(i)
            next_day = d+HORIZON
    return take


def compare(loss,key,ds,phases):
    base,alt = loss[key],loss[key+"plus"]
    gain = base-alt
    def skill(mask):
        return float(gain[mask].sum()/base[mask].sum())
    years = np.array([d.year for d in ds])
    annual = {str(y):skill(years==y) for y in sorted(set(years))}
    min_year = min(skill(years!=y) for y in set(years))
    omit60 = min(skill((ds<=d-60*DAY)|(ds>d)) for d in ds)
    phase_scores = [skill(idx) for idx in phases]
    boot = {}
    for block in (60,90):
        p = bootstrap(gain,block)["p"]
        boot[str(block)] = dict(p=p,adjusted=min(1.,16*p))
    checks = dict(gain=skill(slice(None))>=.01,annual=min(annual.values())>0,min_year=min_year>0,
                  omit60=omit60>0,p60=boot["60"]["adjusted"]<=.05,p90=boot["90"]["adjusted"]<=.05,
                  separated=len(phases[0])>=100,years=len(annual)>=3)
    for m in ("lag","iv","blend","U"):
        checks["vs_"+m] = alt.mean()<loss[m].mean()
    return dict(skill=skill(slice(None)),annual=annual,min_year=min_year,omit60=omit60,
                phase_min=min(phase_scores),phase_max=max(phase_scores),separate_gain=phase_scores[0],
                phases=phase_scores,bootstrap=boot,failed=[k for k,v in checks.items() if not v])


def run():
    dates,data,audit = sample()
    z,train = replay(dates,data)
    ds = z["day"]
    phases = [select(ds,j) for j in range(30)]
    losses = {"log_MSE":{},"QLIKE":{}}
    for key in ("lag","iv","blend","U","S","Splus","C","Cplus"):
        est = z.get("log_"+key,np.log(z[key]))
        losses["log_MSE"][key] = (est-np.log(z["target"]))**2
        ratio = z["target"]/z[key]
        losses["QLIKE"][key] = ratio-np.log(ratio)-1
    tests = {k+"_"+metric:compare(loss,k,ds,phases) for metric,loss in losses.items() for k in ("S","C")}
    with open("r221/scores_by_loss.csv",encoding="utf8") as f:
        for row in csv.DictReader(f):
            if row["asset"]!="BTCUSDT":
                continue
            t = tests[row["model"]+"_"+row["field"]]
            assert len(ds)==int(row["n"]) and len(phases[0])==int(row["separated"])
            for col,field in [("gain","skill"),("min_year","min_year"),("omit60","omit60"),("separate_gain","separate_gain")]:
                assert abs(float(row[col])-t[field])<1e-10
    return dict(status="BLOCKED",n=len(ds),separated=len(phases[0]),freeze=LOCK,first=str(ds[0]),last=str(ds[-1]),
                tests=tests,training=train,phase_counts=[len(z) for z in phases],audit=audit,
                loss={m:{k:float(v.mean()) for k,v in a.items()} for m,a in losses.items()},
                method="Independent Agent, raw BTC DVOL and minute mark paths, augmented least squares, explicit circular blocks")


if __name__=="__main__":
    result = run()
    Path("r222").mkdir(exist_ok=True)
    Path("r222/independent.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(result["n"],result["separated"])
    for k,v in result["tests"].items():
        print(k,v["skill"],v["phase_min"],v["phase_max"],v["bootstrap"],v["failed"])
