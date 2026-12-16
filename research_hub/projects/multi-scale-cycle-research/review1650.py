"""EURO-HICP-FX 1.1 independent clock audit of flash-to-fixing risks."""
import csv
import hashlib
import json
import math
from bisect import bisect_left, bisect_right
from datetime import date, timedelta
from io import BytesIO, TextIOWrapper
from itertools import product
from pathlib import Path
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parent
DAY = timedelta(days=1)
CUTOFF = date(2026,9,10)
PAIRS = (("Sx","S"), ("Cx","C"), ("Cx","hold"), ("Cx","U"))
HASHES = {
    "r1642/independent.csv": "2b2c2b608a5314427ba632275acd38a6b069b8870c38b78b40626f64c68c5cda",
    "r1517/calendar.csv": "33d78c3f1071620ba3233c27fbda7fc74438edd42d63280226332e2a76e09d32",
    "r1499/information.csv": "0327d312b95c48ec919cf113df5ca71050c4e26f8575149b98f8aa96424842c4",
    "r1500/policy.csv": "7bef09bbceaf18cb52a5cb70a2555547fef46f07401c4c27359f0ee5cfcbbd0c",
    "r1541/targets.csv": "86836866c94bb29d9ca6230120e4a8a23bca600493a27e8ae950709c3a10316e",
    "r1637/earlier.csv": "1d9098956213127a5fb09e1d12113a120f79631341c3a316caff57e81b888433",
}


def entries(filename):
    raw = (ROOT/filename).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest()!=HASHES[filename]:
        raise ValueError(filename)
    return csv.DictReader(raw.decode("utf-8-sig").splitlines())


def month(ym):
    year, m = map(int,ym.split("-"))
    return 12*year + m-1


def calendar():
    current = {month(row["period"]): row for row in entries("r1642/independent.csv")}
    levels = {t: float(row["full"]) for t,row in current.items()}
    checked = 0
    for row in entries("r1637/earlier.csv"):
        t = month(row["period"])
        kind = {"FLS":"flash","FIN":"full"}[row["release"]]
        if t in current:
            assert current[t][kind+"_day"] == row["day"] and float(current[t][kind]) == float(row["value"])
            checked += 1
        if kind == "full":
            levels[t] = float(row["value"])
    assert len(levels)==238 and checked==244
    loans = {r["period"]:[float(r["supplyB3"]),float(r["demandB3"])] for r in entries("r1499/information.csv")}
    banking = {date.fromisoformat(r["decision"]):loans[r["period"]] for r in entries("r1517/calendar.csv") if r["decision"]}
    actions = {date.fromisoformat(r["decision"]):(float(r["rate"]),float(r["net"])) for r in entries("r1500/policy.csv")}
    spf = {date.fromisoformat(r["origin"]):float(r["value"]) for r in entries("r1541/targets.csv")
           if r["axis"]=="RGDP" and r["h"]=="1" and r["origin"]}
    for t,row in sorted(current.items()):
        d = date.fromisoformat(row["flash_day"])
        if d>CUTOFF or t-1 not in current or row["period"] in ("2011-01","2026-01","2026-02"):
            continue
        full = date.fromisoformat(row["full_day"])
        assert date.fromisoformat(current[t-1]["full_day"]) < d < full
        previous = levels[t-1]
        prior3 = round(previous-levels[t-4],3)
        signal = round(float(row["flash"])-previous,3)
        warning, phase = int(row["warning"]), int(row["prior"])
        assert warning == int(prior3*phase<0)
        bank_date = max(k for k in banking if k<=d)
        policy_date = max(k for k in actions if k<=d)
        last_spf = max(k for k in spf if k<=d)
        net93 = math.fsum(net for k,(_,net) in actions.items() if d-93*DAY<k<=d)
        more = [prior3,warning,phase,actions[policy_date][0],net93,*banking[bank_date],spf[last_spf]]
        yield row["period"], d, full, previous, signal, more


def exchange():
    metadata = json.loads((ROOT/"r1215/inputs.json").read_bytes())
    raw = (ROOT/".local/eurofx1215.zip").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=metadata["sha256"]:
        raise ValueError("Unexpected reference-price archive")
    prices = {}
    with ZipFile(BytesIO(raw)) as archive:
        with TextIOWrapper(archive.open("eurofxref-hist.csv"),encoding="utf-8-sig",newline="") as stream:
            for row in csv.DictReader(stream):
                d = date.fromisoformat(row["Date"])
                px = float(row["USD"])
                assert d not in prices and px > 0 and math.isfinite(px)
                prices[d] = 100*math.log(px)
    days = sorted(prices)
    assert len(days)==metadata["days"] and str(days[-1])==metadata["end"]
    return days, np.array([prices[d] for d in days])


