"""EA-CREDIT-GAP 1.1. Independent same-month first-release audit from frozen upstream ledgers."""
import csv
import hashlib
import math
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from statistics import fmean

import numpy as np


ROOT = Path(__file__).resolve().parent
DAY = timedelta(days=1)
HASHES = {
    "r1689/panel.csv":"d2338060e0d83855d82f1fb3611ed34cb5400d05170236b192516c432f83d21f",
    "r1764/combined.csv":"2791402357736ebeab7dd0cc5bc8f374857caa946e514aa76330e1dc61e3dd5a",
    "r1756/prices.csv":"3d76563c98e78ac876399854d48ade33a55fc5e95a47b4820da1e317f9f08ee9",
    "r1217/map.csv":"7fae30a1393e5b711c13a3f20af637d7fee11be37be3d8e626fa27acbe6c7277",
    "r1500/policy.csv":"7bef09bbceaf18cb52a5cb70a2555547fef46f07401c4c27359f0ee5cfcbbd0c",
    "r1517/calendar.csv":"33d78c3f1071620ba3233c27fbda7fc74438edd42d63280226332e2a76e09d32",
    "r1499/information.csv":"0327d312b95c48ec919cf113df5ca71050c4e26f8575149b98f8aa96424842c4",
    "r1652/production.csv":"ed3365bcae8bd64f86af07fe3bd910622638c6170c7f4d2e86176c6a901356eb",
    "r1637/earlier.csv":"1d9098956213127a5fb09e1d12113a120f79631341c3a316caff57e81b888433",
    "r1631/published.csv":"67ad4733c4aa40cdf93977bd900949a9cb87d33e465aa0701d31e27297d568af",
}
PAIRS = (("Sx","S"),("Cx","C")) + tuple(("Cx",k) for k in ("U","zero","carry","avg","end","mix","Sx"))


def read(path):
    raw = (ROOT/path).read_bytes().replace(b"\r\n",b"\n")
    if hashlib.sha256(raw).hexdigest()!=HASHES[path]:
        raise ValueError(path)
    return csv.DictReader(raw.decode("utf-8-sig").splitlines())


def month(ym):
    yr,m = map(int,ym.split("-"))
    return yr*12+m-1


def stamp(t):
    return f"{t//12:04d}-{t%12+1:02d}"


