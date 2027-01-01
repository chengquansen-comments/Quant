"""Additional execution tests, requested comparability retained. No changes to the training lock."""
from .z8_mue_fit import *
from . import z8_mue_pressure as deep
addon=home/'15-complete'
from . import z8_mue_extension as originalTests
def extras():return [k for k in variants if k not in leadersC()+originalTests.extras()]
def worker(job):
    with patch.object(deep,'pressC',addon):
        return deep.worker(job)
def run():
    if sealed(addon):return
    assert sealed(fitC)and priorC.sealed(priorC.pressC)
    freeze(addon,[fitC,priorC.pressC],dict(scope='落实00-plan全员八环境。其余五项补足六个执行环境。只补证，不改变训练入选对象、信号、执行、评分或晋升结论。',extra=extras(),line=limit200))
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