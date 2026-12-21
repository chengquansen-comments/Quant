"""Exploratory rank-versus-level and uncertainty audit of all supported five-day cells."""
from pathlib import Path
import json
import numpy as np

from tools.soxs_template import fh_k_regimes as study
from tools.soxs_template import fh_k_regime_audit as audit

ROOT = study.ROOT.with_name("fh-k-state-bounds_20261222")


def cell_series(record, name):
    data,a,groups,lag=record
    y,turn,_=study.outcomes(data,name,5,lag)
    use=(data.index>=study.SPLIT) & (np.arange(len(data))+6<len(data))
    x=a.x.to_numpy()[use]
    pnl=-np.sign(x)*y.to_numpy()[use]
    costs=.003*turn.to_numpy()[use]
    size=abs(x)
    return {k:s.to_numpy()[use] for k,s in groups.items()},x,pnl,costs,size


def feature_values(data,key,level,side):
    groups,x,pnl,fees,size=data
    mask=(groups[key]==level) & (x!=0)
    if side!="both":
        mask &= (x>0) if side=="up" else (x<0)
    w=mask*size
    w=w/w.sum()
    equal=mask/mask.sum()
    results=[]
    for label,z in [("higher",pnl-fees),("lower",-pnl-fees)]:
        value=w@z
        results.append((label,value,w*(z-value)))
    raw,flat=w@pnl,equal@pnl
    results.append(("amplitude",raw-flat,w*(pnl-raw)-equal*(pnl-flat)))
    return results


def run():
    ROOT.mkdir(exist_ok=True)
    with study.catalog.catalog_lock(ROOT):
        inputs={d.name:study.prior.verify(d) for d in (study.ROOT,audit.ROOT)}
        existing=json.loads((study.ROOT/"pooled.json").read_bytes())
        keys=[(r["group"],r["level"],r["side"]) for r in existing
              if r["horizon"]==5 and r["window"]=="review" and r["supported"]==5]
        p=dict(strategy_id="FH-K-STATE-BOUNDS",strategy_version="1.0.0",baseline="FH-K-REGIMES@1.0.0",
               variants="All supported five-day cells under 30bp per trade, both directions and gross size increment",
               data_visibility=dict(parents=inputs,grade="post-hoc falsification, overlapping previously used archive"),
               capital="marginal value per attribution dollar",execution="ETF close signal, next open to sixth open",
               windows=[study.SPLIT,"2026-12-10"],costs=study.COSTS,
               parameters=dict(cells=keys,criteria="all five ETFs with >=30 nonoverlap and >=3 calendar years",
                   family="all supported cells x 3, same-date circular 40-session blocks, 3999 draws. Absolute sup-t over influence linearizations for high/low K and gross weighted minus unweighted opportunity. Seed 22122026. No rule selection."),
               scoring="stress cost net edge against no extra trade; magnitude vs same-side equal unit gross. Historical diagnostic only.",
               code_sha256=study.prior.sha(Path(__file__)))
        study.write_frozen(ROOT/"protocol.json",p)
        if (ROOT/"results.json").exists():
            print(study.prior.verify(ROOT))
            return
        frames,meta=study.inputs()
        assert study.protocol(meta)==json.loads((study.ROOT/"protocol.json").read_bytes())
        data=[cell_series(frames[n],n) for n in study.PRIMARY]
        influence,values,rows=[],[],[]
        for key,level,side in keys:
            by_name=[feature_values(d,key,level,side) for d in data]
            for j in range(3):
                kind=by_name[0][j][0]
                a=np.array([v[j][1] for v in by_name])
                values.append(a.mean())
                influence.append(np.mean([v[j][2] for v in by_name],axis=0))
                rows.append(dict(group=key,level=level,side=side,kind=kind,bp=float(1e4*a.mean()),
                                 instruments_positive=int((a>0).sum())))
        estimate=np.array(values)
        impacts=np.array(influence).T
        draws=np.zeros((study.DRAWS,len(estimate)))
        prefix=np.vstack([np.zeros(len(estimate)),np.cumsum(np.vstack([impacts,impacts]),axis=0)])
        n=len(impacts)
        rng=np.random.default_rng(study.SEED)
        for start in range(0,n,40):
            i=rng.integers(0,n,size=len(draws))
            draws+=prefix[i+min(40,n-start)]-prefix[i]
        se=draws.std(axis=0,ddof=1)
        assert np.all(se>0)
        sup=abs(draws/se).max(axis=1)
        quantile=np.quantile(sup,.95)
        for j,row in enumerate(rows):
            row.update(low_bp=float(1e4*(estimate[j]-quantile*se[j])),
                       high_bp=float(1e4*(estimate[j]+quantile*se[j])),
                       adjusted_p=float((1+sum(sup>=abs(estimate[j])/se[j]))/(len(sup)+1)))
        results=dict(family_size=len(rows),dates=n,critical=float(quantile),cells=rows)
        study.prior.semi.finish(ROOT,results,code=study.prior.sha(Path(__file__)))
        print(study.prior.verify(ROOT))


if __name__=="__main__":
    run()
