"""P1 historical forecast audit. Run with Python 3.11 and NumPy 2.4.6."""
import csv
import gzip
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "p0-predictive-v1"
sys.path.insert(0, str(PRIOR))
import study as s
import numpy as np

P = json.loads((ROOT/"protocol.json").read_bytes())
s.check(s.sha((PRIOR/"study.py").read_bytes().replace(b"\r\n", b"\n")) == P["parent_study_sha256"],
        "P0 dependency changed")
YEARS = P["folds"]
NAMES = {g: P["targets"] + ([] if g=="A" else [P[g]["focus"]]) for g in "ABC"}


def signals(x, lp):
    def lag(a, k):
        out = np.full_like(a, np.nan)
        out[k:] = a[:-k]
        return out
    def replicate(a):
        return np.broadcast_to(a[:,None], lp.shape)
    r3,r5,r15,r21,r63 = (lp-lag(lp,k) for k in (3,5,15,21,63))
    direction = np.sign(r5)
    vol = x["risk.realized_vol"]
    r = lp-lag(lp,1)
    corr = np.full(len(r), np.nan)
    for t in range(21,len(r)):
        corr[t] = np.corrcoef(r[t-20:t+1].T)[np.triu_indices(3,1)].mean()
    corr = replicate(corr)
    rel = r15-r15[:,0:1]
    rel[:,0] = np.nan
    return dict(A=(direction*r21, direction*r63, direction),
                B=(rel, replicate((r3>0).mean(axis=1)), r3, replicate(r5[:,0])),
                C=(vol/lag(vol,5)-1, corr-lag(corr,5), corr, replicate(r5.mean(axis=1))))


def inputs():
    days,x,lp = s.inputs()
    features = signals(x,lp)
    rows = list(csv.DictReader(gzip.open(s.PARENT/"daily.csv.gz","rt")))
    for field, values in [("market.advance",features["B"][1]),
                          ("market.correlation_cluster",features["C"][2]),
                          ("relation.strength",features["B"][0]),("risk.vol_change",features["C"][0])]:
        basket = field.startswith("market")
        for j,a in enumerate(s.ASSETS):
            if j==0 and field=="relation.strength":
                continue
            key = field+"/"+("BASKET" if basket else a)
            ref = [float(row[key]) for row in rows[108:]]
            s.check(np.allclose(values[108:,j],ref,atol=1e-10,rtol=0),field)
    for end in (days.index("2022-12-31")+1,days.index("2024-12-31")+1,len(days)-45):
        trunc = signals({k:v[:end] for k,v in x.items()},lp[:end])
        for g in features:
            np.testing.assert_allclose(np.array(features[g])[:,:end],trunc[g],equal_nan=True)
    return days,x,lp,features


def targets(g,lp,past,h,delay):
    y = s.labels(lp,past,h,delay)
    if g=="A":
        return y
    ret = y[:,:,0]
    extra = ret>ret[:,0:1] if g=="B" else np.broadcast_to((ret<0).all(axis=1)[:,None],ret.shape)
    return np.dstack((y,np.where(np.isfinite(ret),extra,np.nan)))


def fit(train,test,y,w):
    pred = s.predict(train,test,y[:,:4],w)
    if y.shape[1]==5:
        # Independent binary fit, using the same unpenalized intercept as other targets.
        aux = s.predict(train,test,y[:,[0,1,2,4]],w)
        pred = np.column_stack((pred,aux[:,3]))
    return pred


