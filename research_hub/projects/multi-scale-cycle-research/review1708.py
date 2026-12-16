"""EA-QUANTITY-RESTATE 1.0 independent audit using the frozen public upstream extractions."""
import csv
import hashlib
import math
from bisect import bisect_left, bisect_right
from datetime import date, timedelta
from itertools import product
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
DAY = timedelta(days=1)
FIRST, LAST = date(2007,7,1),date(2025,10,30)
PAIRS = (("Sr","S"), ("Cr","C"), ("Cr","U"), ("Cr","zero"), ("Cr","carry"))
HASHES = {
    "r1696/long.csv": "7c6e9eef639f4e28de880671efd51223eec33f95cfad1269798ea1adc3a32575",
    "r1652/production.csv": "ed3365bcae8bd64f86af07fe3bd910622638c6170c7f4d2e86176c6a901356eb",
    "r1637/earlier.csv": "1d9098956213127a5fb09e1d12113a120f79631341c3a316caff57e81b888433",
    "r1631/published.csv": "67ad4733c4aa40cdf93977bd900949a9cb87d33e465aa0701d31e27297d568af",
    "r1499/information.csv": "0327d312b95c48ec919cf113df5ca71050c4e26f8575149b98f8aa96424842c4",
    "r1517/calendar.csv": "33d78c3f1071620ba3233c27fbda7fc74438edd42d63280226332e2a76e09d32",
    "r1500/policy.csv": "7bef09bbceaf18cb52a5cb70a2555547fef46f07401c4c27359f0ee5cfcbbd0c",
}


def records(name):
    data = (ROOT/name).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest()!=HASHES[name]:
        raise ValueError(name)
    return csv.DictReader(data.decode("utf-8-sig").splitlines())


def month(ym):
    y,m=map(int,ym.split("-"))
    assert 1<=m<=12
    return 12*y + m-1


def restatements():
    ledger = {}
    for r in records("r1696/long.csv"):
        d = date.fromisoformat(r["day"])
        axis = r["axis"]
        if d not in ledger:
            ledger[d] = {}
        assert axis not in ledger[d]
        ledger[d][axis] = month(r["period"]), r["current"], r["prior"]
    dates = sorted(ledger)
    result = {}
    for last, t in zip(dates,dates[1:]):
        # Preserve the immediately preceding release before excluding any dates.
        if not FIRST <= t <= LAST:
            continue
        levels, changes = [], []
        for axis in ("M1","M3"):
            m,_,prior = ledger[t][axis]
            previous,old,_ = ledger[last][axis]
            assert previous+1==m and old and prior
            levels.append(float(old))
            changes.append(round(float(prior)-float(old),5))
        if not date(2014,1,1)<=t<=date(2014,4,30):
            result[t] = levels + changes
    return result


def indicators():
    output = {date.fromisoformat(r["day"]):(month(r["period"]),float(r["rate"]))
              for r in records("r1652/production.csv")}
    price = {"FIN":{}, "FLS":{}}
    for earlier, name in ((True,"r1637/earlier.csv"),(False,"r1631/published.csv")):
        for r in records(name):
            if (r["period"] <= "2017-07") != earlier:
                continue
            t = date.fromisoformat(r["day"])
            sample = price[r["release"]]
            assert t not in sample
            sample[t] = (month(r["period"]),float(r["value"]))
    banks = {r["period"]:[float(r["supplyB3"]),float(r["demandB3"])] for r in records("r1499/information.csv")}
    credit = {date.fromisoformat(r["decision"]):banks[r["period"]] for r in records("r1517/calendar.csv") if r["decision"]}
    policy = {date.fromisoformat(r["decision"]):(float(r["rate"]),float(r["net"])) for r in records("r1500/policy.csv")}
    return output,price["FIN"],price["FLS"],credit,policy


