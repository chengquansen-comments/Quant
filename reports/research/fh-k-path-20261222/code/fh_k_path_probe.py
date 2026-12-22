"""Post-hoc falsification of the local wealth interpolation, without new fitting."""
from pathlib import Path
import json
import numpy as np
from tools.soxs_template import fh_k_path as p

r=p.r
OUT=p.OUT.with_name("fh-k-path-probe_20261222")
VERSION="1.0.0"
save=p.clone(r.write_csv,ROOT=OUT)

def run(books,old):
    rows=r.short.read(p.OUT/"coefficients.csv")
    output=[]
    for b in ("S117","G"):
        base,pulse=p.short_engine(books["SOXS"]) if b=="S117" else p.metal_engine(old)
        for j,s in enumerate(["SOXS"] if b=="S117" else p.SYMS[1:]):
            m=books[s]
            dates={day:i for i,day in enumerate(m.days)}
            for q in rows:
                if q["symbol"]!=s or q["day"]<r.START or not q["plus6"]:
                    continue
                t=dates[q["day"]]
                for name in ("guard","vol"):
                    k=float(q[name])
                    y=float(q["plus6" if k>0 else "minus6"])
                    approx=1.e4*np.log1p(abs(k)*y)
                    actual=1.e4*np.log(pulse(t,j,k)[6]/base[t+6]) if k else 0.
                    assert q["latest"]<q["day"]
                    output.append(dict(arm=name,symbol=s,day=q["day"],side=q["side"],delta=k,
                           surrogate=approx,actual=actual,difference=actual-approx))
    save("pulse.csv",output)
    blocks=[]
    for b in p.BOOKS:
        for c in p.COSTS:
            with np.load(p.OUT/f"{b}_{c}.npz") as z:
                nav=z["test"][:,:,0]
                days=z["test_dates"]
            for arm in ("guard","rise","fall","vol")+(("pair","with_pair") if b!="S117" else ()):
                log=np.log(nav[:,p.FAM[b].index(arm)]/nav[:,0])
                for i,j in r.metals.first.spans:
                    blocks.append(dict(book=b,cost=c,arm=arm,start=days[i],end=days[j],bp=(log[j]-log[i])*1.e4))
    save("blocks.csv",blocks)
    match=r.short.read(p.OUT/"pairs.csv")
    checks=[]
    for s in p.SYMS:
        for sign in ("1","-1"):
            group=[x for x in match if x["symbol"]==s and x["side"]==sign]
            for name in ("contrast","continuation"):
                h=np.asarray([float(x["high_"+name]) for x in group])
                l=np.asarray([float(x["low_"+name]) for x in group])
                d=h-l
                years=np.unique([x[k+"_day"][:4] for x in group for k in ("high","low")])
                byyear=[np.mean([v for x,v in zip(group,d) if year not in (x["high_day"][:4],x["low_day"][:4])]) for year in years]
                checks.append(dict(symbol=s,side=sign,field=name,n=len(group),high=h.mean(),low=l.mean(),
                    difference=d.mean(),omit_abs_max=np.delete(d,np.argmax(abs(d))).mean(),year_min=min(byyear),
                    year_max=max(byyear),median_abs_ratio=np.median([float(x["ratio"])-1 for x in group])))
    save("matched_check.csv",checks)
    return dict(n=len(output),blocks=len(blocks),tests=len(checks))

def main():
    OUT.mkdir(exist_ok=True)
    with r.catalog.catalog_lock(OUT):
        if (OUT/"results.json").exists():
            print(r.parent.verify(OUT))
            return
        assert not (OUT/"failed_run.json").exists()
        source=r.parent.verify(p.OUT)
        assert source=="e849e874b9b9f4d899e1ecc049e36b1ec40a3ae43d7d2ec4fe17d506743298ea"
        prior=json.loads((p.OUT/"protocol.json").read_bytes())
        settings={key:prior[key] for key in ("capital","execution","baseline","windows")}
        protocol=dict(strategy_id="FH-K-PATH-PROBE",strategy_version=VERSION,**settings,orders_enabled=False,
           variants=["FH-KP-PULSE-"+s+"-"+k+"@"+VERSION for s in p.SYMS for k in ("guard","vol")],
           data_visibility=dict(parent=source,mode="posthoc_development",code=r.parent.sha(Path(__file__))),
           costs=prior["costs"],parameters=dict(scope="All primary origins with t+6 available on inherited long-history main-cost parent. Exactly one fitted pulse, no other signal change. Compare log wealth vs ex-post interpolation at actual u. Ratio separately, not in primary.",
              blocks="13 existing intervals vs parent from both-cost full paths. Compare ER strata, omit largest absolute paired contrast or both endpoints in each calendar year."),
           scoring="No additional model fitting. Report nulls and mismatch. Not a tradeable portfolio or independent confirmation.")
        r.write_frozen(OUT/"protocol.json",r.clean(protocol))
        print("frozen",r.parent.sha(OUT/"protocol.json"),flush=True)
        try:
            b=r.sources()
            value=run(b,r.compute_signals(b))
            r.short.finish(OUT,r.clean(value),r.parent.sha(Path(__file__)))
            print(r.parent.verify(OUT))
        except Exception as exc:
            if not (OUT/"results.json").exists():
                r.write_frozen(OUT/"failed_run.json",dict(strategy_id=protocol["strategy_id"],strategy_version=VERSION,error=str(exc)[:400]))
            raise
if __name__=="__main__":
    main()