def forecast(days,x,features,y,h,cut,level):
    gate,mod,*controls = features
    t,j = np.where(gate>cut)
    flag = mod>level
    cols = [gate,x["past"],x["risk.realized_vol"],x["momentum.risk_adjusted"],
            *controls,mod,flag,gate*flag]
    z = np.column_stack([j==1,j==2]+[a[t,j] for a in cols])
    w = 1/np.bincount(t)[t]
    first = days.index("2021-01-01")
    out,folds = [],[]
    for yr in YEARS:
        left = days.index(f"{yr}-01-01")
        end = days.index(f"{yr+1}-01-01") if yr<YEARS[-1] else len(days)
        tr = (t>first)&(t+h<left-h)
        te = (t>left)&(t+h<end)
        last = t[tr].max()+h
        s.check(last<left-h and np.isfinite(z[tr|te]).all(), "Training input")
        obs = y[t[tr],j[tr]]
        mean = np.average(obs,axis=0,weights=w[tr])
        predictions = [np.tile(mean,(int(te.sum()),1))]
        for size in (3,z.shape[1]-3,z.shape[1]):
            predictions.append(fit(z[tr,:size],z[te,:size],obs,w[tr]))
        pred = np.stack(predictions,axis=1)
        s.check(np.isfinite(pred).all() and np.isfinite(y[t[te],j[te]]).all(),"Bad forecast")
        folds.append(dict(year=yr,last_label=days[last],train_days=len(set(t[tr])),
                          test_days=len(set(t[te])),test_rows=int(te.sum())))
        for i,p in zip(np.flatnonzero(te),pred):
            d,a = int(t[i]),int(j[i])
            out.append((d,a,yr,int(flag[d,a]),y[d,a],p,bool(d+h+1<end)))
    return out,folds


def split(events):
    return ([e for e in events if e["year"]<2026],[e for e in events if e["year"]==2026])


def loss(events):
    return np.mean([e["loss"] for e in events],axis=0)


def summary(events):
    return dict(n=s.counts(events),gain=s.gain(loss(events)) if events else None)


def raw(events):
    k = len(events[0]["y"])
    sides = []
    for a in (1,0):
        v = [e["y"] for e in events if e["arm"]==a]
        sides.append(np.mean(v,axis=0) if v else np.full(k,np.nan))
    return np.array([*sides,sides[0]-sides[1]])


