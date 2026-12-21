"""Reconstruct public forecast labels and scores independently, with optional archive checks."""
import csv
import gzip
import json
import math
import sys
from collections import defaultdict
from datetime import date
import numpy as np
import study as s


def near(x, y):
    np.testing.assert_allclose(x, y, atol=1e-9, rtol=1e-8)


def main():
    days, x, logp = s.inputs()
    pos = {d:i for i,d in enumerate(days)}
    price = np.exp(logp)
    if "--archive" in sys.argv:
        sys.path.insert(0, str(s.PARENT))
        import audit
        _, original, _ = audit.load()
        price = np.array([original[a] for a in s.ASSETS]).T
        near(price/price[0], np.exp(logp))
    obj = json.loads((s.ROOT/"results.json").read_bytes())
    grouped = defaultdict(lambda: defaultdict(list))
    with gzip.open(s.ROOT/"predictions.csv.gz","rt") as f:
        for row in csv.DictReader(f):
            grouped[row["spec"]][row["origin"]].append(row)
    n = 0
    for key, spec in obj["results"].items():
        h = int(key[1:])
        byday = grouped[key]
        selected = defaultdict(list)
        last = {}
        expected = set()
        for t,d in enumerate(days[:-h]):
            if d[:4] < "2023" or d[5:] == "01-01" or days[t+h][:4] != d[:4]:
                continue
            for j,a in enumerate(s.ASSETS):
                close = price[:,j]
                gate = (close[t] > max(close[t-55:t]) and close[t-1] <= max(close[t-56:t-1])
                        if key[0]=="A" else close[t] <= .95*close[t-24:t+1].mean())
                if gate:
                    expected.add((d,a))
        actual = [(d,r["asset"]) for d,rows in byday.items() for r in rows]
        s.check(len(actual)==len(expected) and set(actual)==expected, "Missing/duplicated triggers")
        for d in sorted(byday):
            t = pos[d]
            year = int(d[:4])
            include = t-last.get(year,-1000) >= max(10,h)
            losses, arms = [], []
            for row in byday[d]:
                n += 1
                j = s.ASSETS.index(row["asset"])
                p = price[:,j]
                s.check(row["maturity"]==days[t+h] and int(row["nonoverlap"])==include, "Bad dates")
                r = math.log(p[t+h]/p[t])
                y = [r, 1-min(p[t:t+h+1])/p[t], float(r>0), float(r*(p[t]-p[t-5])>0)]
                near([float(row["actual_"+k]) for k in s.TARGETS], y)
                flag = x["risk.vol_term"][t-1,j]<0 if key[0]=="A" else x["drawdown.shock"][t,j]>=2
                s.check(int(row["treated"]) == flag, "Wrong modifier")
                arms.append(flag)
                pred = np.array([[float(row[m+"_"+k]) for k in s.TARGETS] for m in s.MODELS])
                losses.append((pred-y)**2)
            if include:
                last[year] = t
                selected[year].append((int(arms[0]) if len(set(arms))==1 else -1,np.mean(losses,axis=0)))
        for years,field in [(s.YEARS[:-1],"loss"),([s.YEARS[-1]],"hold_loss")]:
            events = [e for yr in years for e in selected[yr]]
            near(np.mean([v for _,v in events],axis=0),spec[field])
            near([sum(a==i for a,_ in events) for i in [1,0,-1]],
                 spec["n"] if field=="loss" else spec["annual"][-1]["n"])
        for fold in spec["folds"]:
            s.check((date(fold["year"],1,1)-date.fromisoformat(fold["last_train_label"])).days > h,
                    "Training overlap")
        # Perturb all test outcomes within each year. That year's forecasts must not change.
        y = s.labels(logp,x["past"],h,0)
        g = key[0]
        args = (g,s.P[g]["cuts"][1],s.P[g]["levels"][1],h)
        reference,_ = s.forecast(days,x,y,*args)
        for year in s.YEARS:
            altered = y.copy()
            mask = [d.startswith(str(year)) for d in days]
            altered[mask] = [0.,0.,1.,0.]
            other,_ = s.forecast(days,x,altered,*args)
            near([r[5] for r in reference if r[2]==year],[r[5] for r in other if r[2]==year])
    print("PASS",n,"asset forecasts, 6 specifications, 24 annual checks")


if __name__ == "__main__":
    main()
