"""EA-NEWS-MATRIX 1.1 independent Eurostat and bank release-clock reconstruction."""
import csv
import hashlib
import math
from collections import Counter
from datetime import date, timedelta
from itertools import product
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parent
HASHES = {
    "r1637/earlier.csv": "1d9098956213127a5fb09e1d12113a120f79631341c3a316caff57e81b888433",
    "r1631/published.csv": "67ad4733c4aa40cdf93977bd900949a9cb87d33e465aa0701d31e27297d568af",
    "r1652/production.csv": "ed3365bcae8bd64f86af07fe3bd910622638c6170c7f4d2e86176c6a901356eb",
    "r1517/calendar.csv": "33d78c3f1071620ba3233c27fbda7fc74438edd42d63280226332e2a76e09d32",
    "r1499/information.csv": "0327d312b95c48ec919cf113df5ca71050c4e26f8575149b98f8aa96424842c4",
    "r1500/policy.csv": "7bef09bbceaf18cb52a5cb70a2555547fef46f07401c4c27359f0ee5cfcbbd0c",
}
PAIRS = (("Sx","S"),("Cx","C"),("Cx","zero"),("Cx","mean"),("Cx","carry"))
DAY = timedelta(days=1)


def records(name):
    data = (ROOT/name).read_bytes().replace(b"\r\n",b"\n")
    if hashlib.sha256(data).hexdigest()!=HASHES[name]:
        raise ValueError(name)
    return csv.DictReader(data.decode("utf-8-sig").splitlines())


def month(s):
    y,m = map(int,s.split("-"))
    assert 1<=m<=12
    return y*12 + m-1


def quarter(s):
    y,q = map(int,s.split("Q"))
    assert 1<=q<=4
    return y*4+q-1


def sources():
    price = {"FLS":{}, "FIN":{}}
    for early, filename in ((True,"r1637/earlier.csv"),(False,"r1631/published.csv")):
        for r in records(filename):
            if (r["period"]<="2017-07") != early:
                continue
            series = price[r["release"]]
            m = month(r["period"])
            assert m not in series
            series[m] = date.fromisoformat(r["day"]),float(r["value"])
    ip = {month(r["period"]):(date.fromisoformat(r["day"]),float(r["rate"]))
          for r in records("r1652/production.csv")}
    assert len(ip)==240
    survey = {r["period"]:(float(r["supplyB3"]),float(r["demandB3"])) for r in records("r1499/information.csv")}
    credit = {}
    for r in records("r1517/calendar.csv"):
        if r["decision"]:
            q = quarter(r["economic"])
            assert q not in credit and quarter(r["period"]) == q+1
            credit[q] = date.fromisoformat(r["decision"]),*survey[r["period"]]
    money = {date.fromisoformat(r["decision"]):(float(r["rate"]),float(r["net"]))
             for r in records("r1500/policy.csv")}
    return price["FLS"],price["FIN"],ip,credit,money


def latest(data, cutoff):
    return max((k for k,r in data.items() if r[0]<=cutoff),key=lambda k:data[k][0])


def panel(flash,full,ip,credit,money,target,delay):
    for m,(t,value) in sorted(flash.items()):
        if not date(2007,7,1)<=t<=date(2025,10,30) or date(2014,1,1)<=t<=date(2014,4,30):
            continue
        assert full[m-1][0] < t < full[m][0]
        news = round(value-full[m-1][1],3)
        # The current flash is excluded from all price controls, for both other-axis cutoffs.
        p = latest(full,t-DAY)
        f = latest(flash,t-DAY)
        py = full[p][1]
        assert full[p-3][0] < full[p][0]
        pending = int(flash[f][0]>full[p][0])
        provisional = round(flash[f][1]-py,3) if pending else 0.
        p_cols = [py,round(py-full[p-3][1],3),pending,provisional]
        cutoff = t-delay*DAY
        i = latest(ip,cutoff)
        assert all(ip[j][0]<=cutoff for j in range(i-2,i+1))
        iq = 100*math.fsum(math.log1p(ip[j][1]/100) for j in range(i-2,i+1))
        i_cols = [ip[i][1],iq]
        c = latest(credit,cutoff)
        c_cols = list(credit[c][1:])
        rate = money[max(d for d in money if d<=cutoff)][0]
        net = math.fsum(v[1] for d,v in money.items() if cutoff-93*DAY < d <= cutoff)
        m_cols = [rate,net]

        # Target dates use the calendar month or quarter of publication rather than the flash reference month.
        announcement_month = 12*t.year+t.month-1
        if target=="I":
            mature, growth = ip[announcement_month+1]
            truth = 100*math.log1p(growth/100)
            carry = iq/3
        else:
            q = announcement_month//3+4
            if q not in credit:
                continue
            mature, truth, _ = credit[q]
            carry = c_cols[0]
        assert mature>t
        yield dict(origin=t,mature=mature,truth=truth,carry=carry,news=news,
                   x=[*i_cols,*p_cols,*m_cols,*c_cols,news])


