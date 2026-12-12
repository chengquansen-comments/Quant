"""Reproduce four BTC and three US archive factor checks, without network data."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd

from tools.data_center.factor_hub import read_panel
from tools.factorhub.check_reference import QUERY as BTC

TOL=dict(atol=1e-13, rtol=1e-10, equal_nan=True)
ROOT="data/local/data_center"
US=dict(dataset="us_equity", start="2024-12-01",end="2026-10-20",mode="archive",as_of=BTC["as_of"],
        decision_clock="xnys_close",return_basis="price")

def spec(id, **params):
    return dict(id=id,version="1.0.0",params=params)

def run_query(binary, req, file):
    file.write_text(json.dumps(req),encoding="utf-8")
    return json.loads(subprocess.check_output([binary, "-mode","query","-protocol",str(file)],encoding="utf-8"))

def select(binary, req, file):
    panel=read_panel(ROOT,req)["panel"]
    raw=read_panel(ROOT,req)
    got=run_query(binary,req,file)
    dates=[row["day"] for row in panel["sessions"]]
    assert dates==[p["day"] for p in got["points"]]
    assert got["protocol"]["data_version"]==raw["data_version"]
    assert {s["version"] for s in got["columns"]}=={"1.0.0"}
    return panel,dates,got,np.asarray([p["values"] for p in got["points"]],dtype=float)

def close(panel, asset):
    return pd.Series([r.get("close") for r in panel["bars"][asset]],dtype=float)

def summary(actual, reference):
    reference=np.asarray(reference,dtype=float)
    assert len(actual)==len(reference)
    ok=np.isfinite(reference)
    diff=int(np.count_nonzero(np.isfinite(actual)!=ok))
    error=float(np.max(np.abs(actual[ok]-reference[ok]))) if ok.any() and not diff else None
    passed=bool(np.allclose(actual,reference,**TOL))
    return dict(sessions=len(reference),finite=int(ok.sum()),mask_differences=diff,max_error=error,
                status="pass" if passed and ok.any() else "data_insufficient" if passed else "failed")

def lever(prices):
    out=[]
    prev=None
    nav=None
    for p in prices:
        if np.isnan(p) or p<=0:
            prev=nav=None
            out.append(np.nan)
            continue
        if prev is None:
            nav=1.0
        elif nav is not None:
            value=nav*(1-3*(p/prev-1))
            nav=value if value>0 else None
        out.append(nav if nav is not None else np.nan)
        prev=p
    return out

def main(binary):
    with tempfile.TemporaryDirectory(prefix="fh-val-formulas-") as scratch:
        f=Path(scratch)/"input.json"
        panel,dates,result,actual=select(binary,BTC,f)
        px=close(panel,"BTCUSDT"); logp=np.log(px); r=logp.diff()
        reference=[logp.diff(21),r.rolling(21).std(ddof=1)*np.sqrt(365.25),
                   np.log(px/px.shift().rolling(30).max()),px/px.rolling(63).max()-1]
        btc=[dict(id=item["id"],**summary(actual[:,i],reference[i])) for i,item in enumerate(BTC["factors"])]
        stat=[]
        for row in result["assessments"]:
            i=next(i for i,item in enumerate(BTC["factors"]) if item["id"]==row["id"])
            horizon=row["horizon"]
            joined=pd.DataFrame({"x":reference[i].to_numpy(),"y":(logp.shift(-horizon)-logp).to_numpy()},index=dates).loc[row["fold_start"]:].dropna()
            expected=joined["x"].rank(method="average").corr(joined["y"].rank(method="average"))
            stat.append(dict(id=row["id"],horizon=horizon,n=len(joined),count_match=len(joined)==row["test"]["n"],
                         error=abs(expected-row["test"]["rank_ic"]),pass_value=bool(np.isclose(expected,row["test"]["rank_ic"],atol=TOL["atol"],rtol=TOL["rtol"]))))
        tail=run_query(binary,{**BTC,"evaluation":None,"after":"2026-01-01","data_version":result["protocol"]["data_version"]},f)
        expected=[p for p in result["points"] if p["day"]>"2026-01-01"]
        assert tail["points"]==expected
        added=[]
        cases=[
            ("relation.correlation", dict(assets=["SPY","TLT"],benchmark="TLT",factors=[spec("relation.correlation",window=63)]),"SPY"),
            ("macro.us_curve_10y2y", dict(assets=["SPY"],observation_inputs=["macro:DGS10","macro:DGS2"],
                factors=[spec("macro.us_curve_10y2y")]),"SPY"),
            ("product.leveraged_path",dict(assets=["QQQ"],factors=[spec("product.leveraged_path",leverage=-3)]),"QQQ"),
        ]
        for id,params,asset in cases:
            q={**US,**params}
            try:
                panel,days,got,actual=select(binary,q,f)
            except subprocess.CalledProcessError as e:
                added.append(dict(id=id,status="request_failed",exit=e.returncode))
                continue
            if id.startswith("relation"):
                reference=np.log(close(panel,"SPY")).diff().rolling(63).corr(np.log(close(panel,"TLT")).diff())
            elif id.startswith("macro"):
                ten=panel["observations"]["macro:DGS10"]
                two=panel["observations"]["macro:DGS2"]
                reference=[a["value"]-b["value"] if a.get("value") is not None and b.get("value") is not None
                           and a.get("observation_time")==b.get("observation_time") else np.nan for a,b in zip(ten,two)]
            else:
                reference=lever(close(panel,"QQQ"))
            idx=next(j for j,c in enumerate(got["columns"]) if c["id"]==id and c["asset"]==asset)
            start=max(0,len(days)-252)
            added.append(dict(id=id,first=days[start],last=days[-1],asset=asset,data_version=got["protocol"]["data_version"],
                         **summary(actual[start:,idx],reference[start:])))
        print(json.dumps(dict(btc_version=result["protocol"]["data_version"],btc=btc,holdout=stat,tail_points=len(expected),us=added),
                         ensure_ascii=False,indent=2))
        if any(r["status"]!="pass" for r in btc) or len(stat)!=8 or not all(r["count_match"] and r["pass_value"] for r in stat):
            raise SystemExit(2)
        if any(r["status"]=="failed" for r in added):
            raise SystemExit(3)

if __name__=="__main__":
    main(sys.argv[1])
