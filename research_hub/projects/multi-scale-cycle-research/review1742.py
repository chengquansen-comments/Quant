"""EA-YIELD-CLOCK 1.1. Independent historical pricing-clock verification."""
import csv
import hashlib
import json
import math
from bisect import bisect_left, bisect_right
from datetime import date, timedelta
from itertools import product
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parent
DAY = timedelta(days=1)
ASOF = date(2026,12,16)
SOURCES = {
    "P":("r1672/information.csv","cbb24d552124a0456a869447075a08ceec3873c0f40786d53694cbbec330cb41"),
    "Q":("r1701/inputs.csv","fd8d7ef0426fa30507531890e8c1526da9cb0af663dcdeeb2d42c934f53931ea"),
}
BASE = ("im","iq","py","pq","pending","provisional","rate","net","bank","demand")
MONEY = ("old_M1","old_M3","restated_M1","restated_M3")
PAIRS = (("Sx","S"), ("Cx","C"), ("Cx","hold"), ("Cx","U"), ("Cx","Sx"))


def inputs(source):
    name, expected = SOURCES[source]
    raw = (ROOT / name).read_bytes().replace(b"\r\n",b"\n")
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError(name)
    state = BASE if source == "P" else BASE+MONEY
    extra = ("news",) if source == "P" else ("current_change_M1","current_change_M3")
    result = {}
    for r in csv.DictReader(raw.decode("utf-8-sig").splitlines()):
        if r["source"]!=source or r["delay"]!="0" or r["origin"]>"2025-10-31":
            continue
        when = date.fromisoformat(r["origin"])
        assert when not in result and all(r[k]<=r["origin"] for k in ("I","P","M","C"))
        result[when] = [float(r[k]) for k in state],[float(r[k]) for k in extra]
    return result


def prices():
    index = json.loads((ROOT/"r1735/sources.json").read_bytes())
    curves = {}
    for prefix, rating in (("A","A"),("B","C")):
        for term in (1,2,5,10):
            code = f"B.U2.EUR.4F.G_N_{rating}.SV_C_YM.SR_{term}Y"
            raw = (ROOT/".local/curve1735"/(code+".csv")).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=index[code]["sha256"]:
                raise ValueError(code)
            values = {}
            for row in csv.DictReader(raw.decode("utf-8-sig").splitlines()):
                when = date.fromisoformat(row["TIME_PERIOD"])
                assert row["KEY"]=="YC."+code and row["OBS_STATUS"]=="A" and when not in values
                values[when] = 100 * float(row["OBS_VALUE"])
            curves[prefix+str(term)] = values
    dates = sorted(curves["A2"])
    assert all(sorted(v)==dates for v in curves.values())
    px = {k: np.array([v[t] for t in dates]) for k,v in curves.items()}
    assert all(np.isfinite(levels).all() for levels in px.values())
    print("Quote series, dates per series, first, final",len(px),len(dates),dates[0],dates[-1])
    return dates,px


def windows(dates,px,events,curve,wait,delay):
    series = px["A2"] if curve=="short" else px["B10"] - px["A10"]
    def risk(begin,end):
        moves = np.diff(series[begin:end+1])
        return .5*math.log(float(np.mean(moves**2)))
    for t,(macro,news) in sorted(events.items()):
        control = bisect_right(dates,t-wait*DAY)-1
        i = bisect_right(dates,t) + delay
        j = i+126
        if j>=len(dates) or control<63:
            continue
        mature = dates[j] + 7*DAY
        if mature >= ASOF:
            continue
        assert dates[control]<=t-wait*DAY<dates[control+1]
        assert dates[i-delay-1]<=t<dates[i-delay]
        x = [series[control]]
        for length in (21,5,63):
            x.extend((series[control]-series[control-length],risk(control-length,control)))
        x.extend([px["A1"][control],px["A5"][control]-px["A1"][control],px["B2"][control]-px["A2"][control]])
        x.extend(macro)
        x.extend(news)
        yield dict(publication=t, control=dates[control], origin=dates[i], end=dates[j], mature=mature,
                   truth=risk(i,j), hold=x[2], features=x)


