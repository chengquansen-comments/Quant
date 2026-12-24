"""Boundary diagnostic for the signed SOXX fixed-K study. Reuses the original path."""
import json
import numpy as np
from tools.soxs_template import soxx_fixed_k as s
from tools.soxs_template import fh_k_marginal as audit
ROOT=s.ROOT.with_name("soxx-fixed-k-boundary_20261225")
VER="1.0.0"
def save(name,rows):
    import csv,io
    buf=io.StringIO(newline="")
    wr=csv.DictWriter(buf,list(dict.fromkeys(k for row in rows for k in row)))
    wr.writeheader()
    wr.writerows(rows)
    s.atomic_write(ROOT/name,buf.getvalue().encode("utf-8-sig"))
def store(name,fields):
    import io
    b=io.BytesIO()
    np.savez_compressed(b,**fields)
    s.atomic_write(ROOT/name,b.getvalue())
def batch(p,w):
    return np.vstack([s.sim(p[i:i+12000],w,s.COSTS["main"]) for i in range(0,len(p),12000)])
TAIL=[50,60,75,100,150,200,300,500,750,1000,2500,5000,10000,100000]
def limits(p):
    radius=np.max(abs(p),axis=1)
    return {"bound20":radius<=2000,"bound40":radius<=4000,"outer":radius<=10000000,"positive":p.min(1)>=0}
def extra(w,initial):
    tail=np.array(TAIL)*100
    axis=np.r_[-tail[::-1],np.arange(-4000,4001,25),tail]
    p=np.column_stack((np.repeat(axis,len(axis)),np.tile(axis,len(axis))))
    v=batch(p,w)
    p=np.vstack([initial[:,:2].astype(int),p])
    v=np.vstack([initial[:,2:4],v])
    for repeat in range(4):
        pieces=[]
        for key,ok in limits(p).items():
            for _ in range(4):
                i=s.best(p,v[:,0],ok)
                if i is None:
                    break
                center=p[i]
                width=np.maximum(25,np.ceil(np.maximum(abs(center)-3000,0)/3)).astype(int)
                jump=np.maximum(1,np.ceil(width/(5**(repeat+1))).astype(int))
                pieces.append(center+s.grid(-6,6,1)*jump)
                ok=ok&(np.max(abs(p-center)/width,axis=1)>1.)
        add=np.unique(np.clip(np.vstack(pieces),-10000000,10000000),axis=0)
        p=np.vstack([p,add])
        v=np.vstack([v,batch(add,w)])
    unique,ix=np.unique(p,axis=0,return_index=True)
    v=v[ix]
    best={k:s.best(unique,v[:,0],mask) for k,mask in limits(unique).items()}
    return np.column_stack((unique,v)),best

