"""EA-BANK-PRICES 1.2. Independent audit with separate effective and announced rate calendars."""
import csv
import hashlib
import math
from bisect import bisect_right
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parent
HASHES = {
    "r1755/first.csv":"15a0b807b392accde7df459eb86f9c672f10d13170c2aeaf7bf36b3ad8e77f28",
    "r1750/rates.csv":"9b205aa75509a1aea8ed71822028227eb5021b1674b92243b762c10a7ca8d9ea",
    "r1217/map.csv":"7fae30a1393e5b711c13a3f20af637d7fee11be37be3d8e626fa27acbe6c7277",
    "r1500/policy.csv":"7bef09bbceaf18cb52a5cb70a2555547fef46f07401c4c27359f0ee5cfcbbd0c",
    "r1517/calendar.csv":"33d78c3f1071620ba3233c27fbda7fc74438edd42d63280226332e2a76e09d32",
    "r1499/information.csv":"0327d312b95c48ec919cf113df5ca71050c4e26f8575149b98f8aa96424842c4",
}
TARGETS = ("firm","home")
PAIRS = (("Sx","S"),("Cx","C"),("Cx","zero"),("Cx","pending"),
         ("pending","zero"),("pending","U"),("pending","carry"))


def read(name):
    data = (ROOT/name).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest()!=HASHES[name]:
        raise ValueError(name)
    return csv.DictReader(data.decode("utf-8-sig").splitlines())


def month(ym):
    year,m = map(int,ym.split("-"))
    assert 1<=m<=12
    return year*12 + m-1


def stamp(t):
    return f"{t//12:04d}-{t%12+1:02d}"


