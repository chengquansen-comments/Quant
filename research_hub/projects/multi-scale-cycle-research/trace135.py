"""Offline instrumentation; the original feature sets and fitted values stay unchanged."""
import sys,inspect,runpy,hashlib,contextlib,io,subprocess,urllib.request
from pathlib import Path
import pandas as pd
import numpy as np

JOBS={28:"calendar28",30:"validate30",32:"stress31",33:"transfer33",35:"policy35",36:"validate36",
    38:"preopen38",42:"separate42",50:"closure50",51:"clock51",54:"validate54",56:"extend56",
    65:"relative65",73:"barrier73",74:"validate74",81:"coverage81",98:"half98",105:"delay105",
    109:"update109",116:"foundry116",118:"severity118",119:"validate119",125:"survive125",126:"validate126"}
def hashes(n):
    return {p.stem:hashlib.sha256(p.read_bytes()).hexdigest() for p in
        Path(".local").glob(f"r{n}*.csv") if p.stem.split("-")[0]==f"r{n}"}
def observe(n):
    import screen,calendar28
    def offline(*args,**kwargs):
        raise RuntimeError("cached archives required")
    urllib.request.urlopen=offline
    calls={}
    def record(fn,tr,te,ny):
        assert len(tr)==ny and len(te)>0
        q=te.index.min().to_period("Q")
        assert te.index.max().to_period("Q")==q
        if "end" in tr:
            end=tr.end.max()
            assert tr.end.notna().all()
        else:
            assert n==38
            end=tr.index.max()
        assert end<q.start_time
        row=(n,fn,str(q),len(tr),str(end.date()),str(te.index.min().date()),str(te.index.max().date()),len(te))
        calls[row]=calls.get(row,0)+1
    base_fit,base_ridge=screen.fit,calendar28.ridge
    def model(a,y,b):
        caller=inspect.currentframe().f_back
        loc=caller.f_locals
        fn=caller.f_code.co_name
        if n==42 and fn=="walk":
            tr,te=loc["train"],loc["test"]
        elif n in (32,73,74,105,125,126) and "tr" in loc and "g" in loc:
            tr,te=loc["tr"],loc["g"]
        else:
            return base_fit(a,y,b)
        assert len(a)==len(y) and len(b)==len(te)
        record("fit_"+fn,tr,te,len(y))
        return base_fit(a,y,b)
    def ridge(tr,te,cols):
        if n!=32:
            record("ridge",tr,te,len(tr.y))
        return base_ridge(tr,te,cols)
    import signals21
    screen.fit=model
    signals21.fit=model
    calendar28.ridge=ridge
    before=hashes(n)
    assert before
    with contextlib.redirect_stdout(io.StringIO()):
        if n==28:
            for k in ("BTCUSDT","ETHUSDT"):
                z=calendar28.predict(calendar28.data(k),"2017","2024")
                z.to_csv(".local/r28-"+k+".csv",lineterminator="\n")
        elif n==109:
            import update109
            original=update109.calibrate
            def logged(p,y,l2,intercept_only=False):
                if l2:
                    loc=inspect.currentframe().f_back.f_locals
                    record("calibration",loc["tr"],loc["g"],len(y))
                return original(p,y,l2,intercept_only)
            update109.calibrate=logged
            update109.adjust()
        else:
            runpy.run_path(JOBS[n]+".py",run_name="__main__")
    assert calls and hashes(n)==before,(n,list(calls)[:1],hashes(n)==before)
    out=pd.DataFrame([(*k,v) for k,v in calls.items()],columns=["round","fit","quarter","train","last_train","first","last","test","calls"])
    out.to_csv(f".local/trace{n}.csv",index=False,lineterminator="\n")
    pd.DataFrame([dict(file=k,sha256=v) for k,v in before.items()]).to_csv(f".local/digest{n}.csv",index=False,lineterminator="\n")
    print(n,len(before),len(out),out.calls.sum(),flush=True)
def combine():
    calls=pd.concat([pd.read_csv(f".local/trace{n}.csv") for n in JOBS])
    digests=pd.concat([pd.read_csv(f".local/digest{n}.csv") for n in JOBS])
    audit=pd.read_csv("r133/clocks.csv")
    pending=audit[audit.field=="unrecorded"]
    assert set(digests.file)==set(pending.file) and digests.file.is_unique
    Path("r135").mkdir(exist_ok=True)
    calls.to_csv("r135/folds.csv",index=False,lineterminator="\n")
    digests.sort_values("file").to_csv("r135/hashes.csv",index=False,lineterminator="\n")
    print("files",len(digests),"prediction rows",pending.n.sum(),"calls",calls.calls.sum())
if __name__=="__main__":
    if len(sys.argv)>1:
        if sys.argv[1]=="combine":
            combine()
        else:
            observe(int(sys.argv[1]))
    else:
        for n in JOBS:
            subprocess.run([sys.executable,__file__,str(n)],check=True)
        combine()
