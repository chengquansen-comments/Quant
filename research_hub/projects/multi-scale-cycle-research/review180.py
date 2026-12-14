"""Independent first-session hazard review. Run as for review23.py.
Use the reviewer's raw SIP reader, BFGS solver and circular sampler only.
"""
import csv
from datetime import date
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess

import duckdb
import numpy as np
from review23 import predict
from review70 import checked, bootstrap
from review102 import DATA, premarket

LOCK = "3e620667228c521c2e25f4e528199a8801958417"
SPLIT = "2023-01-01"


def frozen(path):
    raw = subprocess.check_output(["git","show",LOCK+":./"+path])
    assert raw.replace(b"\r\n", b"\n") == Path(path).read_bytes().replace(b"\r\n", b"\n")
    return raw


def daily():
    meta = json.loads(frozen("snapshot.json"))
    manifest = json.loads(checked(DATA/"normalized/manifest.json", meta["manifest_sha256"]))
    db = duckdb.connect(config={"threads": 3})
    db.read_parquet([str(DATA / name) for name in manifest["files"]["bars"]]).create_view("bars")
    rows = db.execute("""SELECT DISTINCT session,open,high,close,low FROM bars
        WHERE source='alpaca' AND symbol='SOXS' AND interval='1d'
        AND adjustment='split' AND market='us_equity' AND quality='PASS'
        ORDER BY session""").fetchall()
    db.close()
    for ref, header, fields in [("r29","day,open,high,close",(0,1,2,3)),
                                ("r100","day,high,low,close",(0,2,4,3))]:
        text = io.StringIO()
        w = csv.writer(text, lineterminator="\n")
        w.writerow(header.split(","))
        w.writerows([r[i] for i in fields] for r in rows)
        assert sha256(text.getvalue().encode()).hexdigest() == json.loads(frozen(ref+"/input.json"))["sha256"]
    days = np.array([r[0] for r in rows])
    assert list(days) == sorted(set(days)) and days[-1] == "2026-10-21"
    return days, *(np.array([r[i] for r in rows]) for i in (1,2,3,4))


def panel():
    days, opens, high, close, low = daily()
    pre = premarket(days)
    dates = list(map(date.fromisoformat, days))
    ret = np.diff(-np.log(close), prepend=np.nan)
    ew = ret[1]**2
    ids, x, labels, at_open = [], [], [], []
    for prev in range(1, len(days)-5):
        ew = .94*ew+.06*ret[prev]**2
        i = prev+1
        if prev < 62 or days[i] not in pre:
            continue
        price = close[prev]
        x.append([np.log(close[i-22]/price), np.log(min(close[i-63:i])/price),
                  ret[i-21:i].std(ddof=1), np.linalg.norm(np.minimum(ret[i-30:i],0))/np.sqrt(30),
                  np.sqrt(ew), np.log(pre[days[i]]/price), np.log(high[prev]/low[prev])])
        ids.append(i)
        carry = 0.
        hit = 0
        for k in range(i, i+5):
            carry += close[k-1]*.05*(dates[k]-dates[k-1]).days/365
            if k == i:
                at_open.append(opens[k]*1.00036+carry >= price*1.15)
            if high[k]*1.00036+carry >= price*1.15:
                hit = k-i+1
                break
        labels.append(hit)
    ids = np.array(ids)
    assert np.all(np.array(labels)[at_open] == 1)
    return days[ids], days[ids+4], ids, np.array(x), np.array(labels), np.array(at_open)


def hazard(train, hits, test):
    # Expand only in training. Keep raw g unchanged on first session, zero it in the interaction thereafter.
    durations = np.where(hits==0,5,hits)
    features, targets = [], []
    for j in range(1,6):
        live = durations >= j
        base = train[live]
        dummy = np.zeros((len(base),5))
        dummy[:,j-1] = 1.
        features.append(np.column_stack((base, dummy, base[:,-1]*(j==1))))
        targets.extend((hits[live]==j).astype(float))
    dummy = np.zeros((len(test),5))
    dummy[:,0] = 1.
    a = np.vstack(features)
    assert len(targets) == durations.sum() and sum(targets) == np.count_nonzero(hits)
    return predict(a, np.array(targets), np.column_stack((test,dummy,test[:,-1])))


