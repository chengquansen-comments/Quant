"""R389 independent verification, local inputs only. Run as for review102.py.
Rebuild Cboe serialization from raw CSV, daily and 09:00 SIP paths via R102 review,
BFGS via R23 review, explicit circular resampling via R70 review.
"""
import csv
from datetime import datetime
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys

import duckdb
import numpy as np
import scipy
from scipy.special import ndtr
from review23 import predict
from review70 import bootstrap
from review102 import build, daily

LOCK = "a9db1313ba4fc8f49a6d3a680a9871f960ef4abd"


def frozen(name):
    b = subprocess.check_output(["git","show",LOCK+":./"+name])
    assert b.replace(b"\r\n", b"\n")==Path(name).read_bytes().replace(b"\r\n", b"\n")
    return b


def cboe(days):
    ref = json.loads(frozen("r21/input.json"))
    series = {}
    for name,check in ref["valid"].items():
        values = {}
        with Path(".local",name+".csv").open(encoding="utf8") as fp:
            rows = csv.reader(fp)
            assert next(rows)[0]=="DATE"
            for row in rows:
                d = datetime.strptime(row[0],"%m/%d/%Y").date().isoformat()
                assert d not in values
                values[d] = float(row[-1])
        assert list(values)==sorted(values)
        panel = np.array([np.nan,np.nan]+[values.get(d,np.nan) for d in days[:-2]])
        ix = np.flatnonzero(np.isfinite(panel))
        assert [days[ix[0]],days[ix[-1]],len(ix)]==check
        assert (panel[ix]>0).all()
        series[name] = panel
    buf = io.StringIO()
    w = csv.writer(buf,lineterminator="\n")
    w.writerow(["day",*series])
    for i,d in enumerate(days):
        w.writerow([d]+[v[i] if np.isfinite(v[i]) else None for v in series.values()])
    assert sha256(buf.getvalue().encode()).hexdigest()==ref["sha256"]
    return series


def replay():
    days, _, _, close = daily()
    quotes = cboe(days)
    t,end,x,y,_ = build()
    columns = dict(Down=[3],B=[0,1,2,3,4],DG=[3,5],BG=[0,1,2,3,4,5])
    starts = [f"{year}-{m:02}-01" for year in range(2023,2027) for m in (1,4,7,10)]
    scored = t>=starts[0]
    pred = {k:np.full(len(t),np.nan) for k in columns}
    for q,stop in zip(starts,starts[1:]+["2027-01-01"]):
        tr = end<q
        use = (t>=q)&(t<stop)
        assert tr.sum()>=500 and end[tr][-1] < q <= t[use][0]
        for k,fields in columns.items():
            pred[k][use] = predict(x[tr][:,fields],y[tr],x[use][:,fields])
    assert scored.sum()==950 and all(np.isfinite(v[scored]).all() for v in pred.values())
    anchor = np.searchsorted(days,t)-1
    assert np.array_equal(days[anchor+5],end)
    valid = scored & np.isfinite(quotes["VXSMH"][anchor]) & np.isfinite(quotes["VXN"][anchor])
    pos = anchor[valid]
    rows = {"day":t[valid],"y":y[valid],**{k:v[valid] for k,v in pred.items()}}
    rows["sector"] = quotes["VXSMH"][pos]*3/100
    rows["tech"] = quotes["VXN"][pos]*3/100
    def sigma(first):
        log_price = np.log(close[first:first+22])
        return np.std(np.diff(log_price),ddof=1)*np.sqrt(252) if len(log_price)==22 else np.nan
    rows["realized"] = np.array([sigma(i-21) for i in pos])
    assert np.allclose(rows["realized"],np.sqrt(252)*x[valid,2],rtol=1e-12)
    probs = {}
    for clock,g in (("close",np.zeros(len(pos))),("morning",x[valid,5])):
        # Reflection principle using the normal CDF, including nonpositive distance.
        distance = np.log((1.15-.05*7/365)/1.00036)-g
        for name in ("sector","tech","realized"):
            s = rows[name]
            assert np.all(np.isfinite(s)&(s>0))
            probs[clock,name] = np.where(distance<=0,1.,2*ndtr(-distance/(s*np.sqrt(5/252))))
        rows[clock+"_p"] = probs[clock,"sector"]
    rows["future"] = np.array([sigma(i) for i in pos])
    with Path(".local/review389.csv").open("w",encoding="utf8",newline="") as fp:
        w = csv.writer(fp,lineterminator="\n")
        w.writerow(rows)
        for row in zip(*rows.values(),strict=True):
            w.writerow([*row[:-1],row[-1] if np.isfinite(row[-1]) else None])
    return rows,probs,pos,days[pos]


