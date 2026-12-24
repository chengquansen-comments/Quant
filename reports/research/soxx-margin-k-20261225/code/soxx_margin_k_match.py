"""Post-hoc mean exposure attribution for the cap-screened ledger, no strategy selection."""
from pathlib import Path
import json
import numpy as np
from tools.soxs_template import soxx_margin_k_cap as cap
r,s,c=cap.replay,cap.s,cap.core
ROOT=s.ROOT.with_name("soxx-3x-attribution_20261225")
def main():
    ROOT.mkdir(exist_ok=True)
    with s.catalog.catalog_lock(ROOT):
        if (ROOT/"results.json").exists():
            print(c.previous.b.audit.verify(ROOT))
            return
        assert not (ROOT/"failed_run.json").exists()
        parent=c.previous.b.audit.verify(cap.ROOT)
        assert parent=="a2ce0b80340adb4d1f6fe4039cab5aef684d410ab3d61ccb2cc9f4f47e4b284d"
        m=s.data()
        p=json.loads((cap.ROOT/"protocol.json").read_bytes())
        p.update(strategy_id="SOXX-M3-ATTRIBUTION",parent=parent,code=s.sha(Path(__file__)),
                 variants=["SOXX-EQUAL-OPEN-{period}-{arm}-{cost}@1.0.0","SOXX-M3-buys-U+0.00-D+3.00@1.0.0"],
                 scoring="Matched exposure reference only. For each decade winner and dual-cost survivor, choose a constant opening exposure which reproduces average close exposure ex post. Respect identical financing, opening, fee, zero-equity and eligibility rules. Replay one additional gap/liquidation example from prior grid K=0/3 for mechanics only.")
        s.write_frozen(ROOT/"protocol.json",s.clean(p))
        try:
            res=json.loads((cap.ROOT/"results.json").read_bytes())["results"]
            rows=[]
            navs={}
            for name in ("trailing10","full10"):
                w=s.window(m,*m[4][name])
                for k in ("best","eligible_both"):
                    for cost,terms in c.TERMS.items():
                        original=r.run(w,*res[name]["pairs"][k],"buys",*terms)
                        goal=original[0][:-1,1].mean()
                        lo,hi=0.,3.
                        for _ in range(34):
                            amt=(lo+hi)*.5
                            test=r.run(w,0.,0.,"buys",*terms,target=amt)
                            if test[0][:-1,1].mean()<goal:lo=amt
                            else:hi=amt
                        assert abs(test[0][:-1,1].mean()-goal)<1e-8
                        peak,hit=cap.marks(test)
                        version=f"SOXX-EQUAL-OPEN-{name}-{k}-{cost}@1.0.0"
                        rows.append(dict(period=name,arm=k,cost=cost,version=version,original_mean=goal,open_target=amt,observed_peak=peak,
                                  breach=w[0][hit] if hit else "",**r.summary(w,test)))
                        navs[version]=test[0][:,0]
            w=s.window(m,*m[4]["trailing10"])
            y=r.run(w,0.,3.,"buys")
            assert y[1]
            pk,hit=cap.marks(y)
            origin=np.flatnonzero(y[0][:y[1],1]>3+1.e-8)
            detail=dict(ruin_date=w[0][y[1]],phase=y[3],first_close_excess=w[0][origin[0]],
                       peak_before_ruin=max(y[0][:y[1],1]),prior_close_multiple=y[0][y[1]-1,1])
            c.writer.save(ROOT,"matched.csv",rows)
            c.writer.store(ROOT/"matched.npz",**navs)
            c.writer.finish(ROOT,s.clean(detail),code=s.sha(Path(__file__)))
            print(c.previous.b.audit.verify(ROOT),detail)
        except Exception as exc:
            if not (ROOT/"results.json").exists():
                s.write_frozen(ROOT/"failed_run.json",dict(strategy_id=p["strategy_id"],strategy_version="1.0.0",error=str(exc)[:300]))
            raise
if __name__=="__main__":main()
