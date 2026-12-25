"""Independent public reconstruction, using derived bar ratios and a value ledger."""
import csv,json
from hashlib import sha256
from pathlib import Path
import numpy as np

D=Path(__file__).resolve().parent
def rows(k):
    with (D/k).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))
def obj(k):
    return json.loads((D/k).read_bytes())
def near(x,y):
    np.testing.assert_allclose(x,y,atol=1.e-8,rtol=1.e-7)
def ledger(w,pairs,rate,apr,lag=1,part=1.,limit=3.):
    h=1.
    cash=0.
    orders=[0.]*lag
    nav=[1.]
    cap_date=ruin=""
    for month,day,close,gap,low,elapsed in w:
        cash+=min(0.,cash)*apr*elapsed/365
        start=h*gap
        equity=cash+start
        if start>(3+1.e-9)*equity and not cap_date:
            cap_date=day
        raw=orders.pop(0)*gap
        trade=min(part*max(-start,raw),max(0.,(limit*equity-start)/(1.+limit*rate)))
        held=start+trade
        cash-=trade+abs(trade)*rate
        trough=cash+held*low
        if held*low>(3+1.e-9)*trough and not cap_date:
            cap_date=day
        if equity<=0. or trough<=0.:
            ruin=day
            nav.extend([0.]*(len(w)+1-len(nav)))
            break
        h=held*close/gap
        nav.append(h+cash)
        for j in range(len(orders)):
            orders[j]*=close
        k=pairs[month][int(close<1)]
        orders.append(max(-h,-k*h*(1-1/close)))
    return np.array(nav),cap_date,ruin