def replay():
    t, end, ids, x, first, opening = panel()
    y = (first==1).astype(float)
    history = {r["q"]:r for r in csv.DictReader(frozen("r178/training.csv").decode().splitlines())}
    starts = [f"{yr}-{m:02}-01" for yr in range(2017,2027) for m in (1,4,7,10)]
    pred = {k:np.full(len(t),np.nan) for k in ("Sdirect","Shazard","Cdirect","Chazard",
                                               "Spava","Cpava","Srange","Crange","U","gap")}
    sizes = {}
    for q, stop in zip(starts, starts[1:]+["2027-01-01"]):
        tr = end < q
        use = (t>=q) & (t<stop) & ((t>=SPLIT) | (end<SPLIT))
        if tr.sum() < 500:
            continue
        assert end[tr][-1] < q <= t[use][0]
        hits = first[tr]
        sizes[q] = dict(n=int(tr.sum()), at_risk=[int(((hits==0)|(hits>=j)).sum()) for j in range(1,6)],
                        hits=[int((hits==j).sum()) for j in range(1,6)])
        if q<SPLIT:
            ref = history[q[:4]+"Q"+str(1+(int(q[5:7])-1)//3)]
            assert int(ref["n"]) == tr.sum() and int(ref["test"]) == use.sum() and ref["end"] == end[tr][-1]
            for key in ("hits","at_risk"):
                assert [int(ref[key+str(j)]) for j in range(1,6)] == sizes[q][key]
        pred["U"][use] = y[tr].mean()
        pred["gap"][use] = predict(x[tr,5:6], y[tr], x[use,5:6])
        for label, fields in (("S",[3,5]),("C",list(range(6)))):
            a, b = x[tr][:,fields], x[use][:,fields]
            pred[label+"hazard"][use] = hazard(a,hits,b)
            cumulative = np.column_stack([predict(a, ((hits>0)&(hits<=j)).astype(float), b) for j in range(1,6)])
            pred[label+"direct"][use] = cumulative[:,0]
            # Exact first coordinate of equal-weight isotonic regression: smallest prefix mean.
            pred[label+"pava"][use] = np.min(np.cumsum(cumulative,axis=1)/np.arange(1,6),axis=1)
            pred[label+"range"][use] = predict(x[tr][:,fields+[6]],y[tr],x[use][:,fields+[6]])
    prior = (end<SPLIT)&np.isfinite(pred["U"])
    test = t>=SPLIT
    assert prior.sum()==743 and test.sum()==950 and t[test][0]=="2023-01-03" and t[test][-1]=="2026-10-15"
    assert all(np.isfinite(z[test]).all() for z in pred.values())
    diff = []
    for ref in csv.DictReader(frozen("r179/curves.csv").decode().splitlines()):
        name = "U" if ref["method"]=="U" else ref["base"]+ref["method"]
        diff.append(abs(np.mean((pred[name][prior]-y[prior])**2)-float(ref["d1"])))
    assert max(diff)<1e-9
    with Path(".local/review180.csv").open("w",encoding="utf8",newline="") as fp:
        w = csv.writer(fp,lineterminator="\n")
        cols = ["Sdirect","Shazard","Cdirect","Chazard"]
        w.writerow(["day","y",*cols])
        w.writerows(zip(t[test],y[test],*(pred[k][test] for k in cols),strict=True))
    loss = {k:np.square(v[test]-y[test]) for k,v in pred.items()}
    return t[test],ids[test],y[test],opening[test],loss,sizes,int(y[prior].sum()),max(diff)


def compare(label, t, opening, loss):
    a, b = loss[label+"direct"], loss[label+"hazard"]
    def gain(mask):
        return 1-b[mask].sum()/a[mask].sum()
    skill = gain(slice(None))
    delta = a-b
    years = np.array([d[:4] for d in t])
    annual = {yr:gain(years==yr) for yr in sorted(set(years))}
    omit = {yr:gain(years!=yr) for yr in annual}
    sums = [delta[i:i+28].sum() for i in range(len(t)-27)]
    pairs = ((i,j) for j in range(28,len(sums)) for i in range(j-27))
    i,j = max(pairs,key=lambda ij:sums[ij[0]]+sums[ij[1]])
    keep = np.ones(len(t),dtype=bool)
    keep[i:i+28] = keep[j:j+28] = False
    boot = {str(k):bootstrap(delta,k) for k in (28,84)}
    for entry in boot.values():
        entry["adjusted"] = min(1.,20*entry["p"])
    gates = dict(skill=skill>=.01, annual=sum(v>0 for v in annual.values())>=3,
                 omit_year=min(omit.values())>0, omit2=gain(keep)>0)
    gates.update({k:b.mean()<loss[k].mean() for k in (label+"pava",label+"range","U","gap")})
    gates.update({"p"+k:v["adjusted"]<=.05 for k,v in boot.items()})
    return dict(skill=skill, annual=annual, omit_year=omit, omit2=gain(keep), starts=[t[i],t[j]], bootstrap=boot,
                open_hit_skill=gain(opening), without_open_skill=gain(~opening),
                failed=[k for k,v in gates.items() if not v])


def audit():
    for path in ("freeze180.md","design178.md","hazard179.py","morning101.py","screen.py",
                 "validate30.py","conditional23.py","review23.py","review70.py","review102.py"):
        frozen(path)
    t, ids, y, opening, loss, sizes, early, diff = replay()
    hits = ids[y==1]
    groups = np.split(hits, np.flatnonzero(np.diff(hits)>5)+1)
    tests = {label:compare(label,t,opening,loss) for label in ("S","C")}
    failed = [k+"."+s for k,v in tests.items() for s in v["failed"]]
    blocked = early<30 or len(hits)<30 or len(groups)<20
    status = "BLOCKED" if blocked else ("REJECTED" if failed else "HISTORICAL_PREDICTIVE")
    result = dict(status=status, freeze=LOCK, n=len(t), events=len(hits), clusters=len(groups),
                  cluster_sizes=[len(g) for g in groups], first=t[0], last=t[-1], discovery_events=early,
                  method="Independent Agent. SIP and daily paths, grouped at-risk rows, BFGS, prefix-mean "
                         "isotonic first coordinate, exhaustive pair deletion and direct resampling.",
                  tests=tests, failed=failed, brier={k:v.mean() for k,v in loss.items()},
                  opening_hits=int(opening.sum()), without_open_hits={k:v[~opening].mean() for k,v in loss.items()},
                  on_open_hits={k:v[opening].mean() for k,v in loss.items()}, training=sizes,
                  max_r179_first_day_brier_difference=diff)
    Path("r180").mkdir(exist_ok=True)
    Path("r180/independent.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(json.dumps({k:v for k,v in result.items() if k!="training"}))


if __name__=="__main__":
    audit()
