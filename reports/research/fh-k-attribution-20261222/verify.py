"""Public verification of the simulated paths, forecast timing and state swaps. Python 3.10+, NumPy."""
from datetime import date
from pathlib import Path
from io import BytesIO
from hashlib import sha256
from zipfile import ZipFile
import json
import csv
import numpy as np

base=Path(__file__).resolve().parent
def read(name):
    with (base/name).open(encoding="utf-8-sig") as inp:
        return list(csv.DictReader(inp))

def near(x,y):
    np.testing.assert_allclose(x,y,rtol=2e-9,atol=2e-9)

def stats(nav,days):
    span=(date.fromisoformat(days[-1])-date.fromisoformat(days[0])).days
    cagr=np.expm1(np.log(nav[-1]/nav[0])*365.25/span)
    mdd=max(1-nav/np.maximum.accumulate(nav))
    return cagr,mdd,cagr/mdd

def verify():
    hashes=json.loads((base/"manifest.json").read_bytes())["sha256"]
    for k,v in hashes.items():
        assert sha256((base/k).read_bytes()).hexdigest()==v,k
    tests={}
    for prefix in ("","queue/"):
        p=json.loads((base/prefix/"protocol.json").read_bytes()) if prefix else json.loads((base/"protocol.json").read_bytes())
        z=json.loads((base/prefix/"results.json").read_bytes())
        assert z["protocol_sha256"]==hashes[prefix+"protocol.json"]
        assert z["audit_code"]==hashes["code/"+("fh_k_queue_audit_r1.py" if prefix else "fh_k_attribution.py")]
        for k,v in z["artifacts_sha256"].items():
            if not k.endswith(".npz"):
                assert hashes[prefix+k]==v
        tests[prefix]=p,z
    p,z=tests[""]
    original=z["results"]
    assert tests["queue/"][0]["data_visibility"]["diagnostic"]==hashes["pulse.csv"]
    assert tests["queue/"][0]["data_visibility"]["source"]==hashes["results.json"]
    data={}
    with ZipFile(base/"paths.zip") as f:
        for name in f.namelist():
            sub="queue/" if name.startswith("queue/") else ""
            b=f.read(name)
            assert tests[sub][1]["artifacts_sha256"][Path(name).name]==sha256(b).hexdigest()
            with np.load(BytesIO(b)) as npz:
                data[name[:-4]]={k:npz[k] for k in npz.files}
    curves={}
    rows=read("metrics.csv")
    for row in rows:
        cost,mode,k,w=(row[f] for f in ("cost","mode","arm","window"))
        ix=p["variants"]["S117"].index(row["version"])
        arr=data[cost]
        nav=arr[w][:,ix,0] if mode=="normal" else arr[mode+"_"+k]
        assert np.isfinite(nav).all() and nav.min()>0
        near([*stats(nav,arr[w+"_dates"]),nav[-1]],[float(row[f]) for f in ("cagr","drawdown","calmar","ending")])
        if w=="test" and mode=="normal":
            curves[cost,k]=nav
    omitted=0
    for ref in ("parent","flat"):
        for c in ("main","stress"):
            a=original["checks"][ref]["by_cost"][c]
            for name,nav in data[ref+"_"+c+"_omit"].items():
                x=a["omissions"][name]
                near([*stats(nav,data[c]["test_dates"]),nav[-1]/curves[c,ref][-1]-1],
                     [x[k] for k in ("cagr","drawdown","calmar","relative")])
                omitted+=1
    ledger=read("ledger.csv")
    for c,k in set((q["cost"],q["arm"]) for q in ledger):
        sub=[q for q in ledger if q["arm"]==k and q["cost"]==c]
        assert [q["signal"] for q in sub]==list(data[c]["test_dates"][:-1])
        assert [q["day"] for q in sub]==list(data[c]["test_dates"][1:])
        def col(f):
            return np.array([float(q[f]) for q in sub])
        near(np.cumprod(1+col("price")-col("fee")-col("borrow")+col("fund")),curves[c,k][1:])
        if k!="parent":
            L=np.maximum(0,np.minimum(col("position"),col("alternative"))-col("desired"))
            near(col("chosen"),col("desired")+col("fraction")*L)
    events=read("events.csv")
    pulses=read("pulse.csv")
    screens=read("queue/screen.csv")
    features=p["parameters"]["features"]+["down"]
    forecasts=0
    for event in events:
        c,t=event["cost"],event["signal"]
        seq=[q for q in pulses if q["signal"]==t and q["cost"]==c]
        assert len(seq)==6 and seq[0]["date"]==event["enter"] and seq[-1]["date"]==event["exit"]
        near(float(seq[-1]["log_gap_bp"]),float(event["pulse6"]))
        near(sum(float(q[k]) for q in seq for k in ("overnight_bp","intraday_bp","fees_bp","borrow_bp")),float(seq[-1]["nav_gap_bp"]))
        first=next((q["step"] for q in seq if (q["ref"]=="boundary")!=(q["pulse"]=="boundary")),"")
        assert [first]==[q["divergence"] for q in screens if q["signal"]==t and q["cost"]==c]
        if not event["train"]:
            continue
        tr=[q for q in events if q["cost"]==c and q["exit"]<t]
        assert tr[-1]["exit"]==event["last_label"] and len(tr)==int(event["train"])
        for target in ("gross","pulse6"):
            y=np.array([float(q[target]) for q in tr])
            near(y.mean(),float(event[target+"_mean"]))
            for length,model in [(5,"control"),(6,"aug")]:
                cols=features[:length]
                x=np.asarray([[float(q[v]) for v in cols] for q in tr])
                x0=np.asarray([float(event[v]) for v in cols])
                mean=x.mean(0)
                scale=x.std(0)
                scale[scale<1.e-10]=1.
                beta=np.linalg.lstsq(np.vstack(((x-mean)/scale,np.sqrt(len(y)/5)*np.eye(length))),
                                    np.r_[y-y.mean(),np.zeros(length)],rcond=None)[0]
                near(y.mean()+(x0-mean)/scale@beta,float(event[target+"_"+model]))
            forecasts+=1
    for key,sub in original["inference"].items():
        c,w=key.split("/")
        ev=[q for q in events if q["cost"]==c and (w=="pooled" or q["period"]==w)]
        assert all(q["exit"]<=s["enter"] for q,s in zip(ev,ev[1:]))
        x=np.array([[1]+[float(q[v]) for v in features] for q in ev])
        y=np.array([[float(q[v]) for v in ("gross","pulse6")] for q in ev])
        near(np.linalg.pinv(x)[-1]@y,sub["slope"])
        fit=x[:,:-1]@np.linalg.pinv(x[:,:-1])@x[:,-1]
        near(1-np.var(x[:,-1]-fit)/np.var(x[:,-1]),sub["down_r2"])
    swaps=read("queue/transplants.csv")
    for q in swaps:
        x=data["queue/transplants"][q["case"]]
        i=6 if q["horizon"]=="t6" else -1
        a,b,c=1.e4*np.log(x[i,1:]/x[i,0])
        near([a,b,c,(a+b-c)/2,(a-b+c)/2],[float(q[v]) for v in ("pulse","parent_receives","pulse_restored","queue_effect","remainder")])
        fee,t=q["case"].split("_")
        ix=int(next(q["divergence"] for q in screens if q["cost"]==fee and q["signal"]==t))
        near(x[:ix+1,:2],x[:ix+1,2:])
    counts=len(rows),omitted,len(ledger),len(events),len(pulses),forecasts,len(swaps)
    assert counts==(136,52,13000,124,744,94,8),counts
    print("PASS paths/omissions/daily/events/steps/prediction-target pairs/swap horizons",counts)

if __name__=="__main__":
    verify()