def verify():
    manifest=obj("manifest.json")["sha256"]
    for k,v in manifest.items():
        assert sha256((D/k).read_bytes()).hexdigest()==v,k
    for sub in ("","audit/"):
        result=obj(sub+"results.json")
        assert result["protocol_sha256"]==manifest[sub+"protocol.json"]
        assert result["audit_code"]==manifest["code/soxx_k_forecast"+("_audit" if sub else "")+".py"]
        for k,v in result["artifacts_sha256"].items():
            if k!="daily.npz":
                assert manifest[sub+k]==v
    assert obj("audit/protocol.json")["parent"]==manifest["results.json"]
    spec=obj("protocol.json")
    market=rows("derived.csv")
    rt=np.log([float(q["close"]) for q in market])
    series=[(q["month"],q["day"],*[float(q[k]) for k in ("close","gap","low","days")]) for q in market]
    windows={}
    for q in series:
        windows.setdefault(q[0],[]).append(q)
    feats=rows("features.csv")
    dates=[q["day"] for q in market]
    for q in feats:
        end=dates.index(q["cut"])+1
        for span in (5,21,63):
            prices=rt[end-span:end]
            near([np.linalg.norm(np.maximum(0.,prices))/np.sqrt(span),np.linalg.norm(np.minimum(0.,prices))/np.sqrt(span)],
                 [float(q["U"+str(span)]),float(q["D"+str(span)])])
        near(float(q["T"]),rt[end-21:end].mean()/np.sqrt((rt[end-21:end]**2).mean()))
        u,d,a,b,g,h=[float(q[k]) for k in ("U5","D5","U21","D21","U63","D63")]
        near([float(q[k]) for k in "ABCR"],[(x-y)/(x+y) if x+y else 0. for x,y in [(a,b),(u,g),(d,h),(u*h,d*g)]])
    labels=rows("targets.csv")
    forecasts=rows("predictions.csv")
    schedules={}
    for q in forecasts:
        if q["target"]=="best":
            schedules.setdefault(q["method"],{})[q["month"]]=[float(q["up"]),float(q["down"])]
    tests=0
    indexed={(q["target"],q["method"],q["month"]):q for q in forecasts}
    for tag in ("best","no_flat","bound10"):
        truth=np.arcsinh(np.array([[float(q["ku"]),float(q["kd"])] for q in labels if q["arm"]==tag]))
        for name,fields in spec["parameters"]["models"].items():
            state=np.asarray([[float(q[j]) for j in fields] for q in feats])
            for i in range(60,len(feats)):
                key=feats[i]["month"]
                r=indexed[tag,name,key]
                assert r["train_end"]==feats[i-1]["month"] and r["cut"]==feats[i-1]["end"]<windows[key][0][1]
                start=max(0,i-120) if name=="rolling" else 0
                x=state[start:i]
                mu=x.mean(0)
                sd=x.std(0)
                sd[sd<1.e-12]=1.
                y=truth[start:i]
                n=len(fields)
                a=dict(low=.1,high=.4).get(name,.2)
                beta=np.linalg.lstsq(np.vstack(((x-mu)/sd,np.eye(n)*np.sqrt(len(x)*a))),
                                    np.vstack((y-y.mean(0),np.zeros((n,2)))),rcond=None)[0]
                near(np.sinh(y.mean(0)+(state[i]-mu)/sd@beta),[float(r["up"]),float(r["down"])])
                tests+=1
    # Independent reconstruction of the staged small-action decisions
    z=np.load(D/"responses.npz")
    for name in ("joint","time","risk_R","robust_low","robust_high"):
        last=np.zeros(2)
        state=np.array([[float(q[k]) for k in ("R" if name=="risk_R" else "ABCRT")] for q in feats])
        for i in range(60,len(feats)):
            diff=(state[i]-state[:i])/state[:i].std(0)
            weights=np.exp2((np.arange(i)-i)/60.)
            if name!="time":
                weights*=np.exp(-.5*np.mean(diff**2,axis=1))
            n=weights.sum()**2/(weights@weights)
            best=np.zeros(2)
            top=0.
            for j,pair in enumerate(z["actions"]):
                if not pair.any() or n<24 or any(abs(x)>.5 and x*y<=0 for x,y in zip(pair,last)):
                    continue
                y=z["payoffs"][:i,j]
                if not np.isfinite(y).all():
                    continue
                mu=np.average(y,weights=weights)
                se=np.sqrt(np.average((y-mu)**2,weights=weights)/(n-1))
                keep=np.arange(i)!=np.argmax(y)
                score=mu-{"robust_low":.75,"robust_high":1.25}.get(name,1.)*se
                if np.average(y[keep],weights=weights[keep])>0 and score>top+1.e-12:
                    best,top=pair,score
            near(best,schedules[name][feats[i]["month"]])
            last=best
    def conditions(name):
        return *spec["costs"]["stress" if name=="stress" else "main"],2 if name=="delay" else 1,.5 if name=="half" else 1.
    single=rows("monthly.csv")
    for q in single:
        nav,breach,ruin=ledger(windows[q["month"]],schedules[q["arm"]],*conditions(q["scenario"]))
        near(nav[-1]-1,float(q["net"]))
        assert (breach,ruin)==(q["breach"],q["ruin"])
    paths=rows("continuous.csv")
    compressed=np.load(D/"paths.npz")
    for q in paths:
        w=[v for v in series if q["start"]<v[1]<=q["end"]]
        nav,breach,ruin=ledger(w,schedules[q["arm"]],*conditions(q["scenario"]))
        near(nav,compressed["_".join([q["window"],q["scenario"],q["arm"]])])
        assert (breach,ruin)==(q["first_breach"],q["ruin"])
    audit=rows("audit/cash.csv")
    with np.load(D/"audit/cash.npz") as cash:
        for q in audit:
            w=[v for v in series if cash["dates"][0]<v[1]<=cash["dates"][-1]]
            nav,breach,ruin=ledger(w,schedules[q["arm"]],*conditions(q["scenario"]),limit=1.)
            near(nav,cash[q["scenario"]+"_"+q["arm"]])
    print("PASS features, ridge pairs, staged actions, resets, continuous, cash",len(feats),tests,5*239,len(single),len(paths),len(audit))
if __name__=="__main__":
    verify()
