"""Short-lived interactive harness to check the unmodified upstream fixtures at a new horizon."""
from .z8_may_panel import *
import importlib,traceback,sys,time,gc
from . import z8_may_run as run0,z8_may_engine as eng
def lab():
    e.a.a.eng.boot();c='main';p=bank(c)
    z0=e.inner(c)
    blobs=[u.features(c),e.a.F.receipts(c),ee.rt.panel(),eng.oil.inputs(),e.a.votes(c),e.a.signs(c),e.a.a.eng.inp(c),e.a.a.pack(c)]
    originals=eng.cy.build.__globals__['originals']
    oldclasses=[eng.oil.Layer,e.a.F.Combined,eng.td.Ledger,e.a.F.Allocation]
    modules=[eng.oil,ee.rt,ee,e.a,e.a.F,e.a.a.eng,e.a.a,e,ad,ad.base,eng.cy.wat,eng.cy.build.__globals__['wood'],u,eng.nb,eng.intra]
    saved=[(obj,dict(vars(obj)))for obj in modules+oldclasses]
    ds0=dict(vars(du))
    ds0.update({k:dict(v)for k,v in ds0.items() if isinstance(v,dict)})
    for k in ['books','riskbook','control']:ds0[k]={s:dict(w)for s,w in ds0[k].items()}
    base=originals[c]
    keep=H.parent.parent/'backtest_catalog'/H.name/'debug'
    keep.mkdir(exist_ok=True,parents=True)
    log=keep/'log.txt';turn=0
    for j in range(1200):
        f=keep/'next.txt'
        if not f.exists():time.sleep(1);continue
        tag=f.read_text().strip();f.unlink()
        if tag=='stop':break
        if not tag.isalnum():raise ValueError(tag)
        importlib.invalidate_caches()
        for obj,attrs in saved:
            for k,v in attrs.items():
                if k.startswith('__')and k!='__init__':continue
                if getattr(obj,k,None) is not v:setattr(obj,k,v)
        du.__dict__.update(ds0)
        for k in ['ds','ctx','turn7','clock']:setattr(du,k,dict(ds0[k]))
        for k in ['books','riskbook','control']:setattr(du,k,{s:dict(w)for s,w in ds0[k].items()})
        originals[c]=base
        with log.open('w',encoding='utf8')as s:
            from contextlib import redirect_stdout,redirect_stderr
            with redirect_stdout(s),redirect_stderr(s):
                print('starting',tag,flush=True)
                try:
                    importlib.reload(eng);importlib.reload(run0)
                    run0.run(tag,c,True)
                except Exception:traceback.print_exc()
                print('done',tag,flush=True)
        print(tag,'done',flush=True);gc.collect()
if __name__=='__main__':
    with reserve(maximum=1,startup_mib=1400,per_process_mib=1500) as status:
        print(status,flush=True);lab()
