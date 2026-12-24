"""Self-contained rerun of monthly accounts and the parameter continuity evidence (NumPy)."""
from pathlib import Path
from hashlib import sha256
import csv,json,sys
import numpy as np
D=Path(__file__).resolve().parent
def obj(key):
    return json.loads((D/key).read_bytes())
def read(key):
    with (D/key).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))
def near(x,y):
    np.testing.assert_allclose(x,y,atol=1e-8,rtol=1e-7)
def rerun(bars,pairs,rate=.001,apr=.05):
    # Capital in dollars. Track a buy/sell at each open and mark at each low and close.
    q=np.ones(len(pairs))
    cash=np.zeros(len(pairs))
    top=np.ones(len(pairs))
    dd=np.zeros(len(pairs))
    breach=np.zeros(len(pairs),bool)
    peak=np.ones(len(pairs))
    for gap,day,low,days,signal in bars:
        cash+=np.minimum(cash,0.)*(days/365*apr)
        q*=gap
        equity=q+cash
        peak=np.maximum(peak,q/np.maximum(equity,1.e-15))
        breach|=(equity<=0)|(peak>3+1.e-9)
        amount=np.maximum(-q,-q*signal*pairs[:,int(signal<0)])
        trade=np.minimum(amount,np.maximum(0.,(3*equity-q)/(1+3*rate)))
        cash-=trade+abs(trade)*rate
        q+=trade
        floor=q*low+cash
        peak=np.maximum(peak,q*low/np.maximum(floor,1.e-15))
        breach|=(floor<=0)|(peak>3+1.e-9)
        q*=day
        equity=q+cash
        top=np.maximum(top,equity)
        dd=np.maximum(dd,1-equity/top)
        q[breach]=0.
        cash[breach]=0.
    return equity*(~breach),dd,peak
def rank(x):
    return np.array([np.count_nonzero(x<j)+np.count_nonzero(x==j)*.5 for j in x])
def main():
    hashes=obj("manifest.json")["sha256"]
    for name,h in hashes.items():
        assert sha256((D/name).read_bytes()).hexdigest()==h,name
    for sub in ("","review/","support/"):
        results=obj(sub+"results.json")
        assert results["protocol_sha256"]==hashes[sub+"protocol.json"]
        assert results["audit_code"] in hashes.values()
        for name,h in results["artifacts_sha256"].items():
            assert hashes[sub+name]==h,name
    spec=obj("protocol.json")
    assert obj("review/protocol.json")["parent"]==hashes["results.json"]
    months=read("monthly.csv")
    primary=[q for q in months if q["arm"]=="best"]
    enhanced=read("support/common.csv")
    params=np.array([[float(q["ku"]),float(q["kd"])] for q in primary])
    inputs=read("ratios.csv")
    reranked=0
    with np.load(D/"panels.npz") as z:
        dates=z["months"].tolist()
        transfer=z["transfer"]
        panel=z["values"]
        axes=z["panel"]/100.
        base=z["grid"]
        if "--pooled" in sys.argv:
            union=np.vstack([base,np.unique(np.vstack([z[k] for k in dates]),axis=0)])
        for i,t in enumerate(dates):
            group=[q for q in months if q["month"]==t]
            assert [q['month'] for q in primary]==dates
            bars=np.array([[float(q[k]) for k in ("gap","day","low","elapsed","signal")] for q in inputs if q["month"]==t])
            assert bars[0,-1]==0
            v,dd,peak=rerun(bars,np.asarray([[float(q["ku"]),float(q["kd"])] for q in group]))
            for j,q in enumerate(group):
                if q["arm"]=="stress":
                    b=rerun(bars,np.array([[float(q["ku"]),float(q["kd"])]]),.003,.08)
                    actual=[values[0] for values in b]
                else:
                    actual=[v[j],dd[j],peak[j]]
                near(actual,[float(q[k]) for k in ("ending","drawdown","peak_multiple")])
            near(rerun(bars,params)[0],transfer[i,:,0])
            near(rerun(bars,axes)[0],panel[i])
            new=enhanced[i]
            assert new["month"]==t
            revised=rerun(bars,np.array([[float(new["ku"]),float(new["kd"])]]))
            near([q[0] for q in revised],[float(new[k]) for k in ("ending","drawdown","peak_multiple")])
            if "--all" in sys.argv or "--pooled" in sys.argv:
                points=(union if "--pooled" in sys.argv else np.vstack((base,z[t])))/100.
                best=max(rerun(bars,points[j:j+12000])[0].max() for j in range(0,len(points),12000))
                near(best,float((new if "--pooled" in sys.argv else primary[i])["ending"]))
                reranked+=len(points)
                if t.endswith("-12"):print(t,reranked,flush=True)
    for summary in read("review/summary.csv"):
        start,end=spec["windows"][summary["window"]]
        ids=[i for i,t in enumerate(dates) if start<=t<=end]
        for j,field in enumerate(("rank_up","rank_down")):
            v=params[ids,j]
            near(np.corrcoef(rank(v[:-1]),rank(v[1:]))[0,1],float(summary[field]))
        near_set=panel[ids]>=panel[ids].max(1,keepdims=True)-.005-1.e-11
        jaccard=np.sum(near_set[1:]&near_set[:-1],axis=1)/np.sum(near_set[1:]|near_set[:-1],axis=1)
        near(jaccard.mean(),float(summary["j05"]))
        v=transfer[ids[1:],ids[:-1]]
        assert sum(v[:,2]>0)==int(summary["over"])
        assert sum(v[:,0]>[1.+float(primary[i]["hold"])+1.e-11 for i in ids[1:]])==int(summary["active_wins"])
    print("PASS monthly winners, cross-month transfers, common grid, rank correlations, overlap",len(months),transfer.shape[:2],panel.shape,"additional grid",reranked)
if __name__=="__main__":
    main()