def predict(rows,source,curve,wait,delay):
    y = np.array([r["truth"] for r in rows])
    x = np.array([r["features"] for r in rows])
    n_control = 20 if source=="P" else 24
    assert x.shape[1]==n_control+(1 if source=="P" else 2)
    assert np.isfinite(x).all() and np.isfinite(y).all()
    extra = list(range(n_control,x.shape[1]))
    models = dict(S=[0,1,2], C=list(range(n_control)), Sx=[0,1,2,*extra], Cx=list(range(x.shape[1])))
    maturity = np.array([r["mature"] for r in rows])
    for i,r in enumerate(rows):
        train = maturity < r["publication"]
        n = int(train.sum())
        if n<36:
            continue
        assert max(maturity[train])<r["publication"]<r["origin"]<r["end"]<r["mature"]
        rec = dict(source=source,curve=curve,wait=wait,delay=delay)
        rec.update({k:r[k] for k in ("publication","control","origin","end","mature")})
        rec.update(n_train=n,truth=r["truth"],U=float(y[train].mean()),hold=r["hold"])
        for model,cols in models.items():
            data = x[train][:,cols]
            center,sd = data.mean(axis=0),data.std(axis=0)
            sd[sd<1e-12] = 1
            a = np.vstack([(data-center)/sd,2*np.eye(len(cols))])
            b = np.r_[y[train]-rec["U"],np.zeros(len(cols))]
            beta = np.linalg.lstsq(a,b,rcond=None)[0]
            rec[model] = float(rec["U"] + (x[i,cols]-center)/sd @ beta)
        yield rec


def bootstrap(delta,years,length):
    unique = np.unique(years)
    counts = np.array([np.count_nonzero(years==yr) for yr in unique])
    totals = np.array([math.fsum(delta[years==yr]) for yr in unique])
    rng = np.random.default_rng(20261216)
    n = len(unique)
    exceed = 0
    for first in range(0,99999,5000):
        batch = min(5000,99999-first)
        starts = rng.integers(n,size=(batch,math.ceil(n/length)))
        idx = ((starts[:,:,None]+np.arange(length))%n).reshape(batch,-1)[:,:n]
        means = totals[idx].sum(axis=1)/counts[idx].sum(axis=1)
        exceed += int(np.count_nonzero(means >= 2*delta.mean()))
    return (1+exceed)/100000


def tests(rows,source,curve,wait,delay):
    years = np.array([r["publication"].year for r in rows])
    kept = []
    for i,r in enumerate(rows):
        if not kept or rows[kept[-1]]["mature"]<r["publication"]:
            kept.append(i)
    print(source,curve,wait,delay,len(rows),len(set(years)),len(kept),rows[0]["publication"],rows[-1]["publication"])
    for model,ref in PAIRS:
        a,b = (np.abs([r["truth"]-r[k] for r in rows]) for k in (model,ref))
        print(model,ref,"MSE MAE separated MSE", *[round(float(n),6) for n in
              (1-(a@a)/(b@b),1-a.sum()/b.sum(),1-np.sum(a[kept]**2)/np.sum(b[kept]**2))])
        for length in (1,2):
            yield dict(source=source,curve=curve,wait=wait,delay=delay,model=model,ref=ref,block=length,
                       n=len(rows),p=bootstrap(b**2-a**2,years,length))


def save(name,rows):
    folder = ROOT/"r1742"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w",encoding="utf8",newline="") as stream:
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    dates,px = prices()
    output,checks = [],[]
    for (source,curve),wait,delay in product((("P","short"),("Q","gap")),(3,7),(0,1)):
        panel = list(windows(dates,px,inputs(source),curve,wait,delay))
        rows = list(predict(panel,source,curve,wait,delay))
        output.extend(rows)
        checks.extend(tests(rows,source,curve,wait,delay))
    assert len(checks) == 80
    save("independent.csv",output)
    save("independent_tests.csv",checks)
    print("Rows, tests, passes",len(output),len(checks),sum(t["p"]*8800<=.05 for t in checks))
    print("Minimum p",min(checks,key=lambda t:t["p"]))