def forecast(data,target,delay):
    dates = np.array([r["mature"] for r in data])
    x = np.asarray([r["x"] for r in data])
    y = np.array([r["truth"] for r in data])
    assert np.isfinite(x).all() and np.isfinite(y).all() and x.shape[1]==11
    simple = [0,1,2,3,4,5] if target=="I" else [8,9,2,3,4,5]
    designs = dict(S=simple,C=list(range(10)),Sx=simple+[10],Cx=list(range(11)))
    for i,r in enumerate(data):
        eligible = dates < r["origin"]
        n = int(eligible.sum())
        if n < 24:
            continue
        assert max(dates[eligible]) < r["origin"] < r["mature"]
        avg = y[eligible].mean()
        out = dict(target=target,delay=delay,origin=r["origin"],mature=r["mature"],n_train=n,
                   news=r["news"],truth=r["truth"],carry=r["carry"],zero=0.,mean=float(avg))
        for key,cols in designs.items():
            values = x[eligible][:,cols]
            mu,sd = values.mean(axis=0),values.std(axis=0)
            sd[sd<1e-12]=1.
            a = np.vstack([(values-mu)/sd,2*np.eye(len(cols))])
            b = np.r_[y[eligible]-avg,np.zeros(len(cols))]
            beta = np.linalg.lstsq(a,b,rcond=None)[0]
            out[key] = float(avg+(x[i,cols]-mu)/sd @ beta)
        yield out


def bootstrap(delta,years,block):
    keys=np.unique(years)
    sums=np.array([math.fsum(delta[years==k]) for k in keys])
    counts=np.array([np.count_nonzero(years==k) for k in keys])
    rng=np.random.default_rng(20261216)
    n=len(keys)
    exceed=0
    for first in range(0,99999,5000):
        batch=min(5000,99999-first)
        draw=rng.integers(n,size=(batch,math.ceil(n/block)))
        idx=((draw[:,:,None]+np.arange(block))%n).reshape(batch,-1)[:,:n]
        averages=sums[idx].sum(axis=1)/counts[idx].sum(axis=1)
        exceed+=int((averages>=2*delta.mean()).sum())
    return (exceed+1)/100000


def tests(rows,target,delay):
    years=np.array([r["mature"].year for r in rows])
    separated=[]
    for r in sorted(rows,key=lambda r:r["mature"]):
        if not separated or separated[-1]["mature"]<r["origin"]:
            separated.append(r)
    print(target,delay,len(rows),"unique labels, maturity years, separate",len({r["mature"] for r in rows}),
          len(set(years)),len(separated),rows[0]["origin"],rows[-1]["origin"])
    for model,ref in PAIRS:
        a,b=(np.abs([r["truth"]-r[k] for r in rows]) for k in (model,ref))
        print(model,ref,"MSE and MAE gain",round(1-np.sum(a*a)/np.sum(b*b),7),round(1-a.sum()/b.sum(),7))
        for block in (1,2):
            yield dict(target=target,delay=delay,model=model,ref=ref,block=block,n=len(rows),
                       p=bootstrap(b*b-a*a,years,block))


def write(name,rows):
    directory=ROOT/"r1672"
    directory.mkdir(exist_ok=True)
    with (directory/name).open("w",encoding="utf8",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    raw = sources()
    output,checks=[],[]
    for target,delay in product(("I","C"),(0,1)):
        data=list(panel(*raw,target,delay))
        rows=list(forecast(data,target,delay))
        output.extend(rows)
        checks.extend(tests(rows,target,delay))
    print("Total, tests, passes",len(output),len(checks),sum(r["p"]*900<=.05 for r in checks))
    print("Smallest p",min(checks,key=lambda r:r["p"]))
    write("independent.csv",output)
    write("independent_tests.csv",checks)