def inference(events, days, delta):
    k = len(delta)
    rng = np.random.default_rng(P["seed"])
    draws, width = P["resamples"],P["block_days"]
    boot = np.zeros((draws,3,k+1))
    nonempty = 0
    for yr in YEARS[:-1]:
        start = days.index(f"{yr}-01-01")
        m = (days.index(f"{yr+1}-01-01")-start+width-1)//width
        blocks = np.zeros((m,3,k+1))
        for e in events:
            if e["year"]!=yr:
                continue
            b = blocks[(e["t"]-start)//width]
            b[0,:k] += e["loss"][2]-e["loss"][3]
            b[0,k] += 1
            if e["arm"]!=-1:
                i = 2-e["arm"]
                b[i,:k] += e["y"]
                b[i,k] += 1
        nonempty += int((blocks[:,0,k]>0).sum())
        boot += (rng.multinomial(m,[1/m]*m,size=draws) @ blocks.reshape(m,-1)).reshape(boot.shape)
    means = boot[:,:,:k]/np.where(boot[:,:,k:] > 0,boot[:,:,k:],np.nan)
    scores = means[boot[:,0,k]>0,0]
    diff = means[:,1]-means[:,2]
    diff = diff[np.isfinite(diff).all(axis=1)]
    p = (1+(abs(scores-delta)>=abs(delta)).sum(axis=0))/(1+len(scores))
    return dict(p=p if nonempty>=8 else [None]*k,blocks=nonempty,
                ci=np.quantile(scores,[.025,.975],axis=0),raw_draws=len(diff),
                raw_ci=np.quantile(diff,[.025,.975],axis=0))


def details(days,x,h,rows,folds,events,delayed):
    review,hold = split(events)
    losses = np.array([e["loss"] for e in review])
    d = losses[:,2]-losses[:,3]
    impact = []
    for v in d.T:
        order = np.argsort(-v,kind="stable")
        k = len(impact)
        pos = np.maximum(v,0)
        impact.append(dict(positive=int((v>0).sum()),negative=int((v<0).sum()),
                           top=[days[review[i]["t"]] for i in order[:3]],
                           share=[pos[order[:m]].sum()/pos.sum() if pos.sum() else None for m in (1,3)],
                           removed=[s.gain(losses[order[m:]].mean(axis=0))[k] for m in (1,3)]))
    rolling = [r for r in rows if r[2]<2026]
    aligned = [r for r in rolling if r[6]]
    later = [(t,a,yr,arm,delayed[t,a],p,ok) for t,a,yr,arm,_,p,ok in aligned]
    now,after = [s.group_rows(v,h) for v in (aligned,later)]
    s.check([e["t"] for e in now]==[e["t"] for e in after],"Delay mismatch")
    return dict(**summary(review),loss=loss(review),hold_loss=loss(hold),raw=raw(review),
                hold_raw=raw(hold),delta=d.mean(axis=0),**inference(review,days,d.mean(axis=0)),
                folds=folds,impact=impact,annual=[summary([e for e in events if e["year"]==yr]) for yr in YEARS],
                overlap=summary(s.group_rows(rolling,h,overlap=True)),
                coins=[summary(s.group_rows(rolling,h,j)) for j in range(3)],
                direction=[summary(s.group_rows([r for r in rolling if x["past"][r[0],r[1]]*q>0],h))
                           for q in (1,-1)],
                delay=dict(now=summary(now),later=summary(after),diff=raw(after)[2]))


def correct(results):
    tests = sorted((p if p is not None else 1.,key,k) for key,r in results.items()
                   for k,p in enumerate(r["p"]))
    s.check(len(tests)==42,"Test family")
    adj = 0.
    for i,(p,key,k) in enumerate(tests):
        adj = max(adj,min(1.,(len(tests)-i)*p))
        r = results[key]
        r.setdefault("holm",[None]*len(r["p"]))[k] = adj
        annual = r["annual"]
        gates = dict(primary=int(key[1:])==P["primary_h"],positive=r["gain"][k]>0,holm=adj<=.05,
                     arms=min(r["n"][:2])>=10,blocks=r["blocks"]>=8,
                     deletion=min(r["impact"][k]["removed"])>0,
                     years=sum(a["gain"][k]>0 for a in annual[:-1])>=2,
                     hold_positive=annual[-1]["gain"][k]>0,hold_arms=min(annual[-1]["n"][:2])>=5)
        r.setdefault("failed",[None]*len(r["p"]))[k] = [name for name,ok in gates.items() if not ok]


def run():
    days,x,lp,features = inputs()
    results,grid = {},{}
    stream = io.StringIO()
    writer = csv.writer(stream,lineterminator="\n")
    writer.writerow(["spec","origin","maturity","asset","treated","gate_value","modifier"]+
                    [m+"_"+k for m in ["actual",*s.MODELS] for k in P["targets"]+["special"]])
    for g in "ABC":
        gate,mod = features[g][:2]
        for h in P["horizons"]:
            key = g+str(h)
            y,delay = [targets(g,lp,x["past"],h,i) for i in range(2)]
            grid[key] = []
            for i,c in enumerate(P[g]["cuts"]):
                for j,l in enumerate(P[g]["levels"]):
                    rows,folds = forecast(days,x,features[g],y,h,c,l)
                    events = s.group_rows(rows,h)
                    review,hold = split(events)
                    grid[key].append(dict(cut=c,level=l,**summary(review),hold=summary(hold),
                                          diff=raw(review)[2]))
                    if i==j==1:
                        results[key] = details(days,x,h,rows,folds,events,delay)
                        for e in events:
                            for t,a,_,flag,yy,p,_ in e["rows"]:
                                values = [gate[t,a],mod[t,a]]
                                for arr in [yy,*p]:
                                    values.extend(arr)
                                    if g=="A":
                                        values.append(None)
                                writer.writerow([key,days[t],days[t+h],s.ASSETS[a],flag,
                                                 *("" if v is None else f"{v:.12g}" for v in values)])
    correct(results)
    data = s.clean(dict(id=P["id"],years=YEARS,names=NAMES,models=s.MODELS,results=results,grid=grid))
    return {"results.json":json.dumps(data,separators=(",",":"),allow_nan=False)+"\n",
            "predictions.csv":stream.getvalue()}


if __name__=="__main__":
    for name,data in run().items():
        path = ROOT/name
        if "--verify" in sys.argv:
            s.check(path.read_text(encoding="utf-8")==data,name+" differs")
        else:
            path.write_bytes(data.encode())
        print(name,len(data.splitlines()),s.sha(data.encode()))
