"""Complete the six trend-only stresses specified in the original veto protocol."""
from pathlib import Path
import json
from tools.soxs_template import fh_k_standardized_audit_r1 as check
z,x,r=check.z,check.x,check.r
OUT=check.OUT.with_name("fh-k-standardized-stress_20261225")

def main():
    OUT.mkdir(exist_ok=True)
    with r.catalog.catalog_lock(OUT):
        if (OUT/"results.json").exists():
            print(r.parent.verify(OUT))
            return
        assert not (OUT/"failed_run.json").exists()
        spec=json.loads((check.OUT.with_name("fh-k-standardized-audit_20261225")/"protocol.json").read_bytes())
        protocol=dict(strategy_id="FH-K-ZT-EXECUTION",strategy_version="1.0.0",variants=[z.label("S117","trend")],
            data_visibility=dict(mode="posthoc_development",source=r.parent.verify(check.fixed.OUT),veto=r.parent.verify(check.OUT)),
            parameters={"modes":["delay","maker","half"],"reason":"Separate the six trend-only execution checks omitted in the veto retry; do not modify prior runs."},
            scoring="Same SOXS stress measures as main family, no additional selection",orders_enabled=False,
            **{k:spec[k] for k in ("execution","capital","baseline","windows","costs")})
        r.write_frozen(OUT/"protocol.json",r.clean(protocol))
        try:
            sig=check.read_fit()
            half=z.partial_engine()
            navs={}
            stats={}
            for cost in z.COSTS:
                for m in protocol["parameters"]["modes"]:
                    y=half("S117","trend",cost,sig) if m=="half" else x.play("S117","trend",cost,sig,mode=m)
                    navs[cost+"-"+m]=y["nav"]
                    stats[cost+"-"+m]=r.metrics(y,r.metals.ds)
                    print(cost,m,stats[cost+"-"+m]["cagr"])
            r.short.store(OUT/"trend.npz",**navs)
            r.short.finish(OUT,r.clean(stats),r.parent.sha(Path(__file__)))
            print(r.parent.verify(OUT))
        except Exception as err:
            if not (OUT/"results.json").exists():
                r.write_frozen(OUT/"failed_run.json",dict(strategy_id=protocol["strategy_id"],strategy_version="1.0.0",error=str(err)[:400]))
            raise
if __name__=="__main__":
    main()
