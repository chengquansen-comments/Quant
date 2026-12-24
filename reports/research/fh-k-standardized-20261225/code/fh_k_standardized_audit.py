"""Post-hoc withdrawal audit. No additional signal, fit or parameter selection."""
from pathlib import Path
import numpy as np
import json
from tools.soxs_template import fh_k_standardized as z, fh_k_standardized_r1 as fixed
r,x=z.r,z.x
OUT=z.OUT.with_name("fh-k-standardized-audit_20261225")
save=z.clone(r.write_csv,ROOT=OUT)
VERSION="1.0.0"
BRANCHES={"S117":["guard","trend","size","time"],"G":["guard","same","full"]}

def read_fit():
    sig=x.load()
    with np.load(fixed.OUT/"scores.npz") as f:
        for b in z.BOOKS:
            for s in x.symbols(b):
                prefix=f"{b}-{s}-"
                off=int(f[prefix+"offset"])
                for name in z.ARMS:
                    if prefix+name in f:
                        sig.predict[b,s,name]=np.vstack([np.full((off,6),np.nan),f[prefix+name]])
    return sig

def audit(sig):
    dates=r.metals.ds
    cuts={"2026-05":(dates.index("2026-05-01"),dates.index("2026-06-01"))}
    for year in sorted(set(day[:4] for day in dates[:-1])):
        ids=[j for j,t in enumerate(dates[:-1]) if t.startswith(year)]
        cuts[year]=(ids[0],ids[-1]+1)
    perday,segments=[],[]
    stress=[]
    half=z.partial_engine()
    for book,arms in BRANCHES.items():
        for cost in z.COSTS:
            data={}
            with np.load(fixed.OUT/f"{book}_{cost}.npz") as f:
                ref=f["test"][:,:,0]
            for k in arms:
                y=x.play(book,k,cost,sig,trace=True)
                v=y["nav"]
                np.testing.assert_array_equal(v,ref[:,z.ARMS.index(k)])
                if book=="S117" and k=="trend":
                    for mode in ("delay","maker","half"):
                        path=half(book,k,cost,sig) if mode=="half" else x.play(book,k,cost,sig,mode=mode)
                        data["stress-"+mode]=path["nav"]
                        stress.append(dict(cost=cost,mode=mode,**r.metrics(path,dates)))
                for section,(i,j) in cuts.items():
                    masked=x.play(book,k,cost,sig,omit=(i,j))["nav"]
                    np.testing.assert_array_equal(masked[:i+1],v[:i+1])
                    data[k+"-"+section]=masked
                    metrics=z.gate.engine.nav_stats(masked,dates)
                    segments.append(dict(book=book,cost=cost,arm=k,section=section,start=dates[i],end=dates[j],
                        cagr=metrics["cagr"],dd=metrics["drawdown"],vs_base=1e4*np.log(masked[-1]/ref[-1,0])))
                if book=="S117" and k not in ("guard","trend"):
                    continue
                for i,q in enumerate(y["decisions"]):
                    if not q["dk"]:
                        continue
                    veto=x.play(book,k,cost,sig,omit=(i,i+1))["nav"]
                    np.testing.assert_array_equal(veto[:i+1],v[:i+1])
                    data[k+"-"+str(i)]=veto
                    stats=z.gate.engine.nav_stats(veto,dates)
                    perday.append(dict(book=book,cost=cost,arm=k,day=dates[i],ix=i,side=q["side"],dk=q["dk"],
                        first=1e4*np.log(v[i+1]/veto[i+1]),six=1e4*np.log(v[i+6]/veto[i+6]) if i+6<len(v) else None,
                        end=1e4*np.log(v[-1]/veto[-1]),veto_cagr=stats["cagr"],veto_dd=stats["drawdown"]))
                print(book,cost,k,len(perday),flush=True)
            r.short.store(OUT/f"{book}_{cost}.npz",**data)
    save("withdrawals.csv",perday)
    save("segments.csv",segments)
    return dict(steps=len(perday),segments=len(segments),trend_stress=stress)

def main():
    OUT.mkdir(exist_ok=True)
    with r.catalog.catalog_lock(OUT):
        if (OUT/"results.json").exists():
            print(r.parent.verify(OUT))
            return
        assert not (OUT/"failed_run.json").exists()
        source=r.parent.verify(fixed.OUT)
        sig=read_fit()
        spec=json.loads((fixed.OUT/"protocol.json").read_bytes())
        assert "2026-05-01" in r.metals.ds and "2026-06-01" in r.metals.ds
        plan=dict(strategy_id="FH-K-ZT-VETO",strategy_version=VERSION,orders_enabled=False,
           variants=["FH-K-ZT-VETO-"+b+"-"+k+"@"+VERSION for b,arms in BRANCHES.items() for k in arms],
           **{k:spec[k] for k in ("windows","execution","capital","costs","baseline")},
           data_visibility=dict(parent=source,mode="posthoc_development",code=r.parent.sha(Path(__file__))),
           parameters=dict(branches=BRANCHES,segments="Veto extra actions by calendar year and previously flagged May 2026. Single action veto on SOXS guard and trend, G guard/same/full. Parent actions continue; initial inventory retained. SOXS trend only also gets prior delay, maker and half stresses."),
           scoring="Incremental terminal log wealth, six-session paired effects, retained CAGR/DD. All interventions nonadditive. No fitting.")
        r.write_frozen(OUT/"protocol.json",r.clean(plan))
        try:
            result=audit(sig)
            r.short.finish(OUT,result,r.parent.sha(Path(__file__)))
            print(r.parent.verify(OUT))
        except Exception as err:
            if not (OUT/"results.json").exists():
                r.write_frozen(OUT/"failed_run.json",dict(strategy_id=plan["strategy_id"],strategy_version=VERSION,error=str(err)[:400]))
            raise

if __name__=="__main__":
    main()