def month_end(t):
    return date((t+1)//12,(t+1)%12+1,1)-timedelta(days=1)


def price_series():
    levels, days = {}, {}
    for row in read("r1755/first.csv"):
        t = month(row["period"])
        assert t not in days
        days[t] = date.fromisoformat(row["day"])
        levels[t] = {k: round(100*float(row[k]),4) for k in TARGETS}
    for row in read("r1750/rates.csv"):
        axis = row["axis"]
        if axis not in TARGETS:
            continue
        t = month(row["period"])
        d = date.fromisoformat(row["day"])
        assert days.setdefault(t,d)==d
        assert axis not in levels.setdefault(t,{})
        levels[t][axis] = round(100*float(row["rate"]),4)
    assert sorted(days) == list(range(month("2013-07"),month("2026-10")+1))
    assert all(set(p)==set(TARGETS) for p in levels.values())
    assert all(days[t-1]<days[t] for t in sorted(days)[1:])
    return levels, days


def sources():
    effective = {date.fromisoformat(r["effective"]):100*float(r["level"]) for r in read("r1217/map.csv")}
    announced = {date.fromisoformat(r["decision"]):(100*float(r["rate"]),int(r["episode"]))
                 for r in read("r1500/policy.csv")}
    values = {r["period"]:[float(r["supplyB3"]),float(r["demandB3"])] for r in read("r1499/information.csv")}
    banks = {date.fromisoformat(r["decision"]):values[r["period"]] for r in read("r1517/calendar.csv") if r["decision"]}
    return *price_series(),effective,announced,banks


def cases(levels,days,effective,announced,banks,target):
    path, news, surveys = map(sorted,(effective,announced,banks))
    other = "home" if target=="firm" else "firm"
    for t,d in sorted(days.items()):
        if t-1 not in levels or d>date(2026,9,10) or date(2014,1,1)<=d<=date(2014,4,30):
            continue
        u = d.year*12 + d.month
        if u not in days:
            continue
        end = month_end(t)
        assert days[t-1] < d < days[u] and end < d < month_end(u)
        rate = effective[path[bisect_right(path,end)-1]]
        old = effective[path[bisect_right(path,end-timedelta(days=93))-1]]
        decision = news[bisect_right(news,d)-1]
        forward, episode = announced[decision]
        pending = forward-rate
        net = rate-old
        survey = surveys[bisect_right(surveys,d)-1]
        assert survey<=d and decision<=d
        current = levels[t][target]
        change = current-levels[t-1][target]
        x = [current, change, rate, levels[t][other], levels[t][other]-levels[t-1][other],
             net,*banks[survey], pending]
        yield dict(period=stamp(t),day=d,month=stamp(u),mature=days[u],truth=levels[u][target]-current,
                   carry=change,pending=pending,episode=episode,decision=decision,x=x)


def predict(data,target):
    maturity = np.array([r["mature"] for r in data])
    x = np.array([r["x"] for r in data])
    y = np.array([r["truth"] for r in data])
    assert np.isfinite(x).all() and x.shape[1]==9
    models = dict(S=[0,1,2],C=list(range(8)),Sx=[0,1,2,8],Cx=list(range(9)))
    for i,r in enumerate(data):
        train = maturity < r["day"]
        n = int(train.sum())
        if n<36:
            continue
        assert max(maturity[train]) < r["day"] < r["mature"]
        out = dict(target=target,period=r["period"],day=r["day"],month=r["month"],mature=r["mature"],n_train=n,
                   truth=r["truth"],pending=r["pending"],zero=0.,U=float(y[train].mean()),carry=r["carry"])
        for model,cols in models.items():
            values = x[train][:,cols]
            mu, sd = values.mean(axis=0), values.std(axis=0)
            sd[sd < 1e-12] = 1.
            matrix = np.vstack([(values-mu)/sd, 2*np.eye(len(cols))])
            labels = np.r_[y[train]-out["U"], np.zeros(len(cols))]
            coef = np.linalg.lstsq(matrix,labels,rcond=None)[0]
            out[model] = float(out["U"] + (x[i,cols]-mu)/sd @ coef)
        yield out


def bootstrap(delta, years, length):
    keys = np.unique(years)
    sums = np.array([math.fsum(delta[years==k]) for k in keys])
    counts = np.array([np.count_nonzero(years==k) for k in keys])
    rng = np.random.default_rng(20261216)
    n = len(keys)
    exceed = 0
    for start in range(0,99999,5000):
        batch = min(5000,99999-start)
        draws = rng.integers(n, size=(batch,math.ceil(n/length)))
        idx = ((draws[:,:,None]+np.arange(length))%n).reshape(batch,-1)[:,:n]
        means = sums[idx].sum(axis=1)/counts[idx].sum(axis=1)
        exceed += int(np.count_nonzero(means>=2*delta.mean()))
    return (1+exceed)/100000


def assess(data, rows, target):
    by_day = {r["day"]:r for r in data}
    years = np.array([r["mature"].year for r in rows])
    phases = np.array([by_day[r["day"]]["episode"] for r in rows])
    separate = []
    for i,r in enumerate(rows):
        if not separate or rows[separate[-1]]["mature"] < r["day"]:
            separate.append(i)
    print(target,len(data),len(rows),rows[0]["day"],rows[-1]["day"],"unique labels",
          len(set(r["month"] for r in rows)),"years",len(set(years)),"disjoint",len(separate))
    for selected in (rows, [rows[i] for i in separate]):
        print("pending by sign and policy episode", Counter((int(np.sign(r["pending"])),by_day[r["day"]]["episode"])
              for r in selected),"unique decisions with gap",len({by_day[r["day"]]["decision"] for r in selected if r["pending"]}))
    for model,ref in PAIRS:
        a,b = (np.abs([r[k]-r["truth"] for r in rows]) for k in (model,ref))
        delta = b**2-a**2
        def gain(mask):
            return float(delta[mask].sum() / np.sum(b[mask]**2))
        print(model,ref,"MSE MAE separate least_after_episode_omission",
              gain(slice(None)),1-a.sum()/b.sum(),gain(separate),min(gain(phases!=k) for k in set(phases)))
        for block in (1,2):
            yield dict(target=target,model=model,ref=ref,block=block,n=len(rows),p=bootstrap(delta,years,block))


def save(name, rows):
    folder = ROOT/"r1762"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w",encoding="utf8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    feeds=sources()
    output,checks=[],[]
    for target in TARGETS:
        data=list(cases(*feeds,target))
        rows=list(predict(data,target))
        output.extend(rows)
        checks.extend(assess(data,rows,target))
    print("Totals",len(output),len(checks),"adjusted successes",sum(r["p"]*112<=.05 for r in checks))
    print("Minimum p",min(checks,key=lambda r:r["p"]))
    save("independent.csv",output)
    save("independent_tests.csv",checks)