def compare(name,a,b,short,dates):
    delta = a-b
    sums = [delta[i:i+short].sum() for i in range(len(a)-short+1)]
    pairs = ((i,j) for j in range(short,len(sums)) for i in range(j-short+1))
    i,j = max(pairs,key=lambda ij:sums[ij[0]]+sums[ij[1]])
    keep = np.ones(len(a),dtype=bool)
    keep[i:i+short] = keep[j:j+short] = False
    out = {}
    for length in (short,84):
        v = bootstrap(delta,length)
        v.update(skill=1-b.sum()/a.sum(),adjusted=min(1.,10*v["p"]),drop=1-b[keep].sum()/a[keep].sum(),
                 drop_width=short,drop_start=[dates[i],dates[j]],n=len(a))
        out[f"{name}_{length}"] = v
    return out


def evaluate():
    for name in ("freeze389.md","design386.md","barrier388.py","review23.py","review70.py","review102.py",
                 "screen.py","signals21.py","freeze295.md","freeze235.md"):
        frozen(name)
    rows,probs,pos,anchors = replay()
    mature = np.isfinite(rows["future"])
    future = rows["future"][mature]
    z = {k:np.log(rows[k][mature])-np.log(future) for k in ("sector","tech","realized")}
    scales = {k:dict(mae=np.abs(v).mean(),mse=np.mean(v*v)) for k,v in z.items()}
    controls = {k:dict(mae_gain=1-scales["sector"]["mae"]/scales[k]["mae"],
                       mse_gain=1-scales["sector"]["mse"]/scales[k]["mse"]) for k in ("tech","realized")}
    tests = compare("scale",z["realized"]**2,z["sector"]**2,42,rows["day"][mature])
    phases = {}
    for j in range(21):
        ix = pos[mature]%21==j
        phases[str(j)] = dict(n=int(ix.sum()),**{k:dict(mae=np.abs(v[ix]).mean(),mse=np.mean(v[ix]**2))
                                                 for k,v in z.items()})
    y = rows["y"]
    risk = {}
    risk_phases = {str(j):dict(n=int((pos%5==j).sum()),events=int(y[pos%5==j].sum())) for j in range(5)}
    def metric(p):
        return dict(brier=np.mean((y-p)**2),bias=y.mean()-p.mean(),estimated=p.mean())
    for model,clock in [("Down","close"),("B","close"),("DG","morning"),("BG","morning")]:
        base = rows[model]
        mix = {k:(base+probs[clock,k])/2 for k in z}
        a,b = (base-y)**2,(mix["sector"]-y)**2
        tests.update(compare(model,a,b,28,rows["day"]))
        risk[model] = dict(base=metric(base),**{k:metric(v) for k,v in mix.items()},
                           absolute_bias_change=abs(metric(mix["sector"])["bias"])-abs(metric(base)["bias"]))
        for j in range(5):
            ix = pos%5==j
            risk_phases[str(j)][model] = 1-b[ix].sum()/a[ix].sum()
    # Every fixed phase falls short of independent path support.
    assert len(pos)<500 and len(set(d[:4] for d in rows["day"]))<3
    assert all(item["n"]<100 and item["events"]<30 for item in risk_phases.values())
    assert all(item["n"]<100 for item in phases.values())
    for item in tests.values():
        item["status"] = "BLOCKED"
    return dict(freeze=LOCK,n=len(y),status="BLOCKED",events=int(y.sum()),first=rows["day"][0],last=rows["day"][-1],
                first_anchor=anchors[0],last_anchor=anchors[-1],mature=len(future),last_mature_anchor=anchors[mature][-1],
                tests=tests,risk=risk,scale=scales,scale_controls=controls,phases_5=risk_phases,phases_21=phases,
                method="Independent Agent. Raw supplied Cboe, SIP and daily paths. BFGS, CDF reflection, "
                       "joint optimal block deletion and direct circular resampling.",
                environment=dict(python=sys.version,executable=sys.executable,numpy=np.__version__,scipy=scipy.__version__,
                    duckdb=duckdb.__version__,OPENBLAS_NUM_THREADS=os.getenv("OPENBLAS_NUM_THREADS")))


if __name__=="__main__":
    result = evaluate()
    Path("r389").mkdir(exist_ok=True)
    Path("r389/independent.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(json.dumps({k:v for k,v in result.items() if k not in ("phases_5","phases_21","tests","environment")}))
    print({k:(v["skill"],v["adjusted"],v["drop"]) for k,v in result["tests"].items()})
