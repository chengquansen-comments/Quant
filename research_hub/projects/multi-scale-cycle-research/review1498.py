"""ECB-BLS-BLEND 1.0. Paired audit of the independently reconstructed R1497 forecasts."""
import csv
import math
from statistics import fmean

import numpy as np

from review1497 import ROOT, bootstrap, predict, quarter, sources, write


REFS = ("simple_mix","hold","forecast","median","U","zero","adjusted","S","C","Sx","Cx")


def read():
    with (ROOT/"r1497/independent_inputs.csv").open(encoding="utf8") as f:
        source = [{k: (v if k=="period" else int(v)) for k,v in row.items()} for row in csv.DictReader(f)]
    with (ROOT/"r1497/independent.csv").open(encoding="utf8") as f:
        records = list(csv.DictReader(f))
    assert len(source) == 95 and len(records) == 65
    rows = []
    for row, archived in zip(predict(source),records,strict=True):
        for key, value in row.items():
            if key in ("origin","mature","last"):
                assert value == archived[key]
            else:
                assert math.isclose(value, float(archived[key]), rel_tol=0, abs_tol=1e-10)
        assert row["last"] < row["origin"] < row["mature"] <= "2026Q3"
        row["simple_mix"] = (row["hold"] + row["forecast"])/2
        assert row["blend"] == (row["hold"]+row["adjusted"])/2
        rows.append(row)
    return rows


def tests(rows):
    registry, _ = sources()
    reliable = {r["period"] for r in registry.values() if r["wrong_quarter"]=="False" and r["day_one"]=="False"}
    exact = np.array([row["origin"] in reliable for row in rows])
    print("Explicit origin publication dates", int(exact.sum()))
    dates = np.array([quarter(r["origin"]) for r in rows])
    assert np.all(np.diff(dates)==1)
    periods = dates//4
    target_years = (dates+1)//4
    candidate = np.abs([r["y"] - r["blend"] for r in rows])
    print("Blend MSE and MAE",float(np.mean(candidate**2)), float(np.mean(candidate)))
    for ref in REFS:
        base=np.abs([r["y"] - r[ref] for r in rows])
        delta = base**2 - candidate**2
        def gain(mask):
            return float(delta[mask].sum()/np.sum(base[mask]**2))
        # Exclude two distinct, non-touching [origin, maturity] windows.
        _,a,b = max((delta[i]+delta[j], i,j) for j in range(len(rows)) for i in range(j)
                    if dates[i]+1 < dates[j])
        idx = np.arange(len(rows))
        by_block = min(gain((idx < i) | (idx >= i+4)) for i in range(len(rows)-3))
        print(ref, dict(mse=gain(slice(None)), mae=float(1-candidate.mean()/base.mean()),
                        later=gain(periods>=2015), ex=gain((target_years<2020)|(periods>2021)),
                        two=gain((idx!=a)&(idx!=b)), four=by_block, explicit=gain(exact)))
        for length in (4,8):
            yield dict(ref=ref,block=length,n=len(rows),p=bootstrap(delta,length))


if __name__ == "__main__":
    checks=list(tests(read()))
    print("Checks",len(checks),"passed",sum(r["p"]*108<=.05 for r in checks))
    print("Failed",[(r["ref"],r["block"],r["p"]) for r in checks if r["p"]*108>.05])
    write("r1498","independent_tests.csv",checks)
