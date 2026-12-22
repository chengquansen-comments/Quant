"""Replay published calculations with NumPy and the Python standard library."""
import csv
import hashlib
import io
import json
from datetime import date
from pathlib import Path
from zipfile import ZipFile
import numpy as np

D=Path(__file__).resolve().parent
def read(name):
    with (D/name).open(encoding="utf-8-sig") as fp:
        return list(csv.DictReader(fp))

def near(x,y):
    np.testing.assert_allclose(x,y,rtol=1e-9,atol=1e-9)

def stats(v,days):
    assert min(v)>0
    years=(date.fromisoformat(days[-1])-date.fromisoformat(days[0])).days/365.25
    cagr=np.expm1(np.log(v[-1]/v[0])/years)
    dd=max(1-v/np.maximum.accumulate(v))
    return cagr,dd,cagr/dd

def root(obs,w):
    reg=w@abs(obs).max(axis=1)
    def value(j):
        r=obs[:,j]
        if reg<1e-14 or w@r<=0:
            return 0.,0.
        lo,hi=0.,1.
        for _ in range(40):
            x=(lo+hi)*.5
            if w@(r/(1+x*r))>reg*x:
                lo=x
            else:
                hi=x
        return w@np.log1p(lo*r)-.5*reg*lo*lo,lo
    a,b=value(0),value(1)
    return a[1] if a[0]>=b[0] else -b[1]

def fits(data,coeff):
    count=0
    for s in ("SOXS","GLD","SLV","RATIO"):
        records=[q for q in coeff if q["symbol"]==s]
        v=data[s+"_features"][258:]
        y=data[s+"_labels"][258:,:,0]
        x=np.array([[float(q[f+str(n)])*np.sqrt(n/21) for n in (5,21,63)
                    for f in ("eff","serial","cluster")] for q in records])
        state=np.column_stack((v,x))
        side=np.array([int(q["side"]) for q in records])
        past={}
        for i,q in enumerate(records):
            if q["latest"]:
                assert q["latest"]<q["day"]
            t=np.arange(max(0,i-762),i-6)
            t=t[side[t]==side[i]]
            if len(t)<30 or not side[i]:
                assert float(q["guard"])==0.
                continue
            active=t[abs(y[t]).max(axis=1)>1e-10]
            idx=[]
            for day in active:
                if not idx or day-idx[-1]>=6:
                    idx.append(day)
            years=len(set(records[j]["day"][:4] for j in idx))
            assert q["latest"]==records[t[-1]+6]["day"]
            assert (len(idx),years)==(int(q["active"]),int(q["years"]))
            if len(idx)<8 or years<2:
                assert float(q["guard"])==0.
                continue
            a=state[t]-state[i]
            weights=np.exp((t+7-i)*np.log(2)/252-.5*np.square(a).sum(1))
            weights/=weights.sum()
            if weights@weights>1/30:
                assert float(q["guard"])==0.
                continue
            delta=root(y[t],weights)
            prev,j=past.get(side[i],(0,-100))
            used=delta if prev*delta>0 and i-j<=6 else delta/2
            near([delta,used],[float(q["proposal"]),float(q["guard"])])
            past[side[i]]=delta,i
            count+=1
    return count

