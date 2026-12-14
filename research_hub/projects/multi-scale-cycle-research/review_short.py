from review import *
from datetime import date

def evaluate():
    p=Path(".local/soxs.csv")
    assert hashlib.sha256(p.read_bytes()).hexdigest()==Path("soxs.sha256").read_text().strip()
    a=list(csv.DictReader(p.open()))
    dates=[date.fromisoformat(row["day"]) for row in a]
    c=[float(row["close"]) for row in a]
    h=[float(row["high"]) for row in a]
    rev=[0]+[math.log(u/v) for u,v in zip(c,c[1:])]
    highs=[math.log(hi/ci) for hi,ci in zip(h,c)]
    def label(i,rate):
        charge=0
        close_hit=hit=False
        for t in range(i+1,i+6):
            charge+=rate*c[t-1]*(dates[t]-dates[t-1]).days/365
            hit |= 1.00036*h[t]+charge>=1.15*c[i]
            close_hit |= 1.00036*c[t]+charge>=1.15*c[i]
        return int(hit),int(hit and not close_hit)
    sector={row["day"]:float(row["close"]) for row in csv.DictReader(open(".local/bars.csv")) if row["symbol"]=="SOXX"}
    proxy=[min(sector[d.isoformat()] for d in dates[i+1:i+6])<=.95*sector[dates[i].isoformat()] for i in range(len(c)-5)]
    for item in json.loads(Path("r06/labels.json").read_bytes()):
        labels,miss=zip(*(label(i,item["apr"]) for i in range(len(c)-5)))
        assert sum(labels)==item["events"] and sum(miss)==item["missed_close"]
        assert sum(l and not g for l,g in zip(labels,proxy))==item["missed"]
        assert sum(g and not l for l,g in zip(labels,proxy))==item["false"]
    ew=rev[1]**2
    x,y=[],[]
    for i in range(1,len(c)-5):
        ew=.94*ew+.06*rev[i]**2
        if i<62:
            continue
        x.append([math.log(c[i-21]/c[i]),math.log(min(c[i-62:i+1])/c[i]),np.std(rev[i-20:i+1],ddof=1),
                  math.sqrt(sum(min(0,r)**2 for r in rev[i-29:i+1])/30),math.sqrt(ew),sum(highs[i-20:i+1])/21])
        y.append(label(i,.05)[0])
    z=list(csv.DictReader(open(".local/r08-SOXS.csv")))
    x,y=np.array(x),np.array(y)
    start=next(i for i,d in enumerate(dates) if d.year==2023)
    worst=0
    for i,g in enumerate(z,start):
        assert dates[i].isoformat()==list(g.values())[0] and y[i-62]==float(g["y"])
        q=(dates[i].year,(dates[i].month-1)//3)
        if i==start or q!=last:
            n=i-67
            assert n==int(g["n_train"]) and g["last_train_end"]==dates[i-1].isoformat()
            probs={k:solve(x[:n,:j],y[:n],x[i-62:i+6,:j]) for k,j in [("B",5),("X",6)]}
            first=i
            last=q
        for k in probs:
            worst=max(worst,abs(probs[k][i-first]-float(g[k])))
    assert worst<1e-6
    d=np.array([(float(g["B"])-float(g["y"]))**2-(float(g["X"])-float(g["y"]))**2 for g in z])
    rng=np.random.default_rng(20261214)
    count=0
    for piece in np.array_split(rng.integers(len(z),size=(19999,math.ceil(len(z)/20))),50):
        ix=((piece[:,:,None]+np.arange(20))%len(z)).reshape(len(piece),-1)[:,:len(z)]
        count+=int((d[ix].mean(axis=1)>=2*d.mean()).sum())
    p=(count+1)/20000
    expected=json.loads(Path("r08/results.json").read_bytes())
    assert expected["p"]==p and expected["status"]=="REJECTED"
    return dict(r06_windows=len(proxy),borrow_scenarios=3,r08_n=len(z),max_error=float(worst),bootstrap_p=p)

if __name__=="__main__":
    report=evaluate()
    print(report)
    Path("r08/self_review.json").write_text(json.dumps(report,indent=2)+"\n")
