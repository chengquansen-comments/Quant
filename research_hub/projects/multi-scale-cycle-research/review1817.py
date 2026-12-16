"""US-BEIGE-GROWTH 1.1. Independent timing audit using frozen sentence signs and raw IP vintages."""
import csv
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import date
from io import BytesIO
from itertools import product
from pathlib import Path
from statistics import fmean

import numpy as np
import openpyxl

ROOT=Path(__file__).resolve().parent
FILES={
    "r1807/sources.csv":"91ac5fc8b95904804bbbaed4066d8701493fe622f0eb18878baacbb0fc25d7df",
    "r1807/sentences.csv.gz":"a1f17d17dcc9904b586e5cf15de6df9b1a5397e0b375520d7ff9358095347be9",
    "r1073/states.csv":"249b10f000e7b8f0341dadc865d7ace25cadd7b34807444fb50773d020ce637a",
}
PAIRS=(("Sx","S"),("Cx","C_model"),("Cx","U"),("Cx","carry"),("Cx","zero"),("Cx","Sx"))


def month(text):
    y,m=map(int,text.replace(":","-").split("-"))
    assert 1<=m<=12
    return 12*y+m-1


def first(t):
    return date(t//12, t%12+1, 1)


def entries(filename):
    b=(ROOT/filename).read_bytes()
    if not filename.endswith(".gz"):
        b=b.replace(b"\r\n",b"\n")
    if hashlib.sha256(b).hexdigest()!=FILES[filename]:
        raise ValueError(filename)
    if filename.endswith(".gz"):
        b=gzip.decompress(b)
    return csv.DictReader(b.decode("utf-8-sig").splitlines())


def reports():
    dates={r["code"]:date.fromisoformat(r["day"]) for r in entries("r1807/sources.csv")}
    assert len(dates)==len(set(dates.values()))
    signs={"all":defaultdict(list),"national":defaultdict(list)}
    for r in entries("r1807/sentences.csv.gz"):
        if r["axis"]!="activity" or r["expect"]!="0" or r["status"]!="matched":
            continue
        code, sign = r["code"],int(r["sign"])
        assert code in dates and sign in (-1,0,1)
        signs["all"][code].append(sign)
        if r["section"]=="national":
            signs["national"][code].append(sign)
    return dates,signs


def clocks():
    history={k:{} for k in "IPMC"}
    valid=set()
    for r in entries("r1073/states.csv"):
        if r["credit"]!="2":
            continue
        t, axis = date.fromisoformat(r["day"]),r["axis"]
        assert t not in history[axis]
        if axis=="I" and r["valid"]=="True":
            valid.add(month(r["unit"]))
        # Keep invalid rows to prevent the last-valid-date search from bridging a release gap.
        history[axis][t] = ((float(r["value"]),int(r["phase"])) if
                            r["valid"]=="True" and r["initialized"]=="True" else None)
    return history,valid


def levels():
    ip=json.loads((ROOT/"r485/inputs.json").read_bytes())["ipt"]
    data=(ROOT/".local/spf426"/ip["source"]).read_bytes()
    if hashlib.sha256(data).hexdigest()!=ip["sha256"]:
        raise ValueError(ip["source"])
    book=openpyxl.load_workbook(BytesIO(data),read_only=True,data_only=True)
    try:
        header,*rows=book["ipt"].values
    finally:
        book.close()
    index={}
    for i,row in enumerate(rows,month("1919-01")):
        assert month(row[0])==i
        index[i]=row
    panel={}
    for col,v in enumerate(range(month(ip["start"]),month(ip["last"])+1),1):
        assert header[col]==f"IPT{v//12%100:02d}M{v%12+1}"
        panel[v]={s:index[s][col] for s in range(v-4,v) if isinstance(index[s][col],(float,int)) and index[s][col]>0}
    return panel


def build(dates,signs,history,valid,panel,kind,mode):
    width=3 if kind=="ending" else 1
    for code,origin in sorted(dates.items(),key=lambda x:x[1]):
        t=origin.year*12+origin.month-1
        u=t+1
        if not signs[mode][code] or t not in valid or u not in valid:
            continue
        latest={}
        for key,history_axis in history.items():
            if key in ("I","P"):
                latest[key]=max((d for d in history_axis if d<first(t)), default=None)
            else:
                latest[key]=max((d for d in history_axis if d<=origin), default=None)
        if not all(history[k].get(d) is not None for k,d in latest.items()):
            continue
        values={k:history[k][d] for k,d in latest.items()}
        assert latest["I"] < first(t) and latest["P"] < first(t)
        assert latest["M"] <= origin and latest["C"] <= origin
        vintage=panel[t+2]
        if u not in vintage or u-width not in vintage:
            continue
        truth=100*math.log(vintage[u]/vintage[u-width])
        signal=fmean(signs[mode][code])
        x=[*values["I"], (origin-latest["I"]).days, values["P"][0], *values["M"],
           values["C"][0], (origin-latest["C"]).days,signal]
        yield dict(origin=origin,mature=first(t+3),truth=truth,carry=values["I"][0]*width/3,
                   signal=signal,x=x)


def forecast(data,kind,mode):
    y=np.array([r["truth"] for r in data])
    x=np.array([r["x"] for r in data])
    maturity=np.array([r["mature"] for r in data])
    assert x.shape[1]==9 and np.isfinite(x).all() and np.isfinite(y).all()
    designs=dict(S=[0,1,2],C_model=list(range(8)),Sx=[0,1,2,8],Cx=list(range(9)))
    for i,r in enumerate(data):
        eligible=maturity<r["origin"]
        n=int(eligible.sum())
        if n<36:
            continue
        assert max(maturity[eligible]) < r["origin"] < r["mature"]
        result=dict(kind=kind,mode=mode,origin=r["origin"],mature=r["mature"],n_train=n,
                    signal=r["signal"],truth=r["truth"],carry=r["carry"],zero=0.,U=float(y[eligible].mean()))
        for key,cols in designs.items():
            fit=x[eligible][:,cols]
            avg=fit.mean(axis=0)
            sd=fit.std(axis=0)
            sd[sd<1e-12]=1
            matrix=np.vstack([(fit-avg)/sd,2*np.eye(len(cols))])
            rhs=np.r_[y[eligible]-result["U"],np.zeros(len(cols))]
            beta=np.linalg.lstsq(matrix,rhs,rcond=None)[0]
            result[key]=float(result["U"]+(x[i,cols]-avg)/sd @ beta)
        yield result


def bootstrap(delta,years,length):
    keys=np.unique(years)
    counts=np.array([np.count_nonzero(years==k) for k in keys])
    totals=np.array([math.fsum(delta[years==k]) for k in keys])
    n=len(keys)
    rng=np.random.default_rng(20261216)
    exceed=0
    for offset in range(0,99999,5000):
        size=min(5000,99999-offset)
        draws=rng.integers(n,size=(size,math.ceil(n/length)))
        idx=((draws[:,:,None]+np.arange(length))%n).reshape(size,-1)[:,:n]
        means=totals[idx].sum(axis=1)/counts[idx].sum(axis=1)
        exceed+=int(np.count_nonzero(means>=2*delta.mean()))
    return (1+exceed)/100000


def tests(rows,kind,mode):
    yrs=np.array([r["origin"].year for r in rows])
    unique=[]
    for r in rows:
        if not unique or unique[-1]["mature"]<r["origin"]:
            unique.append(r)
    print(kind,mode,len(rows),rows[0]["origin"],rows[-1]["origin"],"years, disjoint, signs",
          len(set(yrs)),len(unique),Counter(int(np.sign(r["signal"])) for r in rows))
    for model,ref in PAIRS:
        a,b=(np.abs([r["truth"]-r[k] for r in rows]) for k in (model,ref))
        print(model,ref,"MSE MAE",round(1-(a@a)/(b@b),7),round(1-a.sum()/b.sum(),7))
        for block in (1,2):
            yield dict(kind=kind,mode=mode,model=model,ref=ref,block=block,n=len(rows),
                       p=bootstrap(b*b-a*a,yrs,block))


def save(filename,rows):
    folder=ROOT/"r1817"
    folder.mkdir(exist_ok=True)
    with (folder/filename).open("w",encoding="utf8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    raw=(*reports(),*clocks(),levels())
    output,checks=[],[]
    for kind,mode in product(("ending","future"),("all","national")):
        data=list(build(*raw,kind,mode))
        rows=list(forecast(data,kind,mode))
        output.extend(rows)
        checks.extend(tests(rows,kind,mode))
    save("independent.csv",output)
    save("independent_tests.csv",checks)
    print("Total, tests, adjusted passes",len(output),len(checks),sum(t["p"]*144<=.05 for t in checks))
    print("Minimum p",min(checks,key=lambda t:t["p"]))
