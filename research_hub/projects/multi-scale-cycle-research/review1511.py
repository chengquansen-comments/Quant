"""ECB-BLS-FX 1.1 independent release-day and quarter-end comparison."""
import csv
import hashlib
import json
import math
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import date, timedelta
from io import BytesIO
from itertools import product
from pathlib import Path
from zipfile import ZipFile

import numpy as np


ROOT = Path(__file__).resolve().parent
END = date(2026,9,10)
FINAL = date(2026,12,16)
FILES = {
    "r1497/independent_inputs.csv": "664cff4d2b7adc549077cdb129c8ab763f59d9f3feaa0d72a1c69a7549cc22af",
    "r1486/calendar.csv": "60e8c8cfe53de08d79b4d168bece7e1ae91c64cf8aa5b7acca7fe2a9ac3f8bf6",
    "r1217/map.csv": "7fae30a1393e5b711c13a3f20af637d7fee11be37be3d8e626fa27acbe6c7277",
}
PAIRS = (("Sx", "S"), ("Cx", "C"), ("Sx", "U"), ("Cx", "U"), ("Sx", "hold"), ("Cx", "hold"))


def read(name):
    raw = (ROOT/name).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != FILES[name]:
        raise ValueError(name)
    return csv.DictReader(raw.decode("utf8").splitlines())


def quarter(period):
    year, q = map(int, period.split("Q"))
    assert 1 <= q <= 4
    return 4*year + q-1