def windows(announcements,days,prices,h,delay,age):
    def risk(a,b):
        return .5 * math.log(float(np.mean(np.diff(prices[a:b+1])**2)))
    for period,flash,full,previous,signal,more in announcements:
        i = bisect_right(days,flash)
        a = i + delay
        b = a + h if h else bisect_left(days,full)-1
        if b>=len(days) or b-a < 5:
            continue
        c = i if age==0 else bisect_left(days,days[i]-3*DAY)-1
        assert c>=63 and c<=a and days[i-1]<=flash<days[i]
        if age==3:
            assert days[c]<days[i]-3*DAY<=days[c+1]
        mature = days[b]+3*DAY
        if not h:
            assert days[b]<full<=days[b+1]
            mature = max(mature,full+DAY)
        hold = risk(c-21,c)
        x = [prices[c]-prices[c-21],hold,previous,
             prices[c]-prices[c-5],risk(c-5,c),prices[c]-prices[c-63],risk(c-63,c),*more,signal]
        yield dict(period=period,origin=days[a],end=days[b],mature=mature,truth=risk(a,b),hold=hold,x=x)


def forecast(cases,h,delay,age):
    y = np.array([r["truth"] for r in cases])
    x = np.array([r["x"] for r in cases])
    dates = np.array([r["mature"] for r in cases])
    assert x.shape[1]==16 and np.isfinite(x).all() and np.isfinite(y).all()
    designs = dict(S=[0,1,2], C=list(range(15)), Sx=[0,1,2,15], Cx=list(range(16)))
    for i,r in enumerate(cases):
        keep = dates < r["origin"]
        n = int(keep.sum())
        if n<48:
            continue
        assert max(dates[keep])<r["origin"]<r["end"]<r["mature"]
        result = dict(period=r["period"],h=h,delay=delay,age=age,origin=r["origin"],end=r["end"],
                      mature=r["mature"],last=max(dates[keep]),n_train=n,truth=r["truth"],
                      U=float(y[keep].mean()),hold=r["hold"])
        for model,cols in designs.items():
            train=x[keep][:,cols]
            mu,sd=train.mean(axis=0),train.std(axis=0)
            sd[sd<1e-12]=1
            a=np.vstack([(train-mu)/sd,2*np.eye(len(cols))])
            b=np.r_[y[keep]-result["U"],np.zeros(len(cols))]
            beta=np.linalg.lstsq(a,b,rcond=None)[0]
            result[model]=float(result["U"]+(x[i,cols]-mu)/sd@beta)
        yield result


def bootstrap(delta,years,length):
    unique=np.unique(years)
    count=np.array([np.count_nonzero(years==year) for year in unique])
    sums=np.array([math.fsum(delta[years==year]) for year in unique])
    rng=np.random.default_rng(20261216)
    n=len(unique)
    exceed=0
    for start in range(0,99999,5000):
        batch=min(5000,99999-start)
        draws=rng.integers(n,size=(batch,math.ceil(n/length)))
        idx=((draws[:,:,None]+np.arange(length))%n).reshape(batch,-1)[:,:n]
        means=sums[idx].sum(axis=1)/count[idx].sum(axis=1)
        exceed+=int(np.count_nonzero(means>=2*delta.mean()))
    return (1+exceed)/100000


def tests(rows,h,delay,age):
    years = np.array([r["origin"].year for r in rows])
    print(h,delay,age,len(rows),len(set(years)),rows[0]["period"],rows[-1]["period"])
    for model,ref in PAIRS:
        a,b=(np.abs([r[key]-r["truth"] for r in rows]) for key in (model,ref))
        print(model,ref,"MSE and MAE gains",round(1-np.sum(a*a)/np.sum(b*b),6),round(1-a.sum()/b.sum(),6))
        for length in (1,2):
            p=bootstrap(b*b-a*a,years,length)
            yield dict(h=h,delay=delay,age=age,model=model,ref=ref,block=length,n=len(rows),p=p)


def save(name,rows):
    folder=ROOT/"r1650"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w",encoding="utf8",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    feeds=(list(calendar()),*exchange())
    output,checks=[],[]
    for config in product((5,0),(0,1),(0,3)):
        data=list(windows(*feeds,*config))
        rows=list(forecast(data,*config))
        output.extend(rows)
        checks.extend(tests(rows,*config))
    assert len(checks)==64
    print("Total forecasts, tests, passes",len(output),len(checks),sum(r["p"]*2304<=.05 for r in checks))
    print("Minimum p",min(checks,key=lambda r:r["p"]))
    save("independent.csv",output)
    save("independent_tests.csv",checks)
