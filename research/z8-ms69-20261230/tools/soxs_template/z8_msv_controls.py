"""Isolate replay caches: matched controls run in the same verified three-leg adapter."""
from .z8_msv_validate import *
from . import z8_msv_validate as original_stage
interrupted=U
U=H/'13-controls-r1'
@lru_cache(32)
def resize(c,k,f):
    if k in family:r=family[k]
    else:
        assert k in ('D','29')
        r=GateRule(release=k=='29')
    return full(c,r,scale=f)[0]
def workerM(c):
    match=m.d.locally(counter.match,U=U,get=get,resized=resize)
    m.d.locally(original_stage.controls,U=U,matched=match)(c)
def runM():
    valid(E)
    notes=read_json(interrupted/'protocol.json')['parameters']
    assert notes['picks']==picks()
    notes.update(failure=digest(interrupted/'failed_run.json'),repair='原聚合缩放对照与新分腿模拟混用同进程缓存。对照一律改用已验证等价的关闭干预三本账，全部控制从头独立重演。配平容差、选择和事件不变。')
    lock(U,'MS53-62-controls-r1',[E,Y,C,*map(folder,centers)],notes,labels)
    with ProcessPoolExecutor(2)as pool:list(pool.map(workerM,COST))
    done(U,picks=picks())
if __name__=='__main__':
    try:runM()
    except Exception as e:fail(U,e);raise