def survey():
    reports = {}
    for rec in read("r1497/independent_inputs.csv"):
        q = quarter(rec["period"])
        assert q not in reports
        reports[q] = [int(rec[k]) for k in ("supplyB3","demandB3","supplyF3","demandF3")]
    calendar = {}
    for rec in read("r1486/calendar.csv"):
        q = quarter(rec["period"])
        close = date((q+1)//4, 1+3*((q+1)%4), 1) - timedelta(days=1)
        assert rec["conservative"] == str(close)
        known = date.fromisoformat(rec["known"]) if rec["known"] else None
        assert known is None or date(q//4,1+3*(q%4),1) <= known <= close
        calendar[q] = dict(period=rec["period"], known=known, conservative=close)
    assert calendar.keys() == reports.keys() and len(calendar) == 95
    return reports, calendar


def policy():
    grouped = defaultdict(list)
    for row in read("r1217/map.csv"):
        decision = date.fromisoformat(row["decision"])
        effective = date.fromisoformat(row["effective"])
        assert decision <= effective
        grouped[decision].append((effective,float(row["delta"]),float(row["level"])))
    actions = {}
    for d, rows in sorted(grouped.items()):
        total = math.fsum(r[1] for r in rows)
        if abs(total) > 1e-12:
            actions[d] = total, max(rows,key=lambda r:r[0])[2]
    assert date(2008,10,8) not in actions
    return actions


def exchange():
    raw = (ROOT/".local/eurofx1215.zip").read_bytes()
    registry = json.loads((ROOT/"r1215/inputs.json").read_bytes())
    if hashlib.sha256(raw).hexdigest() != registry["sha256"]:
        raise ValueError("EUR source hash mismatch")
    with ZipFile(BytesIO(raw)) as z:
        data = z.read("eurofxref-hist.csv").decode("utf-8-sig")
    rates = {}
    for row in csv.DictReader(data.splitlines()):
        d = date.fromisoformat(row["Date"])
        price = float(row["USD"])
        assert d not in rates and math.isfinite(price) and price > 0
        rates[d] = 100 * math.log(price)
    dates = sorted(rates)
    assert len(dates) == registry["days"] and [str(dates[0]),str(dates[-1])] == [registry["first"],registry["end"]]
    return dates, np.array([rates[d] for d in dates])


def risk(returns):
    return .5 * math.log(float(np.mean(returns**2)))


def panel(reports, calendar, policy_actions, dates, prices, clock, delay):
    actions = sorted(policy_actions)
    for q, item in sorted(calendar.items()):
        t = item[clock]
        if t is None or t > END or q-1 not in reports:
            continue
        # Previous-quarter forecasts are available by quarter end even without a dated press release.
        assert calendar[q-1]["conservative"] < t
        level = policy_actions[actions[bisect_right(actions, t)-1]][1]
        prior = math.fsum(change for d,(change,_) in policy_actions.items() if t - timedelta(days=93) < d <= t)
        c = bisect_left(dates, t - timedelta(days=3)) - 1
        i = bisect_right(dates,t) + delay
        j = i+5
        if c < 63 or j >= len(dates):
            continue
        assert dates[c] < t-timedelta(days=3) <= dates[c+1] and t < dates[i]
        mature = dates[j] + timedelta(days=3)
        if mature >= FINAL:
            continue
        move = np.diff(prices[c-63:c+1])
        r21, r63 = prices[c]-prices[c-21], prices[c]-prices[c-63]
        v21, v63 = risk(move[-21:]), risk(move)
        truth = risk(np.diff(prices[i:j+1]))
        x = [*reports[q-1][2:], *reports[q][:2], r21, v21, r63, v63, level, prior, *reports[q][2:]]
        yield dict(period=item["period"], known=t, origin=dates[i], end=dates[j], mature=mature,
                   truth=truth, hold=v21, x=x)


def predict(data, clock, delay):
    y = np.array([r["truth"] for r in data])
    x = np.array([r["x"] for r in data])
    maturity = [r["mature"] for r in data]
    assert maturity == sorted(maturity)
    columns = dict(S=list(range(6)), C=list(range(10)), Sx=[*range(6),10,11], Cx=list(range(12)))
    for i, row in enumerate(data):
        n = bisect_left(maturity, row["origin"])
        if n < 24:
            continue
        assert maturity[n-1] < row["origin"] <= maturity[n]
        out = dict(clock=clock, delay=delay, period=row["period"], known=row["known"], origin=row["origin"],
                   end=row["end"], mature=row["mature"], last=maturity[n-1], n_train=n,
                   truth=row["truth"], U=float(y[:n].mean()), hold=row["hold"])
        for name, idx in columns.items():
            values = x[:n,idx]
            mu = values.mean(axis=0)
            sd = values.std(axis=0,ddof=0)
            sd[sd < 1e-12] = 1
            a = np.vstack([(values-mu)/sd, 2*np.eye(len(idx))])
            b = np.r_[y[:n]-out["U"], np.zeros(len(idx))]
            coef = np.linalg.lstsq(a,b,rcond=None)[0]
            out[name] = float(out["U"]+(x[i,idx]-mu)/sd @ coef)
        yield out


def bootstrap(delta, length):
    n = len(delta)
    rng = np.random.default_rng(20261216)
    count = 0
    for start in range(0,99999,2500):
        batch = min(2500,99999-start)
        blocks = rng.integers(n, size=(batch,math.ceil(n/length)))
        idx = (blocks[:,:,None]+np.arange(length))%n
        means = delta[idx.reshape(batch,-1)[:,:n]].mean(axis=1)
        count += int(np.count_nonzero(means>=2*delta.mean()))
    return (1+count)/100000


def tests(rows, clock, delay):
    separate = []
    for r in rows:
        if not separate or r["origin"] >= separate[-1]["end"]:
            separate.append(r)
    print(clock,delay,len(rows),len(separate),rows[0]["period"],rows[-1]["period"])
    for model,ref in PAIRS:
        a,b = [np.abs([r[k]-r["truth"] for r in rows]) for k in (model,ref)]
        print(model,ref,"MSE, MAE gains",1-np.sum(a*a)/np.sum(b*b),1-a.sum()/b.sum())
        if delay==0:
            for block in (4,8):
                yield dict(clock=clock,model=model,ref=ref,block=block,n=len(rows),p=bootstrap(b*b-a*a,block))


def write(name, rows):
    directory = ROOT / "r1511"
    directory.mkdir(exist_ok=True)
    with (directory/name).open("w",encoding="utf8",newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    feeds = (*survey(),policy(),*exchange())
    output, checks = [], []
    for clock, delay in product(("known","conservative"),(0,1)):
        cases = list(panel(*feeds,clock,delay))
        rows = list(predict(cases,clock,delay))
        output.extend(rows)
        checks.extend(tests(rows,clock,delay))
    print("Totals",len(output),len(checks),"passes",sum(r["p"]*792<=.05 for r in checks))
    print("Minimum p",min(checks,key=lambda r:r["p"]))
    write("independent.csv",output)
    write("independent_tests.csv",checks)
