"""Independent value/cash replay. Python 3.10+ and NumPy. Add --all to rerank each search."""
from pathlib import Path
import csv,sys,hashlib,json
import numpy as np

ROOT=Path(__file__).resolve().parent
def read(key):
    with (ROOT/key).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))
def obj(path):
    return json.loads((ROOT/path).read_bytes())
def near(a,b):
    np.testing.assert_allclose(a,b,rtol=5e-8,atol=2e-8)

def replay(bars,pairs,rate=0.001,lag=1,fraction=1.,start=1.,yearly=None):
    # Values, not shares. Mark old inventory to opening, settle one ticket, then mark to close.
    u,d=pairs.T
    history=[]
    h=np.full(len(pairs),start,dtype=float)
    cash=1.-h
    peak=h+cash
    dd=0.
    ticket=[np.zeros(len(pairs)) for i in range(lag)]
    paid=np.zeros(len(pairs))
    turns=np.zeros(len(pairs))
    for i,(close,opening,year) in enumerate(bars):
        before=h+cash
        trade=np.maximum(-h,ticket.pop(0))*opening
        fill=np.minimum(trade,cash/(1+rate))*fraction
        paid+=abs(fill)*rate
        turns+=abs(fill)/before
        cash=np.maximum(0.,cash-fill-rate*abs(fill))
        h=np.maximum(0.,h*opening+fill)*close/opening
        nav=h+cash
        if len(pairs)==1:
            history.append(float(nav[0]))
        peak=np.maximum(peak,nav)
        dd=np.maximum(dd,1-nav/peak)
        kup,kdn=yearly[int(year)] if yearly and i+1<len(bars) else (u,d)
        if lag>1:
            ticket=[value*close for value in ticket]
        ticket.append(-np.where(close>1,kup,kdn)*h*(1.-1./close))
    return nav,dd,paid,turns,history

def main():
    for name,h in obj("manifest.json")["sha256"].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==h,name
    orig=obj("protocol.json")
    trial=obj("boundary/results.json")["results"]
    for f in ("","boundary/","audit/"):
        rec=obj(f+"results.json")
        assert rec["protocol_sha256"]==hashlib.sha256((ROOT/(f+"protocol.json")).read_bytes()).hexdigest()
        for k,v in rec["artifacts_sha256"].items():
            if k.endswith(".csv"):
                assert hashlib.sha256((ROOT/(f+k)).read_bytes()).hexdigest()==v
    daily=read("ratios.csv")
    pack=np.load(ROOT/"evidence.npz")
    checks=0
    total=0
    for name,dates in orig["windows"].items():
        bars=np.array([[float(q["close_ratio"]),float(q["open_ratio"]),int(q["day"][:4])] for q in daily if dates[0]<q["day"]<=dates[1]])
        for prefix in ("","boundary/"):
            entries=[v for v in read(prefix+"metrics.csv") if v["period"]==name]
            for v in entries:
                mode=v.get("mode","normal")
                x=np.array([[float(v["ku"]),float(v["kd"])]])
                lag=2 if mode=="delay" or v["arm"]=="delay" else 1
                frac=.5 if mode=="half" or v["arm"]=="half" else 1.
                if v["arm"].startswith("omit") or v["arm"]=="exposure_match":
                    continue
                ans=replay(bars,x,orig["costs"][v["cost"]],lag,frac)
                near([a[0] for a in ans[:4]],[float(v["ending"]),float(v["drawdown"]),float(v["fees"])/orig["capital"]["initial"],float(v["turnover"])])
                if prefix and v["arm"]=="outer" and mode=="normal" and v["cost"]=="main":
                    near(ans[4],pack[name+"_nav"][1:])
                checks+=1
        if "--all" in sys.argv:
            grid=pack[name+"_pairs"]
            best=-np.inf
            for start in range(0,len(grid),12000):
                ans=replay(bars,grid[start:start+12000].astype(float)/100.)[0]
                best=max(best,ans.max())
            near(best,pack[name+"_nav"][-1])
            total+=len(grid)
            if trial["winners"][name]["outer"]!=[0.,0.]:
                near(np.array(trial["winners"][name]["outer"]),grid[trial["picks"][name]["outer"]]/100.)
            print(name,len(grid),best,flush=True)
    for kind,date in (("walk","2016-12-30"),("locked","2020-12-31")):
        window=np.array([[float(q["close_ratio"]),float(q["open_ratio"]),int(q["day"][:4])] for q in daily if q["day"]>date])
        for v in read("boundary/metrics.csv"):
            if v["period"]!=kind:continue
            k=v["arm"]
            pairs=np.array([trial["winners"]["train"][k]])
            schedule={y:trial["winners"][str(y-1)][k] for y in range(2017,2027)} if kind=="walk" else None
            result=replay(window,pairs,orig["costs"][v["cost"]],yearly=schedule)
            near([r[0] for r in result[:2]],[float(v["ending"]),float(v["drawdown"])])
            checks+=1
    print("PASS",checks,"selected path checks,",total,"main-cost candidates reranked")
if __name__=="__main__":
    main()