def run():
    ROOT.mkdir(exist_ok=True)
    with s.catalog.catalog_lock(ROOT):
        if (ROOT/"results.json").exists():
            print(audit.verify(ROOT))
            return
        assert not (ROOT/"failed_run.json").exists()
        parent=audit.verify(s.ROOT)
        assert parent=="f68fb9edbfaf7a6fca6fe55ddb5596cd26d863fa14959051f0c5bc587feeee87"
        m=s.data()
        p=s.frozen(m)
        p.update(strategy_id="SOXX-FIXED-K-BOUNDARY",strategy_version=VER,
           parent=parent,code=s.sha(s.Path(__file__)),
           classification="Post-hoc bounded sensitivity. Several primary fits touched +/-10, and the old +/-20 grid was coarser. No independent validation.",
           search="Include every previous tested point, [-40,40] by .25 plus thin tail probes of both signs. 4 fixed refinement passes over top 4 separated seeds of each bound. Grid below +/-40 refined to .01. Tail coordinates exploratory stress only. No further search.",
           tail=TAIL,criteria="Same primary objective: main cost terminal wealth. At +/-20, +/-40, tail and nonnegative. Stress, delay, half fills and prior year transfer for the same pairs. Record liquidation and weights. Also locked early-to-late and 2017-2026 stitched fixed K annual returns.")
        s.write_frozen(ROOT/"protocol.json",s.clean(p))
        print("frozen",s.sha(ROOT/"protocol.json"),flush=True)
        try:
            results,indices,winners={},{},{}
            with np.load(s.ROOT/"grid.npz") as src:
                for name,(start,end) in m[4].items():
                    arr,ix=extra(s.window(m,start,end),src[name])
                    results[name]=arr
                    indices[name]=ix
                    winners[name]={k:arr[j,:2]/100 for k,j in ix.items()}
                    print(name,{k:tuple(a.tolist()) for k,a in winners[name].items()},round(arr[ix["outer"],2],6),flush=True)
            store("grid.npz",results)
            rows=[]
            curves={}
            annual=[]
            for name,(start,end) in m[4].items():
                w=s.window(m,start,end)
                dates=w[0]
                curves[name+"_dates"]=np.asarray(dates)
                cases=winners[name].copy()
                if name.isdigit() and int(name)>2016:
                    for arm in ("bound20","bound40","outer"):
                        cases["prev_"+arm]=winners[str(int(name)-1)][arm]
                for c,fee in s.COSTS.items():
                    for arm,(up,down) in cases.items():
                        modes=["normal","delay","half","up","down"] if arm in ("bound20","bound40","outer") else ["normal"]
                        for mode in modes:
                            ku,kd=(0. if mode=="down" else up),(0. if mode=="up" else down)
                            a=s.path(w,ku,kd,fee,delay=2 if mode=="delay" else 1,fill=.5 if mode=="half" else 1.)
                            if c=="main" and mode=="normal" and arm in indices[name]:
                                np.testing.assert_allclose(a[-1,0],results[name][indices[name][arm],2],rtol=1.e-10)
                            zero=np.flatnonzero(a[:,1]==0)
                            rows.append(dict(period=name,arm=arm,cost=c,mode=mode,ku=ku,kd=kd,version=s.tag(ku,kd),
                                 zero_date=dates[zero[0]] if len(zero) else "",**s.describe(w,a)))
                            curves[f"{name}_{c}_{arm}_{mode}"]=a
                if name in ("trailing10","full10"):
                    for arm in ("bound20","bound40","outer"):
                        up,down=cases[arm]
                        for c,fee in s.COSTS.items():
                            nav=curves[f"{name}_{c}_{arm}_normal"][:,0]
                            for year in sorted(set(t[:4] for t in dates[1:])):
                                ii=[i for i in range(1,len(dates)) if dates[i][:4]==year]
                                omit=s.path(w,up,down,fee,veto=year)
                                annual.append(dict(period=name,arm=arm,cost=c,year=year,year_return=nav[ii[-1]]/nav[ii[0]-1]-1,
                                   without_cagr=s.describe(w,omit)["cagr"],log_lift=np.log(nav[-1]/omit[-1,0])))
                                curves[f"{name}_{c}_{arm}_omit_{year}"]=omit[:,0]
            for run,start in (("walk","2016-12-30"),("locked","2020-12-31")):
                w=s.window(m,start,m[0][-1])
                curves[run+"_dates"]=np.asarray(w[0])
                for arm in ("bound20","bound40","outer"):
                    for c,fee in s.COSTS.items():
                        schedule={str(y):winners[str(y-1)][arm] for y in range(2017,2027)}
                        up,down=winners["train"][arm] if run=="locked" else (0.,0.)
                        a=s.path(w,up,down,fee,schedule=schedule if run=="walk" else None)
                        curves[f"{run}_{c}_{arm}_normal"]=a
                        rows.append(dict(period=run,arm=arm,cost=c,mode="normal",ku=up if run=="locked" else None,
                              kd=down if run=="locked" else None,version=s.tag(up,down) if run=="locked" else f"SOXX-PREVIOUS-YEAR-{arm}@{VER}",**s.describe(w,a)))
            store("paths.npz",curves)
            save("metrics.csv",rows)
            save("annual.csv",annual)
            import tools.soxs_template.z6_k84_r3 as writer
            writer.finish(ROOT,s.clean(dict(picks=indices,winners=winners,scanned=sum(len(a) for a in results.values()),
                         profiles=len(rows),annual=len(annual))),code=s.sha(s.Path(__file__)))
            print(audit.verify(ROOT))
        except Exception as err:
            if not (ROOT/"results.json").exists():
                s.write_frozen(ROOT/"failed_run.json",dict(strategy_id=p["strategy_id"],strategy_version=VER,error=str(err)[:350]))
            raise
if __name__=="__main__":
    run()
