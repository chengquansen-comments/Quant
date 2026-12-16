"""EA-PIPELINE 1.1. Independent calendar alignment and price change audit."""
import csv
import hashlib
import json
import math
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import date, timedelta
from io import BytesIO, TextIOWrapper
from itertools import product
from pathlib import Path
from zipfile import ZipFile

import numpy as np


ROOT=Path(__file__).resolve().parent
HASHES={
    "r1785/ppi.csv":"1716d3add37355d1d122490eb70058d84cfab6df23b2a144b99f90ef2a407d8e",
    "r1637/earlier.csv":"1d9098956213127a5fb09e1d12113a120f79631341c3a316caff57e81b888433",
    "r1631/published.csv":"67ad4733c4aa40cdf93977bd900949a9cb87d33e465aa0701d31e27297d568af",
    "r1652/production.csv":"ed3365bcae8bd64f86af07fe3bd910622638c6170c7f4d2e86176c6a901356eb",
    "r1696/long.csv":"7c6e9eef639f4e28de880671efd51223eec33f95cfad1269798ea1adc3a32575",
    "r1500/policy.csv":"7bef09bbceaf18cb52a5cb70a2555547fef46f07401c4c27359f0ee5cfcbbd0c",
    "r1499/information.csv":"0327d312b95c48ec919cf113df5ca71050c4e26f8575149b98f8aa96424842c4",
    "r1517/calendar.csv":"33d78c3f1071620ba3233c27fbda7fc74438edd42d63280226332e2a76e09d32",
    "r1611/states.csv":"bc5b76e0d2b28b02b4fe2896b457d6c29e8e3d81d5f0ce9fb7c6bbb82dc63d97",
}
PAIRS=(("Sx","S"),("Cx","C"),("Cx","zero"),("Cx","U"),("Cx","inverse"),("Cx","Sx"),("Sx","zero"))
DAY=timedelta(days=1)


def records(name):
    raw=(ROOT/name).read_bytes().replace(b"\r\n",b"\n")
    if hashlib.sha256(raw).hexdigest()!=HASHES[name]:
        raise ValueError(name)
    return csv.DictReader(raw.decode("utf-8-sig").splitlines())


def month(ym):
    y,m=map(int,ym.split("-"))
    return 12*y+m-1


def label(t):
    return f"{t//12:04d}-{t%12+1:02d}"


def energy_history():
    metadata=json.loads((ROOT/"r1215/inputs.json").read_bytes())
    raw=(ROOT/".local/eurofx1215.zip").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=metadata["sha256"]:
        raise ValueError("EUR/USD hash mismatch")
    fx={}
    with ZipFile(BytesIO(raw)) as book:
        with TextIOWrapper(book.open("eurofxref-hist.csv"),encoding="utf-8-sig") as stream:
            for r in csv.DictReader(stream):
                day=date.fromisoformat(r["Date"])
                assert day not in fx and float(r["USD"])>0
                fx[day]=float(r["USD"])
    assert len(fx)==metadata["days"]
    dates=sorted(fx)
    def usd(t):
        i=bisect_right(dates,t)-1
        assert 0<=i and dates[i]<=t
        return fx[dates[i]]
    prices={}
    for r in records("r1611/states.csv"):
        if r["span"]!="4":
            continue
        day,start,end=map(date.fromisoformat,[r["day"],r["start"],r["end"]])
        assert start<=end-28*DAY and end<=day and day not in prices
        prices[day]=float(r["signal"])-100*math.log(usd(end)/usd(start))
    return prices


def sources():
    ppi={date.fromisoformat(r["day"]):float(r["rate"]) for r in records("r1785/ppi.csv")}
    industry={date.fromisoformat(r["day"]):float(r["rate"]) for r in records("r1652/production.csv")}
    prices,full,flashes={},{},{}
    for old,name in ((True,"r1637/earlier.csv"),(False,"r1631/published.csv")):
        for r in records(name):
            if (r["period"]<="2017-07")!=old:
                continue
            t=date.fromisoformat(r["day"])
            m=month(r["period"])
            value=float(r["value"])
            assert t not in prices
            prices[t]=(m,value,int(r["release"]=="FLS"))
            series=flashes if r["release"]=="FLS" else full
            assert m not in series
            series[m]=(t,value)
    money=defaultdict(dict)
    for r in records("r1696/long.csv"):
        if r["current"] and r["axis"] in ("M1","M3"):
            money[date.fromisoformat(r["day"])][r["axis"]]=float(r["current"])
    policy={date.fromisoformat(r["decision"]):(float(r["rate"]),float(r["net"])) for r in records("r1500/policy.csv")}
    loans={r["period"]:(float(r["supplyB3"]),float(r["demandB3"])) for r in records("r1499/information.csv")}
    banks={date.fromisoformat(r["decision"]):loans[r["period"]] for r in records("r1517/calendar.csv") if r["decision"]}
    return ppi,industry,prices,full,flashes,money,policy,banks,energy_history()


def trailing(rows,days,i):
    assert i>=3
    return math.fsum(100*math.log1p(rows[d]/100) for d in days[i-3:i])