def panel(reports,industry,full,flash,credit,policy,h,delay):
    ip_dates, full_dates, flash_dates, bank_dates, decisions = map(sorted,(industry,full,flash,credit,policy))
    for t,quantity in sorted(reports.items()):
        mature = t+h*DAY
        if mature>LAST:
            continue
        cutoff=t-delay*DAY
        i=bisect_right(ip_dates,cutoff)
        recent=[industry[d] for d in ip_dates[i-3:i]]
        assert len(recent)==3 and recent[2][0]==recent[1][0]+1==recent[0][0]+2
        industrial=[recent[-1][1],math.fsum(100*math.log1p(v/100) for _,v in recent)]
        p=bisect_right(full_dates,cutoff)-1
        final=full_dates[p]
        early=flash_dates[bisect_right(flash_dates,cutoff)-1]
        assert full[final][0]-full[full_dates[p-3]][0]==3
        py=full[final][1]
        pending=int(early>final)
        inflation=[py,round(py-full[full_dates[p-3]][1],3),pending,round(flash[early][1]-py,3) if pending else 0.]
        bank_day=bank_dates[bisect_right(bank_dates,cutoff)-1]
        rate_day=decisions[bisect_right(decisions,cutoff)-1]
        assert max(bank_day,rate_day,final,early,ip_dates[i-1]) <= cutoff
        carry=math.fsum(net for d,(_,net) in policy.items() if cutoff-93*DAY<d<=cutoff)
        truth=math.fsum(net for d,(_,net) in policy.items() if t<d<=mature)
        x=[*industrial,*inflation,policy[rate_day][0],carry,*credit[bank_day],*quantity]
        yield dict(origin=t,mature=mature,truth=truth,x=x)


def predict(data,h,delay):
    x=np.asarray([r["x"] for r in data])
    y=np.asarray([r["truth"] for r in data])
    maturity=[r["mature"] for r in data]
    assert x.shape[1]==14 and np.isfinite(x).all() and np.isfinite(y).all()
    assert maturity==sorted(maturity)
    simple=[6,7,10,11]
    designs=dict(S=simple,C=list(range(12)),Sr=[*simple,12,13],Cr=list(range(14)))
    for i,r in enumerate(data):
        n=bisect_left(maturity,r["origin"])
        if n<24:
            continue
        assert maturity[n-1]<r["origin"]<=maturity[n]
        center=x[:n].mean(axis=0)
        sd=x[:n].std(axis=0)
        sd[sd<1e-12]=1
        normalized=(x[:n]-center)/sd
        query=(x[i]-center)/sd
        u=float(y[:n].mean())
        row=dict(h=h,delay=delay,origin=r["origin"],mature=r["mature"],n_train=n,rev1=x[i,12],rev3=x[i,13],
                 truth=y[i],zero=0.,U=u,carry=x[i,7])
        for model,cols in designs.items():
            a=np.vstack([normalized[:,cols], 2*np.eye(len(cols))])
            b=np.r_[y[:n]-u,np.zeros(len(cols))]
            beta=np.linalg.lstsq(a,b,rcond=None)[0]
            row[model]=float(u+query[cols]@beta)
        yield row


def bootstrap(delta,years,block):
    ordered=np.unique(years)
    n=len(ordered)
    total=np.array([math.fsum(delta[years==k]) for k in ordered])
    count=np.array([np.count_nonzero(years==k) for k in ordered])
    rng=np.random.default_rng(20261216)
    exceed=0
    for first in range(0,99999,5000):
        m=min(5000,99999-first)
        starts=rng.integers(n,size=(m,math.ceil(n/block)))
        idx=((starts[:,:,None]+np.arange(block))%n).reshape(m,-1)[:,:n]
        means=total[idx].sum(axis=1)/count[idx].sum(axis=1)
        exceed+=int(np.count_nonzero(means>=2*delta.mean()))
    return (exceed+1)/100000


def assess(rows,h,delay):
    years=np.array([r["mature"].year for r in rows])
    disjoint=[]
    for r in rows:
        if not disjoint or r["origin"]>disjoint[-1]["mature"]:
            disjoint.append(r)
    signs={k:[sum(r[k]*d>0 for r in rows) for d in (1,-1)] for k in ("rev1","rev3")}
    print("h, delay, n, separated, years, (+,-)",h,delay,len(rows),len(disjoint),len(set(years)),signs)
    for model,ref in PAIRS:
        a,b=(np.abs([r[k]-r["truth"] for r in rows]) for k in (model,ref))
        print(model,ref,"MSE MAE",round(1-np.sum(a*a)/np.sum(b*b),7),round(1-a.sum()/b.sum(),7))
        for block in (1,2):
            yield dict(h=h,delay=delay,model=model,ref=ref,block=block,n=len(rows),
                       p=bootstrap(b*b-a*a,years,block))


def save(name,rows):
    folder=ROOT/"r1708"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w",encoding="utf8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    feeds=(restatements(),*indicators())
    output,checks=[],[]
    for h,delay in product((180,365),(0,1)):
        cases=list(panel(*feeds,h,delay))
        rows=list(predict(cases,h,delay))
        output.extend(rows)
        checks.extend(assess(rows,h,delay))
    print("Total rows, tests, passes",len(output),len(checks),sum(t["p"]*1200<=.05 for t in checks))
    print("Min p",min(checks,key=lambda t:t["p"]))
    save("independent.csv",output)
    save("independent_tests.csv",checks)
