"""Public verification of published simulated paths. Needs Python 3.10+ and NumPy."""
import csv
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import zipfile

import numpy as np

ROOT=Path(__file__).resolve().parent
MAIN="fh-dual-k-r1_20261222"
AUDIT="fh-dual-k-audit-r1_20261222"
CHECKS="fh-dual-k-checks-r1_20261222"


def read_csv(name):
    with (ROOT/name).open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def main():
    record=json.loads((ROOT/"manifest.json").read_bytes())
    for path,h in record["sha256"].items():
        assert sha256((ROOT/path).read_bytes()).hexdigest()==h,path
    metrics=read_csv("metrics.csv")
    assert len(metrics)==484
    k=read_csv("K.csv")
    assert len(k)==9999
    for r in k:
        assert r["up_last_label"]<=r["day"] and r["down_last_label"]<=r["day"]
        picked="up" if int(r["price_direction"])>0 else "down"
        assert float(r["active"])==(float(r[picked]) if int(r["price_direction"]) else 0)
        assert max(abs(float(r["up"])),abs(float(r["down"])))<=4
    checks=0
    with zipfile.ZipFile(ROOT/"evidence.zip") as z:
        def obj(run,name):
            return json.loads(z.read(run+"/"+name+".json"))
        paths={}
        protocol=obj(MAIN,"protocol")
        study=obj(MAIN,"results")
        assert study["protocol_sha256"]==sha256(z.read(MAIN+"/protocol.json")).hexdigest()
        for file in ("K.csv","metrics.csv"):
            assert study["artifacts_sha256"][file]==sha256((ROOT/file).read_bytes()).hexdigest()
        for name in z.namelist():
            if name.startswith(MAIN+"/") and name.endswith(".npz") and not name.endswith("signals.npz"):
                assert study["artifacts_sha256"][Path(name).name]==sha256(z.read(name)).hexdigest()
                book,cost,window=Path(name).stem.rsplit("_",2)
                with np.load(BytesIO(z.read(name))) as f:
                    paths[book,cost,window]=f["data"]
        for row in metrics:
            if row["mode"]!="normal":
                continue
            book,cost,window=(row[p] for p in ("book","cost","window"))
            idx=protocol["variants"][book].index(row["version"])
            nav=paths[book,cost,window][:,idx,0]
            assert (nav>0).all()
            first="2021-10-06" if window=="test" else "2017-01-03" if book.startswith("S") else "2016-12-30"
            years=(date(2026,12,10)-date.fromisoformat(first)).days/365.25
            cagr=(nav[-1]/nav[0])**(1/years)-1.
            mdd=np.max(1.-nav/np.maximum.accumulate(nav))
            np.testing.assert_allclose([nav[-1],cagr,mdd,cagr/mdd],
                [float(row[k]) for k in ("ending","cagr","drawdown","calmar")],rtol=1e-10)
            checks+=1
        assert checks==404
        audit=obj(AUDIT,"results")["results"]
        for book,d in audit["tests"].items():
            for cost,arm in d["by_cost"].items():
                nav=paths[book,cost,"test"]
                gain=np.log(nav[-1,1,0]/nav[-1,0,0])
                attr=arm["attribution"]
                np.testing.assert_allclose(gain,attr["up_contribution"]+attr["down_contribution"],atol=1e-11)
                np.testing.assert_allclose(gain,sum(arm["event_values"].values()),atol=1e-9)
        independent=obj(CHECKS,"results")["results"]
        assert len(independent["accounts"])==24
        assert max(r["max_relative_error"] for r in independent["accounts"])<1e-8
        assert max(r["max_abs_error"] for r in independent["model"].values())<1e-7
    print(f"Verified {len(k)} K rows and label cutoffs, {checks} regular paths, six attribution pairs at two costs.")


if __name__=="__main__":
    main()
