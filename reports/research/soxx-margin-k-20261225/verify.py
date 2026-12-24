"""Public reranking of the archived SOXX parameter set. Needs Python 3.10+, NumPy; --all also Go."""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import json,csv,os,subprocess,sys,struct
import numpy as np

ROOT=Path(__file__).resolve().parent
def obj(name):
    return json.loads((ROOT/name).read_bytes())
def read(name):
    with (ROOT/name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))
def near(x,y):
    np.testing.assert_allclose(x,y,rtol=1e-6,atol=1e-8)
def independent(v,u,d,fee,rate,rule):
    # Normalize cash and inventory at each close. Reconcile the day by P&L, not cash subtraction.
    nav=peak=1.
    weight=1.
    worst=borrow=fees=0.
    exit_day=0
    highest=1.
    scale=0.
    last_k=0.
    for j,(gap,day,low,elapsed,step) in enumerate(v,1):
        interest=max(0.,weight-1)*rate*elapsed/365
        borrow+=nav*interest
        before=weight*gap
        mark=1.+weight*(gap-1.)-interest
        if mark<=0:return 0.,1.,j,0,highest,borrow,fees
        scale=max(scale,before/mark)
        request=-(u if step>0 else d)*step*before
        raw=max(0.,before+request)
        if raw>3*(mark-abs(raw-before)*fee):
            if before<=3*mark:
                raw=3*(mark+before*fee)/(1+3*fee)
            elif rule=="strict":
                raw=max(0.,3*(mark-before*fee)/(1-3*fee))
            else:
                raw=min(before,raw)
        if weight==0:
            raw=0.
        charge=fee*abs(raw-before)
        opened=mark-charge
        trough=opened+raw*(low-1)
        if trough<=0:return 0.,1.,j,0,highest,borrow,fees+nav*charge
        highest=max(highest,raw/opened)
        scale=max(scale,raw*low/trough)
        multiplier=opened+raw*(day-1)
        fees+=nav*charge
        weight=raw*day/multiplier
        nav*=multiplier
        peak=max(peak,nav)
        worst=max(worst,1.-nav/peak)
        if raw==0 and not exit_day:exit_day=j
    return nav,worst,0,exit_day,highest,borrow,fees

def rerun(exe,arr,pairs,fee,apr,num):
    bars=arr.copy()
    bars[:,3]*=apr/365
    packet=struct.pack("<IIdd",len(bars),len(pairs),fee,3.)+bars.astype("<f8").tobytes()+(pairs.astype("<f8")/100).tobytes()
    z=subprocess.run([str(exe)],input=packet,stdout=subprocess.PIPE,check=True)
    return np.frombuffer(z.stdout,"<f8").reshape(len(pairs),num,6)
def main():
    for k,h in obj("manifest.json")["sha256"].items():
        assert sha256((ROOT/k).read_bytes()).hexdigest()==h,k
    for stage in ("grid","replay","cap"):
        outcome=obj(stage+"/results.json")
        assert outcome["protocol_sha256"]==sha256((ROOT/stage/"protocol.json").read_bytes()).hexdigest()
        for n,digest in outcome["artifacts_sha256"].items():
            if n.endswith(".csv"):assert digest==sha256((ROOT/stage/n).read_bytes()).hexdigest()
    spec=obj("grid/protocol.json")
    results=obj("grid/results.json")["results"]
    cap=obj("cap/results.json")["results"]
    profiles=read("replay/metrics.csv")
    filtered=read("cap/metrics.csv")
    src=np.load(ROOT/"evidence.npz")
    ar=src["market"]
    dt=src["days"]
    total=first=full=0
    with TemporaryDirectory() as tmp:
        if "--all" in sys.argv:
            binaries=[]
            for k in ("soxx_margin_eval","soxx_cap_check"):
                dest=Path(tmp)/(k+(".exe" if os.name=="nt" else ""))
                subprocess.run(["go","build","-o",str(dest),str(ROOT/"code"/k/"main.go")],env=dict(os.environ,GOPROXY="off",GOSUMDB="off"),check=True)
                binaries.append(dest)
        for name,(start,end) in spec["windows"].items():
            v=ar[(dt>start)&(dt<=end)].copy()
            v[0,4]=0.
            selected=[x for x in profiles if x["period"]==name and x["scenario"] in ("main","stress") and x["arm"] in ("best","surviving_position","positive","bound10","bound40")]
            selected+=[x for x in filtered if x["period"]==name and x["scenario"] in ("main","stress") and x["arm"] in ("best","no_flat","nonnegative","eligible_both")]
            for x in selected:
                y=independent(v,float(x["ku"]),float(x["kd"]),*spec["costs"][x["scenario"]],x.get("rule","buys"))
                near([y[0],y[1],y[4],y[5]*1e5,y[6]*1e5],[float(x[k]) for k in ("ending","drawdown","max_open","interest","fees")])
                total+=1
            if "--all" not in sys.argv: continue
            points=src[name+"-pairs"]
            old=points[src[name+"-first"]]
            output=rerun(binaries[0],v,old,.001,.05,2)
            for j,rule in enumerate(("strict","buys")):
                a=results[name][rule]
                y=output[:,j]
                assert int((y[:,2]>0).sum())==a["ruined"]
                near(y[a["indices"]["best"],0],max(y[:,0]))
            first+=len(old)
            post=rerun(binaries[1],v,points,.001,.05,1)[:,0]
            valid=post[:,2]==0
            assert int(valid.sum())==cap[name]["eligible"]
            near(post[cap[name]["picks"]["best"],0],max(post[valid,0]))
            other=rerun(binaries[1],v,points,.003,.08,1)[:,0]
            both=valid&(other[:,2]==0)
            near(post[cap[name]["picks"]["eligible_both"],0],max(post[both,0]))
            full+=len(points)
            print(name,len(old),len(points),flush=True)
    print("PASS independent paths / opening grid / observed grid",total,first,full)
if __name__=="__main__":
    main()