def main():
    hashes=json.loads((D/"manifest.json").read_bytes())["sha256"]
    digest=lambda x:hashlib.sha256(x).hexdigest()
    for k,h in hashes.items():
        assert digest((D/k).read_bytes())==h,k
    data={}
    with ZipFile(D/"paths.zip") as z:
        for prefix,name in (("","fh_k_path"),("probe/","fh_k_path_probe")):
            obj=json.loads((D/prefix/"results.json").read_bytes())
            assert obj["protocol_sha256"]==hashes[prefix+"protocol.json"]
            assert obj["audit_code"]==hashes["code/"+name+".py"]
            for key,h in obj["artifacts_sha256"].items():
                if key.endswith(".npz"):
                    raw=z.read(key)
                    assert digest(raw)==h
                    with np.load(io.BytesIO(raw)) as f:
                        data[key[:-4]]={k:f[k] for k in f.files}
                else:
                    assert hashes[prefix+key]==h
    study=json.loads((D/"results.json").read_bytes())["results"]
    spec=json.loads((D/"protocol.json").read_bytes())
    assert json.loads((D/"probe/protocol.json").read_bytes())["data_visibility"]["parent"]==hashes["results.json"]
    mainrows=read("metrics.csv")
    curves={}
    for q in mainrows:
        b,c,k,w,m=(q[f] for f in ("book","cost","arm","window","mode"))
        ix=spec["variants"][b].index(q["version"])
        a=data[b+"_"+c]
        nav=a[w][:,ix,0] if m=="normal" else a[m+"_"+k]
        near([*stats(nav,a[w+"_dates"]),nav[-1]],[float(q[f]) for f in ("cagr","drawdown","calmar","ending")])
        if w=="test" and m=="normal":
            curves[b,c,k]=nav
    withdrawals=0
    for b,tests in study["tests"].items():
        for ref in ("parent","vol"):
            for c,test in tests[ref]["by_cost"].items():
                for key,path in data[f"{ref}_{b}_{c}_omit"].items():
                    r=test["omissions"][key]
                    near([stats(path,data[b+"_"+c]["test_dates"])[2],path[-1]/curves[b,c,ref][-1]-1],[r["calmar"],r["relative"]])
                    withdrawals+=1
    ledger=read("ledger.csv")
    for b,c,k in set((q["book"],q["cost"],q["arm"]) for q in ledger):
        rows=[q for q in ledger if (q["book"],q["cost"],q["arm"])==(b,c,k)]
        days=data[b+"_"+c]["test_dates"]
        assert [q["signal"] for q in rows]==list(days[:-1]) and [q["day"] for q in rows]==list(days[1:])
        col=lambda f:np.asarray([float(q[f]) for q in rows])
        if b=="S117":
            value=np.cumprod(1+col("price_pnl")-col("fee")-col("borrow")+col("fund"))
        else:
            value=100000+np.cumsum(col("metal")+col("core"))
        near(value,curves[b,c,k][1:])
    bridge=read("bridge.csv")
    for c in ("main","stress"):
        for k in ("guard","parent","vol"):
            group=[v for v in bridge if v["cost"]==c and v["arm"]==k]
            val=[sum(float(q[j]) for j in ("index","reset","residual","intraday_trade","fee","borrow","carry")) for q in group]
            near(val,np.diff(np.log(curves["S117",c,k])))
    coeff=read("coefficients.csv")
    roots=fits(data["training"],coeff)
    table={(q["symbol"],q["day"]):q for q in coeff}
    pairs=read("pairs.csv")
    used=set()
    for q in pairs:
        assert float(q["ratio"])<=1.1
        for k in ("high","low"):
            key=q["symbol"],q[k+"_day"]
            assert key not in used
            used.add(key)
            x=table[key]
            assert (abs(float(x["eff21"]))>=1/np.sqrt(21))==(k=="high")
            near(float(q[k+"_contrast"]),1e4*(np.log1p(float(x["plus6"]))-np.log1p(float(x["minus6"]))))
    probes=read("probe/pulse.csv")
    for x in probes:
        q=table[x["symbol"],x["day"]]
        delta=float(x["delta"])
        near(delta,float(q[x["arm"]]))
        near(1e4*np.log1p(abs(delta)*float(q["plus6" if delta>0 else "minus6"])),float(x["surrogate"]))
        near(float(x["actual"])-float(x["surrogate"]),float(x["difference"]))
    counts=len(mainrows),withdrawals,len(ledger),len(bridge),len(pairs),len(probes)
    assert counts==(222,156,23400,7800,621,10360),counts
    print("PASS paths / omissions / ledger / short bridge / matched / probe",counts,"K roots",roots)

if __name__=="__main__":
    main()
