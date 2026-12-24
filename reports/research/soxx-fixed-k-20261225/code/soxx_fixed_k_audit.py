"""Read-only diagnostics for already selected pairs. No new signal or fitting."""
import json
import numpy as np
from tools.soxs_template import soxx_fixed_k_boundary as b
s=b.s
OUT=s.ROOT.with_name("soxx-fixed-k-audit_20261225")
VER="1.0.0"

def run():
    OUT.mkdir(exist_ok=True)
    with s.catalog.catalog_lock(OUT):
        if (OUT/"results.json").exists():
            print(b.audit.verify(OUT))
            return
        assert not (OUT/"failed_run.json").exists()
        parents=[b.audit.verify(d) for d in (s.ROOT,b.ROOT)]
        assert parents==["f68fb9edbfaf7a6fca6fe55ddb5596cd26d863fa14959051f0c5bc587feeee87","3b28891c8865aeb2e36bfca3cc03510c2ec580184c19bc845fe5c4fb83d3fcc4"]
        m=s.data()
        p=s.frozen(m)
        p.update(strategy_id="SOXX-FIXED-K-AUDIT",strategy_version=VER,parents=parents,code=s.sha(s.Path(__file__)),
            diagnostic="Post-hoc: original tested domain only, report highest wealth excluding complete liquidation by exact closing signal. Compare primary at +/-1% and 5% (rounded .01), matched average exposure passive SOXX with cash, no new signal. No selection from neighbors.",
            variants=dict(names=p["variants"]["naming"],cash="SOXX-PASSIVE-EQUAL-{period}-{cost}@1.0.0"))
        s.write_frozen(OUT/"protocol.json",s.clean(p))
        try:
            rows=[]
            curves={}
            checks=[]
            results=json.loads((b.ROOT/'results.json').read_bytes())['results']
            with np.load(b.ROOT/"grid.npz") as grid,np.load(b.ROOT/"paths.npz") as paths:
                for name,(start,end) in m[4].items():
                    w=s.window(m,start,end)
                    ds,c=w[:2]
                    change=np.diff(c)[:-1]/c[1:-1]
                    up_ceiling=1./max(change)
                    down_floor=1./min(change)
                    u,d=results["winners"][name]["outer"]
                    both=grid[name]
                    eligible=(both[:,0]<up_ceiling*100)&(both[:,1]>down_floor*100)
                    idx=s.best(both[:,:2],both[:,2],eligible)
                    uk,dk=both[idx,:2]/100
                    checks.append(dict(period=name,up_k=u,down_k=d,up_cliff=up_ceiling,down_cliff=down_floor,
                        up_day=ds[int(np.argmax(change))+1],down_day=ds[int(np.argmin(change))+1],positive_holding_index=idx))
                    for cost,rate in s.COSTS.items():
                        a=paths[f"{name}_{cost}_outer_normal"]
                        nav=a[:,0]
                        def record(key,ku,kd,values,version):
                            curves[f"{name}_{cost}_{key}"]=values[:,0]
                            rows.append(dict(period=name,cost=cost,arm=key,ku=ku,kd=kd,version=version,
                                   **s.describe(w,values),relative=values[-1,0]/nav[-1]-1))
                        live=s.path(w,uk,dk,rate)
                        assert min(live[:,1])>0
                        record("positive_holding",uk,dk,live,s.tag(uk,dk))
                        target=a[:-1,1].mean()
                        ls,rs=0.,1.
                        for _ in range(60):
                            x=(ls+rs)/2
                            y=x*c[:-1]/c[0]
                            if np.mean(y/(1.-x+y))<target:ls=x
                            else:rs=x
                        matched=s.path(w,0.,0.,rate,start=rs)
                        assert abs(matched[:-1,1].mean()-target)<1e-10
                        record("matched",0,0,matched,f"SOXX-PASSIVE-EQUAL-{name}-{cost}@{VER}")
                        for a1 in (-5,-1,0,1,5):
                            for a2 in (-5,-1,0,1,5):
                                pu,pd=round(u*(1.+a1/100),2),round(d*(1.+a2/100),2)
                                if (pu,pd)==(u,d):continue
                                record(f"u{a1}d{a2}",pu,pd,s.path(w,pu,pd,rate),s.tag(pu,pd))
            import tools.soxs_template.z6_k84_r3 as writer
            writer.save(OUT,"checks.csv",checks)
            writer.save(OUT,"metrics.csv",rows)
            writer.store(OUT/"audit.npz",**curves)
            writer.finish(OUT,dict(rows=len(rows),windows=len(checks)),code=s.sha(s.Path(__file__)))
            print(b.audit.verify(OUT))
        except Exception as err:
            if not (OUT/"results.json").exists():
                s.write_frozen(OUT/"failed_run.json",dict(strategy_id=p["strategy_id"],strategy_version=VER,error=str(err)[:350]))
            raise

if __name__=="__main__":
    run()