def begin(t):
    return date(t//12,t%12+1,1)


def latest(series,asof):
    return series[max(d for d in series if d<=asof)]


def sources():
    growth = {month(r["period"]):(date.fromisoformat(r["day"]),float(r["current"]),float(r["prior"]))
              for r in read("r1689/panel.csv") if r["axis"]=="HH"}
    assert sorted(growth)==list(range(month("2016-06"),month("2026-10")+1))
    short = {month(r["period"]):(date.fromisoformat(r["day"]),round(100*float(r["short"])))
             for r in read("r1764/combined.csv")}
    costs = {}
    for row in read("r1756/prices.csv"):
        if row["axis"] in ("home","firm"):
            t=month(row["period"])
            assert date.fromisoformat(row["day"]) == short[t][0]
            costs.setdefault(t,{})[row["axis"]] = float(row["rate"])
    effective = {date.fromisoformat(r["effective"]):100*float(r["level"]) for r in read("r1217/map.csv")}
    announcements = {date.fromisoformat(r["decision"]):(float(r["net"]),int(r["episode"]))
                     for r in read("r1500/policy.csv")}
    opinions = {r["period"]:(float(r["supplyB3"]),float(r["demandB3"])) for r in read("r1499/information.csv")}
    credit = {date.fromisoformat(r["decision"]):opinions[r["period"]] for r in read("r1517/calendar.csv") if r["decision"]}
    industrial = {date.fromisoformat(r["day"]):float(r["rate"]) for r in read("r1652/production.csv")}
    prices = {}
    for earlier, path in ((True,"r1637/earlier.csv"),(False,"r1631/published.csv")):
        for row in read(path):
            if row["release"]=="FIN" and (row["period"]<="2017-07")==earlier:
                day=date.fromisoformat(row["day"])
                assert day not in prices
                prices[day]=float(row["value"])
    daily = {}
    for t in sorted(growth):
        days = [begin(t)+i*DAY for i in range((begin(t+1)-begin(t)).days)]
        rates = [latest(effective,d) for d in days]
        daily[t] = fmean(rates), rates[-1]
    return growth,short,costs,daily,announcements,credit,prices,industrial


def panel(growth,short,costs,daily,actions,credit,prices,industrial,delay):
    for t in range(month("2016-07"),month("2026-10")+1):
        day,current,prior = growth[t]
        origin = day + delay*DAY
        mature,rate = short[t]
        if not short[t-1][0] <= origin < mature:
            continue
        assert growth[t-1][0] < origin and begin(t+1) <= day
        news = round(current-prior,5)
        old = short[t-1][1]
        carry = old-short[t-2][1]
        avg = daily[t][0]-daily[t-1][0]
        end = daily[t][1]-daily[t-1][1]
        spread = costs[t-1]["firm"] - costs[t-1]["home"]
        movement = 100*math.fsum(net for d,(net,_) in actions.items() if origin-93*DAY < d <= origin)
        features = [old, carry, avg, end, growth[t-1][1], spread, movement, *latest(credit,origin),
                    latest(prices,origin),latest(industrial,origin),news]
        yield dict(period=stamp(t),origin=origin,mature=mature,news=news,truth=rate-old,carry=carry,
                   avg=avg,end=end,mix=(carry+avg)/2,x=features,episode=latest(actions,origin)[1])


def predict(cases,delay):
    x = np.array([r["x"] for r in cases])
    y = np.array([r["truth"] for r in cases])
    mature = np.array([r["mature"] for r in cases])
    assert x.shape[1]==12 and np.isfinite(x).all()
    designs = dict(S=list(range(5)),C=list(range(11)),Sx=[*range(5),11],Cx=list(range(12)))
    for i,row in enumerate(cases):
        eligible = mature < row["origin"]
        n = int(eligible.sum())
        if n<24:
            continue
        assert max(mature[eligible])<row["origin"]<row["mature"]
        out = dict(period=row["period"],delay=delay,origin=row["origin"],mature=row["mature"],n_train=n,
                   news=row["news"],truth=row["truth"],zero=0.,U=float(y[eligible].mean()))
        out.update((k,row[k]) for k in ("carry","avg","end","mix"))
        for key,cols in designs.items():
            sample=x[eligible][:,cols]
            mu=sample.mean(axis=0)
            sd=sample.std(axis=0)
            sd[sd<1e-12]=1
            a=np.vstack([(sample-mu)/sd,2*np.eye(len(cols))])
            b=np.r_[y[eligible]-out["U"],np.zeros(len(cols))]
            beta=np.linalg.lstsq(a,b,rcond=None)[0]
            out[key]=float(out["U"] + (x[i,cols]-mu)/sd @ beta)
        yield out


def bootstrap(delta,years,length):
    keys=np.unique(years)
    totals=np.array([math.fsum(delta[years==yr]) for yr in keys])
    counts=np.array([np.count_nonzero(years==yr) for yr in keys])
    n=len(keys)
    rng=np.random.default_rng(20261216)
    exceed=0
    for start in range(0,99999,5000):
        batch=min(5000,99999-start)
        draw=rng.integers(n,size=(batch,math.ceil(n/length)))
        idx=((draw[:,:,None]+np.arange(length))%n).reshape(batch,-1)[:,:n]
        means=totals[idx].sum(axis=1)/counts[idx].sum(axis=1)
        exceed+=int(np.count_nonzero(means>=2*delta.mean()))
    return (exceed+1)/100000


def tests(rows,cases,delay):
    years=np.array([r["mature"].year for r in rows])
    episodes={r["period"]:r["episode"] for r in cases}
    phase=np.array([episodes[r["period"]] for r in rows])
    separated=[]
    for i,r in enumerate(rows):
        if not separated or rows[separated[-1]]["mature"] < r["origin"]:
            separated.append(i)
    print("delay, eligible, scores, separated, years",delay,len(cases),len(rows),len(separated),len(set(years)))
    print("episodes, signs",Counter(phase.tolist()),Counter(int(np.sign(r["news"])) for r in rows))
    for model,ref in PAIRS:
        a,b=(np.abs([r["truth"]-r[k] for r in rows]) for k in (model,ref))
        delta=b*b-a*a
        def gain(mask):
            return float(delta[mask].sum()/np.sum(b[mask]**2))
        omitted={key:gain(phase!=key) for key in set(phase.tolist())}
        print(model,ref,"MSE MAE",round(gain(slice(None)),6),round(1-a.sum()/b.sum(),6),
              "worst phase omitted",min(omitted.items(),key=lambda x:x[1]))
        for block in (1,2):
            yield dict(delay=delay,model=model,ref=ref,block=block,n=len(rows),p=bootstrap(delta,years,block))


def save(name,rows):
    folder=ROOT/"r1784"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w",encoding="utf8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    raw=sources()
    output,checks=[],[]
    for delay in (0,1):
        cases=list(panel(*raw,delay))
        rows=list(predict(cases,delay))
        output.extend(rows)
        checks.extend(tests(rows,cases,delay))
    print("Forecasts, tests, passes",len(output),len(checks),sum(r["p"]*144<=.05 for r in checks))
    print("Min p",min(checks,key=lambda r:r["p"]))
    save("independent.csv",output)
    save("independent_tests.csv",checks)
