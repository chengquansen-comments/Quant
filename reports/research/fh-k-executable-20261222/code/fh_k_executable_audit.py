"""Post-hoc falsification only. Restore mother action at one origin and rerun to end."""
import json
from pathlib import Path
import numpy as np
from tools.soxs_template import fh_k_executable as x
r,gate=x.r,x.gate
OUT=x.OUT.with_name("fh-k-executable-audit_20261222")
save=x.clone(r.write_csv,ROOT=OUT)
VERSION="1.0.0"
def stored():
    sig=x.load()
    with np.load(x.OUT/"labels_scores.npz") as z:
        for b in x.BOOKS:
            for s in x.symbols(b):
                prefix=b+"-"+s+"-"
                offset=int(z[prefix+"offset"])
                for k in x.SCORE_KEYS:
                    sig.predict[b,s,k]=np.vstack([np.full((offset,6),np.nan),z[prefix+k]])
    return sig

def run(sig):
    days=r.metals.ds
    decisions=[]
    checks=[]
    curves={}
    for b,arms in [("S117",["guard","time","fall"]),("G",["guard"])]:
        for c in x.COSTS:
            with np.load(x.OUT/f"{b}_{c}.npz") as z:
                saved=z["test"][:,:,0]
            for k in arms:
                key=b+"-"+c+"-"+k
                path=x.play(b,k,c,sig,trace=True)
                v=path["nav"]
                np.testing.assert_array_equal(v,saved[:,x.ARMS.index(k)])
                parent=saved[:,0]
                pulses=[]
                for i,row in enumerate(path["decisions"]):
                    if not row["dk"]:
                        continue
                    # Re-execute decisions after a one-date veto, including staging state.
                    alt=x.play(b,k,c,sig,omit=(i,i+1))["nav"]
                    np.testing.assert_array_equal(alt[:i+1],v[:i+1])
                    gap=1.e4*np.log(v/alt)
                    decisions.append(dict(book=b,cost=c,arm=k,day=days[i],i=i,dk=row["dk"],side=row["side"],
                            score=row["score"],first=gap[i+1],six=gap[i+6] if i+6<len(v) else None,
                            terminal=gap[-1],without_CAGR=gate.engine.nav_stats(alt,days)["cagr"]))
                    pulses.append(alt)
                curves[key+"-pulses"]=np.stack(pulses)
                print(key,len(pulses),flush=True)
                if k=="guard":
                    continue
                blocks={}
                omit={}
                for i,j in r.metals.first.spans:
                    alt=x.play(b,k,c,sig,omit=(i,j))["nav"]
                    curves[key+"-drop-"+days[i]]=alt
                    d=np.log(v[j]/parent[j])-np.log(v[i]/parent[i])
                    blocks[days[i]]=d if abs(d)>1.e-11 else 0.
                    omit[days[i]]=gate.engine.nav_stats(alt,days)
                stress={}
                for m in ("delay","maker"):
                    nav=x.play(b,k,c,sig,mode=m)["nav"]
                    curves[key+"-"+m]=nav
                    stress[m]=gate.engine.nav_stats(nav,days)
                checks.append(dict(cost=c,arm=k,concentration=gate.concentration(blocks),blocks=blocks,
                          omit=omit,stress=stress,windows={str(n)+suffix:gate.windows(days,v,parent,n,suffix=="tail")
                                 for n in (126,252) for suffix in ("head","tail")}))
    save("withdrawals.csv",decisions)
    r.short.store(OUT/"withdrawals.npz",**curves)
    return dict(withdrawals=len(decisions),checks=checks)

def main():
    OUT.mkdir(exist_ok=True)
    with r.catalog.catalog_lock(OUT):
        if (OUT/"results.json").exists():
            print(r.parent.verify(OUT))
            return
        assert not (OUT/"failed_run.json").exists()
        digest=r.parent.verify(x.OUT)
        assert digest=="10de13b827b85b425bdf18615d0dd81d42bf83424473f8bdaca967c4d2c1fffd"
        spec=json.loads((x.OUT/"protocol.json").read_bytes())
        protocol=dict(strategy_id="FH-K-EXECUTABLE-AUDIT",strategy_version=VERSION,orders_enabled=False,
              baseline=spec["baseline"],variants=["FH-KE-VETO-"+s+"@"+VERSION for s in ("S117-guard","S117-time","S117-fall","G-guard")],
              execution=spec["execution"],capital=spec["capital"],costs=spec["costs"],windows=spec["windows"],
              data_visibility=dict(parent=digest,mode="posthoc_development",code=r.parent.sha(Path(__file__))),
              parameters=dict(events=spec["parameters"]["events"],candidates="Existing SOXS guard, time, fall; metal cash guard only. Drop one actual nonzero correction at a time. Full path next open. No new K. Test 13 block removals, delay and maker for time and fall after seeing scores."),
              scoring="Decision lift at 1 and 6 days and end relative to dropping the correction; no addition of overlapping interventions. No promotion or parameter tuning.")
        r.write_frozen(OUT/"protocol.json",r.clean(protocol))
        print("frozen",r.parent.sha(OUT/"protocol.json"),flush=True)
        try:
            value=run(stored())
            r.short.finish(OUT,r.clean(value),r.parent.sha(Path(__file__)))
            print(r.parent.verify(OUT))
        except Exception as exc:
            if not (OUT/"results.json").exists():
                r.write_frozen(OUT/"failed_run.json",dict(strategy_id=protocol["strategy_id"],strategy_version=VERSION,error=str(exc)[:500]))
            raise

if __name__=="__main__":
    main()
