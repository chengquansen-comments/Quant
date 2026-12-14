from review import *
import gzip,sys
from datetime import datetime,timezone

def check(path):
    raw=gzip.decompress(Path(path).read_bytes())
    assert hashlib.sha256(raw).hexdigest()=="0f2e83b91ce6621d1b6ff97112bdbb5cad48be0ba756a113590ccd8622b61f89"
    a=json.loads(raw)["chart"]["result"][0]
    days=[datetime.fromtimestamp(t,timezone.utc).date().isoformat() for t in a["timestamp"]]
    n=days.index("2016-10-13")
    c=a["indicators"]["quote"][0]["close"][:n]
    labels=[int(min(c[i+1:i+6])<=.95*c[i]) for i in range(62,n-5)]
    z=list(csv.DictReader(open(".local/r10-split.csv")))
    r=[0]+[math.log(c[i]/c[i-1]) for i in range(1,n)]
    xs=[]
    ew=r[1]**2
    for i in range(1,n-5):
        ew=.06*r[i]**2+.94*ew
        if i>=62:
            xs.append([math.log(c[i]/c[i-21]),math.log(c[i]/max(c[i-62:i+1])),
                np.std(r[i-20:i+1],ddof=1),math.sqrt(sum(min(v,0)**2 for v in r[i-29:i+1])/30),math.sqrt(ew)])
    x,y=np.array(xs),np.array(labels)
    start=days.index("2004-01-02")
    assert start-67>=500 and days.index("2003-10-01")-67<500
    assert len(z)==n-5-start
    worst=0
    for i,row in enumerate(z,start):
        assert days[i]==list(row.values())[0] and y[i-62]==float(row["y"])
        q=(days[i][:4],(int(days[i][5:7])-1)//3)
        if i==start or q!=last:
            m=i-67
            assert m==int(row["n_train"]) and row["last_train_end"]==days[i-1]
            preds={k:solve(x[:m,idx],y[:m],x[i-62:i+6,idx]) for k,idx in [("B",slice(None)),("Down",slice(3,4))]}
            first=i
            last=q
        for key,v in preds.items():
            worst=max(worst,abs(v[i-first]-float(row[key])))
    assert worst<1e-6
    d=np.array([(float(g["B"])-float(g["y"]))**2-(float(g["Down"])-float(g["y"]))**2 for g in z])
    rng=np.random.default_rng(20261214)
    count=0
    for sub in np.array_split(rng.integers(len(z),size=(19999,math.ceil(len(z)/20))),100):
        ix=((sub[:,:,None]+np.arange(20))%len(z)).reshape(len(sub),-1)[:,:len(z)]
        count+=int((d[ix].mean(axis=1)>=2*d.mean()).sum())
    prob=(count+1)/20000
    ref=json.loads(Path("r10/results.json").read_bytes())
    assert ref["p"]==prob and ref["status"]=="REJECTED"
    return dict(verified=len(z),max_error=float(worst),bootstrap_p=prob)

if __name__=="__main__":
    report=check(sys.argv[1])
    print(report)
    Path("r10/self_review.json").write_text(json.dumps(report,indent=2)+"\n")
