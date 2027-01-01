"""Additional execution tests, requested comparability retained. No changes to the training lock."""
from .z8_mue_fit import *
from . import z8_mue_pressure as deep
addon=home/'11-extension'
def extras():return [k for k in ('226N','226W','228L')if k not in leadersC()]
def worker(job):
    with patch.object(deep,'pressC',addon):
        return deep.worker(job)
def run():
    if sealed(addon):return
    assert sealed(fitC)and priorC.sealed(priorC.pressC)
    freeze(addon,[fitC,priorC.pressC],dict(scope='看到原倍率常规结果后为MS226两版和MS228L补足压力证据。只重放没有进入预设名单的对象的另外六项。与主压力表合并只作反证，不改变锁定、选型、证据地位或激励。',extra=extras(),line=limit200))
    try:
        jobs=[(c,k,sc)for sc in scenes[2:]for k in extras()for c in costs]
        with ProcessPoolExecutor(int(os.getenv('MUE_N','3')))as pool:rows=sum(pool.map(worker,jobs),[])
        previous=table(priorC.pressC,'scenarios')
        for q in rows:
            p=one(previous,key=B,phase=q['phase'],mode=q['mode'],case=q['case'],cost=q['cost'])
            q.update(relative=q['multiple']/float(p['multiple'])-1.,cmDelta=q['calmar']-float(p['calmar']),ddDelta=q['dd']-float(p['dd']))
        csvout(addon,'scenarios',rows)
        end(addon,additional=extras())
    except Exception:fail(addon);raise
if __name__=='__main__':run()