"""US-ROLL-CARRY 1.0. Only release-vintage real output, no survey or future-label filter."""
from pathlib import Path
import numpy as np
import pandas as pd
import hashlib,json
from update import put
def source():
    info=json.loads(Path("r414/inputs.json").read_bytes())["ROUTPUT"]
    p=Path(".local")/info["file"]
    assert hashlib.sha256(p.read_bytes()).hexdigest()==info["sha256"]
    a=pd.read_excel(p,index_col=0)
    v=pd.period_range("1965Q4","2026Q4",freq="Q")
    assert list(a)==["ROUTPUT"+str(q)[2:] for q in v]
    a.columns=v
    a.index=pd.PeriodIndex(a.index.str.replace(":",""),freq="Q")
    return a,info["sha256"]
def growth(a,q):
    assert q in a.columns
    x=a.loc[q-5:q-1,q].to_numpy(dtype=float)
    if len(x)!=5 or not np.isfinite(x).all() or np.min(x)<=0:return np.full(4,np.nan)
    return 400*np.log(x[1:]/x[:-1])
def delta(x):return (x[2]+x[3]-x[0]-x[1])*.5
def fixed(x):
    a,b,c,d=x
    return np.array([(d-b-c)/2,-(c+d)/2,-d/2])
def timeline(a):
    periods=pd.period_range("1968Q4",max(a.columns),freq="Q")
    x=np.array([growth(a,q) if q in a.columns else np.full(4,np.nan) for q in periods])
    return pd.DataFrame(x,index=periods,columns=list("abcd"))
def forecast(t,q):
    """Read only completed observations at or before the requested information quarter."""
    if q not in t.index:return None
    h=t.loc[:q]
    assert h.index.equals(pd.period_range("1968Q4",q,freq="Q"))
    x=h.iloc[-1].to_numpy()
    m=delta(x)
    if not np.isfinite(m) or abs(m)<1e-10:return None
    # Previous 3-version vectors ending at or before q-1.
    known=h.iloc[:-1].to_numpy()
    actual=np.array([delta(r) for r in known])
    idx=np.arange(len(known)-3)
    future=actual[idx[:,None]+np.arange(1,4)]
    ix=idx[np.isfinite(actual[idx])&np.isfinite(future).all(axis=1)]
    if len(ix)<40:return None
    residual=future[ix]-np.array([fixed(r) for r in known[ix]])
    distances=(fixed(x)+residual)*np.sign(m)
    hit=(distances[:,0]>1e-10)&(distances[:,1]<-1e-10)&(distances[:,2]<-1e-10)
    assert h.index[ix[-1]+3]<q
    return dict(origin=str(q),n_train=len(ix),last=str(h.index[ix[-1]+3]),magnitude=float(m),
            direction=int(np.sign(m)),paths=int(hit.sum()),probability=float((hit.sum()+.5)/(len(hit)+1)),
            economic_quarter=str(q+1),first_opposite_version=str(q+2),confirmation=str(q+3))
def history(a):
    t=timeline(a)
    return pd.DataFrame([r for q in t.index if (r:=forecast(t,q)) is not None]).set_index("origin")
def check(a):
    predicted=history(a)
    reference=pd.read_csv("r453/predictions.csv")
    ref=reference[(reference.axis=="g")&(reference.h==2)].set_index("origin")
    match=predicted.loc[ref.index]
    assert (ref.sign==match.direction).all() and (ref["last"]==match["last"]).all()
    assert (ref.n_train==match.n_train).all()
    error=float((ref.S-match.probability).abs().max())
    assert len(match)==178 and error<1e-11
    t=timeline(a)
    for q in pd.PeriodIndex(predicted.index,freq="Q"):
        expected=forecast(t,q)
        changed=t.copy()
        changed.loc[changed.index>q]=1e6
        assert forecast(changed,q)==expected==forecast(t.loc[:q],q)
    return dict(matched=len(match),max_probability_gap=error,mutation_origins=len(predicted),
                unmatched_unscored=predicted.index.difference(ref.index).tolist())
if __name__=="__main__":
    a,sha=source()
    t=timeline(a)
    results=check(a)
    Path("r458").mkdir(exist_ok=True)
    put("r458/audit.json",results)
    p=forecast(t,pd.Period("2026Q4"))
    put("r458/preview.json",dict(id="US-ROLL-CARRY-g-2-S",version="1.0",source_sha256=sha,
        recorded="2026-12-16 Asia/Shanghai",status="PREVIEW_NOT_ISSUED",official_reading="UNKNOWN",
        required_gate="Complete the 2026Q4 quarter and recheck the same as-of source. No automatic action.",
        orders=False,complete_quarter_replay=forecast(t,pd.Period("2026Q3")),preview=p))
    print(results,p)
