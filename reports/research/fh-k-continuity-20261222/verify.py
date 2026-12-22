"""Reconcile paths, queue transfers and common-state local stresses. Needs NumPy."""
import csv
import hashlib
import json
from pathlib import Path
from datetime import date
from zipfile import ZipFile
from io import BytesIO
from math import copysign
import numpy as np

D=Path(__file__).resolve().parent
def read(name):
    with (D/name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def near(x,y):
    np.testing.assert_allclose(x,y,atol=2.e-9,rtol=2.e-9)

def transfer(row,change,k):
    """Independent computation in equity units, without share-price data."""
    def at(key):
        return float(row[key])
    if not int(row["ordinary"]):
        return at("goal"),0.
    b=at("prior")+(4-at("K_used")-change)*at("pnl_ratio") if int(row["held"]) else 0.
    applied=copysign(max(0.,abs(b)-.05),b)
    carry=b-applied
    desired=at("position")+applied
    goal=np.clip(desired,at("lo"),at("hi"))
    d=abs(desired-goal)
    room=min(goal-at("lo"),at("hi")-goal)
    factor={"parent":float(d<=1.e-12),"keep":1.,"guard":max(0.,1-20*d),
            "inside":min(1.,max(0.,20*room))}[k]
    return float(goal),factor*carry

def paired(ledger):
    result=[]
    for q in ledger:
        if q["arm"]!="parent" or not int(q["ordinary"]) or not int(q["held"]):
            continue
        for eps in (.01,.1):
            span=2*eps*abs(float(q["pnl_ratio"]))
            obs=dict(cost=q["cost"],signal=q["signal"],eps=eps,raw_change=span,K=q["K_used"],pnl=q["pnl_ratio"])
            for k in ("parent","guard","keep","inside"):
                u,v=transfer(q,eps,k),transfer(q,-eps,k)
                obs[k]=abs(u[1]-v[1])
                if k!="parent":
                    assert obs[k]<=span+1.e-10
                obs["target_span"]=abs(u[0]-v[0])
                if k=="parent":
                    obs["hard_plus"],obs["hard_minus"]=u[1],v[1]
                elif k=="guard":
                    obs["soft_plus"],obs["soft_minus"]=u[1],v[1]
            result.append(obs)
    return result

def metrics(nav,days):
    assert np.isfinite(nav).all() and min(nav)>0
    rate=(nav[-1]/nav[0])**(365.25/(date.fromisoformat(days[-1])-date.fromisoformat(days[0])).days)-1
    dd=max(1-nav/np.maximum.accumulate(nav))
    return rate,dd,rate/dd

def main():
    hashes=json.loads((D/"manifest.json").read_bytes())["sha256"]
    digest=lambda b:hashlib.sha256(b).hexdigest()
    for k,v in hashes.items():
        assert digest((D/k).read_bytes())==v,k
    p=json.loads((D/"protocol.json").read_bytes())
    source=json.loads((D/"results.json").read_bytes())
    assert source["audit_code"]==hashes["code/fh_k_continuity.py"] and source["protocol_sha256"]==hashes["protocol.json"]
    book=source["results"]
    store={}
    with ZipFile(D/"paths.zip") as z:
        for key,h in source["artifacts_sha256"].items():
            if not key.endswith(".npz"):
                assert hashes[key]==h
                continue
            payload=z.read(key)
            assert digest(payload)==h
            with np.load(BytesIO(payload)) as npz:
                store[key[:-4]]={i:npz[i] for i in npz.files}
    curves={}
    mainrows=read("metrics.csv")
    for q in mainrows:
        c,w,k,m=(q[i] for i in ("cost","window","arm","mode"))
        j=p["variants"]["S117"].index(q["version"])
        nav=store[c][w][:,j,0] if m=="normal" else store[c][m+"_"+k]
        near([*metrics(nav,store[c][w+"_dates"]),nav[-1]],[float(q[a]) for a in ("cagr","drawdown","calmar","ending")])
        if w=="test" and m=="normal":
            curves[c,k]=nav
    omissions=0
    for c in ("main","stress"):
        for key,nav in store[c+"_omit"].items():
            info=book["tests"]["by_cost"][c]["omissions"][key]
            near([metrics(nav,store[c]["test_dates"])[2],nav[-1]/curves[c,"parent"][-1]-1],[info["calmar"],info["relative"]])
            omissions+=1
    ledger=read("ledger.csv")
    lookup={(q["cost"],q["arm"],q["signal"]):q for q in ledger}
    assert len(lookup)==len(ledger)
    for c,k in set(t[:2] for t in lookup):
        seq=[lookup[c,k,day] for day in store[c]["test_dates"][:-1]]
        def col(key):
            return np.array([float(v[key]) for v in seq])
        assert [v["execution"] for v in seq]==list(store[c]["test_dates"][1:])
        near(np.cumprod(1+col("price_pnl")-col("fee")-col("borrow")+col("fund")),curves[c,k][1:])
        near([transfer(q,0,k) for q in seq],np.column_stack((col("goal"),col("pending"))))
    local=read("local_K.csv")
    recalculated=[]
    for q in local:
        k=q["arm"]
        state=lookup[q["cost"],k,q["signal"]]
        eps=float(q["size"])
        recalculated.append(np.abs(np.subtract(transfer(state,eps,k),transfer(state,-eps,k))))
    near(recalculated,[[float(q["goal_span"]),float(q["queue_span"])] for q in local])
    extra=read("same_state.csv")
    control=paired(ledger)
    assert len(control)==len(extra)
    for q,t in zip(control,extra,strict=True):
        assert q["signal"]==t["signal"] and q["cost"]==t["cost"]
        assert all(abs(float(q[k])-float(t[k]))<1.e-12 for k in q if k not in ("cost","signal"))
    contrasts=read("single_K.csv")
    for group,values in book["sensitivity"]["summary"].items():
        c,e,k=group.split("/")
        sel=[q for q in contrasts if (q["cost"],q["size"],q["arm"])==(c,e,k)]
        for param,ref in values["matched"].items():
            series=np.abs([float(x[param]) for x in sel])
            near([series.mean(),np.percentile(series,95),series.max()],[ref[t] for t in ("avg","p95","worst")])
    pulses=read("old_pulses.csv")
    assert all(len({(q["cost"],q["signal"]) for q in pulses if q["arm"]==k})==124 for k in p["parameters"]["sensitivity"])
    counts=(len(mainrows),omissions,len(ledger),len(local),len(extra),len(contrasts),len(pulses))
    assert counts[:4]==(128,26,10400,20800) and counts[5:]==(416,496)
    print("PASS full/omitted/ledger/local/common-state/contrasts/prior-opportunities",counts)
if __name__=="__main__":
    main()
