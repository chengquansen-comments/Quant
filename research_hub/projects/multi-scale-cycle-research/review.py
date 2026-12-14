"""Self-review in another numerical stack. No imports from the screening implementation."""
import csv, math, json, hashlib
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

def solve(x,y,test):
    mu=x.mean(axis=0)
    scale=x.std(axis=0)
    def mat(data):
        return np.c_[np.ones(len(data)),np.clip((data-mu)/scale,-5,5)]
    design=mat(x)
    def fun(beta):
        logits=design@beta
        reg=np.r_[0,beta[1:]]
        return (np.logaddexp(0,logits).sum()-logits@y+5*reg@reg,
                design.T@(expit(logits)-y)+10*reg)
    opt=minimize(fun,np.zeros(design.shape[1]),jac=True,method="BFGS",options={"gtol":1e-8})
    assert np.linalg.norm(opt.jac,np.inf)<1e-4
    return expit(mat(test)@opt.x)

def audit(asset,summary):
    p=Path(".local/range.csv")
    assert hashlib.sha256(p.read_bytes()).hexdigest()==Path("range.sha256").read_text().strip()
    data=[g for g in csv.DictReader(p.open()) if g["symbol"]==asset]
    dates=[g["day"] for g in data]
    assert dates==sorted(set(dates))
    c=np.array([float(g["close"]) for g in data])
    r=np.r_[0,np.log(c[1:]/c[:-1])]
    span=[math.log(float(g["high"])/float(g["low"]))**2 for g in data]
    xs,ys=[],[]
    ew=r[1]**2
    for i in range(1,len(c)-5):
        ew=.94*ew+.06*r[i]**2
        if i<62:
            continue
        xs.append([math.log(c[i]/c[i-21]),math.log(c[i]/max(c[i-62:i+1])),
                   np.std(r[i-20:i+1],ddof=1),math.sqrt(sum(min(0,j)**2 for j in r[i-29:i+1])/30),
                   math.sqrt(ew),math.sqrt(sum(span[i-4:i+1])/(20*math.log(2)))])
        ys.append(int(any(v<=.95*c[i] for v in c[i+1:i+6])))
    xs,ys=np.array(xs),np.array(ys)
    z=list(csv.DictReader(open(".local/r04-"+asset+".csv")))
    start=next(i for i,d in enumerate(dates) if d>="2024")
    assert len(z)==len(c)-5-start
    worst=0
    for i,g in enumerate(z,start):
        assert dates[i]==list(g.values())[0] and int(float(g["y"]))==ys[i-62]
        assert g["end"]==dates[i+5]
        q=(dates[i][:4],(int(dates[i][5:7])-1)//3)
        if i==start or q!=last:
            n=i-5-62
            assert int(g["n_train"])==n and g["last_train_end"]==dates[i-1]
            x=xs[:n]
            probs={k:solve(x[:,:j],ys[:n],xs[i-62:,:j][:68]) for k,j in [("B",5),("X",6)]}
            first=i
            last=q
        for k in probs:
            worst=max(worst,abs(probs[k][i-first]-float(g[k])))
    assert worst<1e-6
    diff=np.array([(float(g["B"])-float(g["y"]))**2-(float(g["X"])-float(g["y"]))**2 for g in z])
    rng=np.random.default_rng(20261214)
    ix=rng.integers(len(z),size=(19999,math.ceil(len(z)/20)))
    sims=[]
    for piece in np.array_split(ix,50):
        seq=(piece[:,:,None]+np.arange(20))%len(z)
        sims.extend(diff[seq.reshape(len(piece),-1)[:,:len(z)]].mean(axis=1))
    p=(1+sum(v>=2*diff.mean() for v in sims))/20000
    assert p==summary["p"] and np.allclose(np.percentile(sims,[2.5,97.5]),summary["ci"])
    return dict(labels_verified=len(z),max_probability_error=float(worst),bootstrap_p=p)

if __name__=="__main__":
    src=json.loads(Path("r04/results.json").read_bytes())
    report={asset:audit(asset,item) for asset,item in src.items()}
    assert all(a["status"]=="REJECTED" and a["holm"]>.05 for a in src.values())
    print(report)
    Path("r04/self_review.json").write_text(json.dumps(report,indent=2)+"\n")
