"""Independent event enumeration and score reconciliation from the frozen daily prices."""
import csv
from datetime import date
import json
import math
import statistics as st
import sys
from collections import defaultdict
import p1
from p1 import ROOT, YEARS, P, s, np


def near(a,b):
    np.testing.assert_allclose(a,b,atol=1e-9,rtol=1e-8)


def main():
    obj = json.loads((ROOT/"results.json").read_bytes())
    days,x,lp,features = p1.inputs()
    price = np.exp(lp)
    if "--archive" in sys.argv:
        sys.path.insert(0,str(s.PARENT))
        import audit
        dates,prices,_ = audit.load()
        s.check(dates==days,"Dates")
        price = np.array([prices[a] for a in s.ASSETS]).T
        near(price/price[0],np.exp(lp))
    r = np.log(price[1:]/price[:-1])
    def ratio(t,h):
        return np.log(price[t]/price[t-h])
    def corr(t):
        a,b,c = r[t-21:t].T.tolist()
        return st.mean((st.correlation(a,b),st.correlation(a,c),st.correlation(b,c)))
    def vol(t):
        return np.array([st.stdev(a) for a in r[t-21:t].T.tolist()])
    def signal(g,t):
        if g=="A":
            return np.sign(ratio(t,5))*ratio(t,21),np.sign(ratio(t,5))*ratio(t,63)
        if g=="B":
            return ratio(t,15)-ratio(t,15)[0],np.full(3,(price[t]>price[t-3]).mean())
        return vol(t)/vol(t-5)-1,np.full(3,corr(t)-corr(t-5))

    actual = {}
    with (ROOT/"predictions.csv").open() as f:
        for row in csv.DictReader(f):
            k = (row["spec"],row["origin"],row["asset"])
            s.check(k not in actual,"Duplicated forecast")
            actual[k] = row
    n = len(actual)
    diagnostic = {}
    for key,spec in obj["results"].items():
        g,h = key[0],int(key[1:])
        fields = P["targets"] + ([] if g=="A" else ["special"])
        grouped = defaultdict(list)
        last = -100
        for t,day in enumerate(days[:-h]):
            yr = int(day[:4])
            if yr not in YEARS or day.endswith("01-01") or days[t+h][:4]!=day[:4]:
                continue
            if t-last<max(10,h) and days[last][:4]==day[:4]:
                continue
            gate,mod = signal(g,t)
            eligible = np.where(gate>0)[0]
            if not len(eligible):
                continue
            last = t
            future = price[t+h]/price[t]
            flags,losses = [],[]
            for a in eligible:
                row = actual.pop((key,day,s.ASSETS[a]))
                s.check(row["maturity"]==days[t+h],"Maturity")
                near([float(row["gate_value"]),float(row["modifier"])],[gate[a],mod[a]])
                flag = int(mod[a]>P[g]["levels"][1])
                s.check(int(row["treated"])==flag,"Arm")
                flags.append(flag)
                y = [math.log(future[a]),1-price[t:t+h+1,a].min()/price[t,a],
                     float(future[a]>1),float((future[a]-1)*(price[t,a]-price[t-5,a])>0)]
                if g=="B":
                    y.append(float(future[a]>future[0]))
                if g=="C":
                    y.append(float(max(future)<1))
                near([float(row["actual_"+k]) for k in fields],y)
                pred = np.array([[float(row[m+"_"+k]) for k in fields] for m in s.MODELS])
                losses.append((pred-y)**2)
            arm = flags[0] if len(set(flags))==1 else -1
            grouped[yr].append((day,arm,np.mean(losses,axis=0)))
        for yrs,field in [(YEARS[:-1],"loss"),([2026],"hold_loss")]:
            events = [e for yr in yrs for e in grouped[yr]]
            arrays = np.array([v for _,_,v in events])
            near(arrays.mean(axis=0),spec[field])
            near([sum(a==i for _,a,_ in events) for i in (1,0,-1)],
                 spec["n"] if field=="loss" else spec["annual"][-1]["n"])
            if field=="loss" and key=="B21":
                d = arrays[:,2,3]-arrays[:,3,3]
                order = np.argsort(d)
                diagnostic = dict(post_hoc="B21 trend, omit largest deteriorations",
                                  dates=[events[i][0] for i in order[:3]],
                                  gains=[s.gain(arrays[order[m:]].mean(axis=0))[3] for m in (1,3)])
        for fold in spec["folds"]:
            s.check((date(fold["year"],1,1)-date.fromisoformat(fold["last_label"])).days>h,
                    "Embargo")
        y = p1.targets(g,lp,x["past"],h,0)
        def forecast(labels):
            return p1.forecast(days,x,features[g],labels,h,0,P[g]["levels"][1])[0]
        pred = forecast(y)
        for yr in YEARS:
            altered = y.copy()
            altered[[d.startswith(str(yr)) for d in days]] = 0
            other = forecast(altered)
            near([z[5] for z in pred if z[2]==yr],[z[5] for z in other if z[2]==yr])
    s.check(not actual,"Unexpected rows")
    ps = [(p,key,i) for key,r0 in obj["results"].items() for i,p in enumerate(r0["p"])]
    for p,key,i in ps:
        adjusted = min(1,max(q*sum(r>=q for r,_,_ in ps) for q,_,_ in ps if q<=p))
        near(adjusted,obj["results"][key]["holm"][i])
    print("PASS",n,"forecasts,",len(ps),"Holm tests, 36 perturbations")
    print(json.dumps(s.clean(diagnostic)))


if __name__=="__main__":
    main()