def panel(ppi,industry,prices,full,flashes,money,policy,banks,oil,h,delay,energy):
    prod,ip,cpi,mon,policy_days,loan_days,editions=map(sorted,(ppi,industry,prices,money,policy,banks,oil))
    for i,t in enumerate(prod):
        if not date(2007,7,1)<=t<=date(2025,10,30) or date(2014,1,1)<=t<=date(2014,4,30):
            continue
        if energy and t<date(2012,7,1):
            continue
        u=t-delay*DAY
        target=t.year*12+t.month-1+h
        if target in (month("2026-01"),month("2026-02")):
            continue
        mature,value=flashes[target]
        assert mature>t
        b,level,pending=prices[cpi[bisect_right(cpi,u)-1]]
        previous=(b-3,b-12,target-12)
        if any(k not in full or full[k][0]>u for k in previous):
            continue
        trend=round(level-full[b-3][1],5)
        base=round(full[b-12][1]-full[target-12][1],5)
        latest=prices[cpi[bisect_right(cpi,t)-1]][1]
        shift=round(level-latest,5)
        simple=[level,trend,pending,target-b,trailing(ppi,prod,i)]
        j=bisect_right(ip,u)
        quantity=money[mon[bisect_right(mon,u)-1]]
        rate=policy[policy_days[bisect_right(policy_days,u)-1]][0]
        net=math.fsum(v[1] for d,v in policy.items() if u-93*DAY<d<=u)
        survey=banks[loan_days[bisect_right(loan_days,u)-1]]
        extra=[trailing(industry,ip,j),industry[ip[j-1]],quantity["M1"],quantity["M3"],rate,net,*survey]
        if energy:
            year_ago=u.replace(year=u.year-1)
            new=editions[bisect_left(editions,u)-1]
            old=editions[bisect_left(editions,year_ago)-1]
            assert new<u and old<year_ago
            simple.append(oil[new]-oil[old])
        yield dict(origin=t,month=label(target),mature=mature,news=ppi[t],shift=shift,
                   y=round(value-level,5),inverse=base,x=[*simple,*extra,ppi[t]])


def score(cases,h,delay,energy):
    mature=np.array([r["mature"] for r in cases])
    y=np.array([r["y"] for r in cases])
    x=np.array([r["x"] for r in cases])
    assert x.shape[1]==14+energy and np.isfinite(x).all() and np.isfinite(y).all()
    simple=list(range(5+energy))
    full=list(range(13+energy))
    designs=dict(S=simple,C=full,Sx=[*simple,len(full)],Cx=[*full,len(full)])
    for i,r in enumerate(cases):
        use=mature<r["origin"]
        n=int(use.sum())
        if n<36:
            continue
        assert max(mature[use])<r["origin"]<r["mature"]
        # Use each historical observation's own information clock throughout the fit.
        avg=float(y[use].mean())
        raw=dict(truth=r["y"],zero=0.,U=avg,inverse=r["inverse"])
        for k,cols in designs.items():
            train=x[use][:,cols]
            mu,sd=train.mean(axis=0),train.std(axis=0)
            sd[sd<1e-12]=1
            a=np.vstack([(train-mu)/sd,2*np.eye(len(cols))])
            b=np.r_[y[use]-avg,np.zeros(len(cols))]
            coef=np.linalg.lstsq(a,b,rcond=None)[0]
            raw[k]=avg+(x[i,cols]-mu)/sd @ coef
        out=dict(h=h,delay=delay,energy=energy,origin=r["origin"],month=r["month"],mature=r["mature"],
                 n_train=n,news=r["news"])
        out.update((key,float(v+r["shift"])) for key,v in raw.items())
        yield out


def bootstrap(delta,years,length):
    keys=np.unique(years)
    totals=np.array([math.fsum(delta[years==yr]) for yr in keys])
    count=np.array([np.count_nonzero(years==yr) for yr in keys])
    n=len(keys)
    rng=np.random.default_rng(20261216)
    exceed=0
    for offset in range(0,99999,5000):
        size=min(5000,99999-offset)
        draw=rng.integers(n,size=(size,math.ceil(n/length)))
        idx=((draw[:,:,None]+np.arange(length))%n).reshape(size,-1)[:,:n]
        averages=totals[idx].sum(axis=1)/count[idx].sum(axis=1)
        exceed+=int((averages>=2*delta.mean()).sum())
    return (1+exceed)/100000


def evaluate(rows,h,delay,energy):
    years=np.array([int(r["month"][:4]) for r in rows])
    separate=[]
    for row in rows:
        if not separate or row["origin"]>separate[-1]["mature"]:
            separate.append(row)
    print("h,delay,energy,n,years,disjoint,shifted:",h,delay,energy,len(rows),len(set(years)),len(separate),
          sum(r["zero"]!=0 for r in rows))
    for model,ref in PAIRS:
        a,b=(np.abs([r["truth"]-r[k] for r in rows]) for k in (model,ref))
        if h in (0,3) and delay==0:
            print(model,ref,"MSE MAE",round(1-np.sum(a*a)/np.sum(b*b),6),round(1-a.sum()/b.sum(),6))
        for length in (1,2):
            yield dict(h=h,delay=delay,energy=energy,model=model,ref=ref,block=length,n=len(rows),
                       p=bootstrap(b*b-a*a,years,length))


def save(name,data):
    folder=ROOT/"r1794"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w",encoding="utf8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(data[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)


if __name__=="__main__":
    raw=sources()
    print("Energy vintages",len(raw[-1]))
    output,checks=[],[]
    for scenario in product((0,1,3,6),(0,1),(0,1)):
        cases=list(panel(*raw,*scenario))
        rows=list(score(cases,*scenario))
        output.extend(rows)
        checks.extend(evaluate(rows,*scenario))
    print("Totals",len(output),len(checks),"passes",sum(r["p"]*280<=.05 for r in checks))
    print("Minimum p",min(checks,key=lambda r:r["p"]))
    save("independent.csv",output)
    save("independent_tests.csv",checks)
