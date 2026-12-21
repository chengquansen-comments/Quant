"""Fixed post-hoc falsification of the regime contrasts, no new fitted policies."""
from datetime import date
import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools.soxs_template import fh_k_regimes as study

ROOT = study.ROOT.with_name("fh-k-regime-audit_20261222")
CHECKS = ["trend","gap","candle","channel","vol5/21","vol21/63","vol63/252",
          "down5/21","down21/63","down63/252","up5/21","up21/63","up63/252",
          "du21","down21","up21","concentration21","freq21","severity21",
          "fast_and_slow","up_and_down","vol_and_asymmetry","down_and_concentration"]


def frame(name,record,edges):
    data,a,groups,lag = record
    y,turn,borrow = study.outcomes(data,name,5,lag)
    valid = (a.index>=study.SPLIT) & a.vol252.notna() & a.x.ne(0) & y.notna()
    before = a[(a.index>="2017-01-03") & (a.index<study.SPLIT)]
    def bin3(col):
        return np.searchsorted(before[col].quantile([1/3,2/3]),a[col])
    # Matching is for retrospective identification only, not available as a decision input.
    index = np.flatnonzero(valid)
    phase = np.searchsorted(edges,a.index[index].to_numpy(),side="right")
    sign = a.direction.to_numpy()[index]
    size = abs(a.x.to_numpy()[index])
    stratum = ((sign>0).astype(int)*9 + bin3("vol21")[index]*3 + bin3("shock")[index])
    margin = -sign*(y.to_numpy()[index]-borrow.to_numpy()[index]*.08) - turn.to_numpy()[index]*.003
    return size,margin,phase,stratum,sign,{k:v.to_numpy()[index] for k,v in groups.items()},index


def sample(cell,side,inputs):
    size,y,phase,stratum,sign,groups,index = inputs
    key,level=cell
    hit=groups[key]==level
    universe=np.char.find(groups[key].astype(str),"missing")<0
    if side!="both":
        universe &= sign==({"up":1,"down":-1}[side])
    hit &= universe
    if not hit.any():
        return None
    w=size*hit
    perblock=np.bincount(phase,weights=w*y,minlength=13)
    weight=np.bincount(phase,weights=w,minlength=13)
    latter=np.divide(perblock.sum()-perblock,weight.sum()-weight,
                     out=np.full(13,np.nan),where=weight.sum()-weight>1e-12)
    control=size*(universe&~hit)
    control_w=np.bincount(stratum,weights=control,minlength=18)
    sums=np.bincount(stratum,weights=control*y,minlength=18)
    ref=np.divide(sums,control_w,out=np.zeros(18),where=control_w>0)
    matching=w*(control_w[stratum]>0)
    net=float(w@y/w.sum())
    rel=float(matching@(y-ref[stratum])/matching.sum()) if matching.sum()>0 else np.nan
    offsets=[]
    for j in range(5):
        z=w*((index-index[0])%5==j)
        offsets.append(float(z@y/z.sum()) if z.sum()>0 else np.nan)
    return dict(net=net,matched=rel,weight_covered=matching.sum()/w.sum(),
                drop=latter,off=np.asarray(offsets),n=int(hit.sum()))


def evaluate(frames,edges):
    inputs={name:frame(name,frames[name],edges) for name in frames}
    pooled = []
    for key in CHECKS:
        labels=sorted(set.union(*(set(v[5][key]) for v in inputs.values())))
        for level in labels:
            if "missing" in level:
                continue
            for side in ("both","up","down"):
                group=[sample((key,level),side,inputs[name]) for name in study.PRIMARY]
                if any(r is None for r in group):
                    continue
                net,matched,coverage,drops,offs=[np.mean([r[k] for r in group],axis=0)
                                               for k in ("net","matched","weight_covered","drop","off")]
                def bp(v):
                    return round(1e4*float(v),5) if np.isfinite(v) else None
                pooled.append(dict(group=key,level=level,side=side,n=sum(r["n"] for r in group),
                              stress_upK_bp=bp(net),matched_spread_bp=bp(matched),matched_weight=float(coverage),
                              minimum_after_drop_bp=bp(drops.min()),
                              most_influential_block=int(np.argmin(drops)) if np.all(np.isfinite(drops)) else None,
                              positive_offsets=int(np.sum(offs>0)),offsets=[bp(t) for t in offs],
                              drop_each=[bp(t) for t in drops]))
    return pooled


def verify_identities(frames):
    out = {}
    for name,(_,a,_,_) in frames.items():
        audits = {}
        for short,long in study.PAIRS:
            for prefix in ("vol","up","down"):
                n = f"{prefix}{short}/{long}"
                other = f"{prefix}{short}/prior{long-short}"
                sample = a[[n,other]].dropna()
                ratio = sample[other].values
                recovered = np.sqrt(long*ratio**2/(short*ratio**2+long-short))
                err = np.max(abs(recovered-sample[n].values))
                assert err < 1e-7
                audits[n]=dict(finite=len(sample),max_error=float(err))
        for w in study.WINDOWS:
            ratio=a[f"du{w}"]
            expected=ratio**2/(1+ratio**2)
            delta=abs(expected-a[f"down_share{w}"]).max()
            assert delta<1e-12
            audits[f"du{w}"]=dict(finite=int(ratio.notna().sum()),max_error=float(delta))
        out[name]=audits
    return out


def run():
    ROOT.mkdir(exist_ok=True)
    with study.catalog.catalog_lock(ROOT):
        parent=study.prior.verify(study.ROOT)
        frames,meta=study.inputs()
        original=json.loads((study.ROOT/"protocol.json").read_bytes())
        assert original==study.protocol(meta)
        dates=frames["SPY"][0].loc[study.SPLIT:].index
        events=json.loads((study.prior.RUN/"protocol.json").read_bytes())["parameters"]["events"]
        assert len(dates)==1301
        edges=[dates[i] for i,j in events if i]
        protocol=dict(strategy_id="FH-K-REGIME-AUDIT",strategy_version="1.0.0",baseline="FH-K-REGIMES@1.0.0",
            data_visibility=dict(parent=parent,grade="post-hoc falsification on the same archive"),
            windows=[study.SPLIT,dates[-1]],variants=CHECKS,execution="existing five-session next-open impulse only",
            costs=dict(per_leg=.003),parameters=dict(event_start_dates=[dates[0],*edges],
                matching="same instrument, side, training tertile of 21-session RMS and normalized absolute price change. Exclude same cell. Matched by absolute impulse notional.",
                checks="Equal-market stress edge after dropping each signal segment; five fixed non-overlap anchors with no pooling; algebraic identity on finite common samples.",
                limits="Carry is incremental. Segments assigned by signal date, not independent episodes. Comparisons only, no portfolio or strategy change."),
            scoring="No optimization. Label post-hoc matched differences separately from unconditional direction. Stop after all stated checks.",
            code_sha256=study.prior.sha(Path(__file__)))
        study.write_frozen(ROOT/"protocol.json",protocol)
        if not (ROOT/"results.json").exists():
            results=dict(identities=verify_identities(frames),contrasts=evaluate(frames,edges))
            study.prior.semi.finish(ROOT,results,code=study.prior.sha(Path(__file__)))
        print(study.prior.verify(ROOT))


if __name__=="__main__":
    run()
