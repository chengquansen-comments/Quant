"""Resume using the verified score archive. S4 and S117 are both SOXS accounting."""
from pathlib import Path
import numpy as np
import json
from tools.soxs_template import fh_k_soxx_r1 as base
r=base.r
OUT=base.OUT.with_name("fh-k-soxx-r2_20261225")
clone=base.clone
save=clone(base.save,ROOT=OUT)

def main():
    OUT.mkdir(exist_ok=True)
    with r.catalog.catalog_lock(OUT):
        if (OUT/"results.json").exists():
            print(r.parent.verify(OUT))
            return
        assert not (OUT/"failed_run.json").exists()
        sig=base.setup()
        spec=base.protocol(sig)
        assert r.clean(spec)==json.loads((base.OUT/"protocol.json").read_bytes())
        spec.update(audit_revision="1.0.2",resume="S4 and S117 share the short accounting validator. Regenerate pulses and scores; require identical arrays before running both ledgers.",
            second={f:r.parent.sha(base.OUT/f) for f in ("failed_run.json","protocol.json","learn.npz")},
            runner=r.parent.sha(Path(__file__)))
        r.write_frozen(OUT/"protocol.json",r.clean(spec))
        print("frozen",r.parent.sha(OUT/"protocol.json"),flush=True)
        try:
            measurements=clone(base.diagnostics,save=save)(sig)
            arrays={}
            for b in base.BOOKS:
                base.prepare(b,sig,arrays)
            with np.load(base.OUT/"learn.npz") as prior:
                assert set(prior)==set(arrays)
                for k in prior:
                    np.testing.assert_array_equal(prior[k],arrays[k])
            r.short.store(OUT/"learn.npz",**arrays)
            count=clone(base.surfaces,save=save)(sig,arrays)
            short=base.x.proxy(base.ki,check_tape=lambda b,y,ds:base.ki.check_tape("S117",y,ds))
            paths,stats,tests=clone(base.matrix,save=save,OUT=OUT,ki=short)(sig)
            results={}
            vetos=[]
            for b in base.BOOKS:
                sel=base.selection(b,paths)
                check=clone(base.p.compare,replay=base.play,OUT=OUT)
                results[b]=dict(selection=sel,**{ref:check(b,paths,stats,sig,ref,sel) for ref in ("parent","native")})
                vetos+=clone(base.removals,OUT=OUT)(b,sig,paths)
            save("veto.csv",vetos)
            r.short.finish(OUT,r.clean(dict(paths=len(stats),reconstruction=measurements,tests=results,
                    accounting=tests,opportunities=count,withdrawals=len(vetos))),r.parent.sha(Path(__file__)))
            print(r.parent.verify(OUT))
        except Exception as err:
            if not (OUT/"results.json").exists():
                r.write_frozen(OUT/"failed_run.json",dict(strategy_id=spec["strategy_id"],strategy_version=base.VERSION,
                    error=str(err)[:500],protocol_sha256=r.parent.sha(OUT/"protocol.json")))
            raise

if __name__=="__main__":
    main()
