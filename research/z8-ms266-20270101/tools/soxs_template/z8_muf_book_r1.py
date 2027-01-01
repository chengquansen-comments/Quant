"""Restore the protected buffer. Preserve the failed first run, unchanged valuation and common zero-reserve invariant."""
from .z8_muf_book import *
from . import z8_muf_book as oldBook
from .z8_muf_parity import parityC
retry=home/'00b-buffer'
initialStage=stages[1]
stages[1]=home/'02b-return'
for key0 in ['230R','231J','232L']:
    ids[key0]=ids[key0].replace('@0.1.0','@0.1.1')
    for name0 in list(extra):
        if name0.startswith(key0+'-'):extra[name0]=extra[name0].replace('@0.1.0','@0.1.1')
def scope_release(key,passive,gap,last,amount):
    return original_release(key,max(0.,passive-.025),gap,last,amount)
original_release=rules.release
def sim(*args,**kwargs):
    with patch.object(rules,'release',scope_release):
        return oldBook.sim(*args,**kwargs)
def work2(job):
    c,k=job
    x,m=sim(c,k);j.checks.invariant(x)
    y=x['capitalTest']
    assert np.all(y[:,4]+1.e-10>=np.minimum(y[:,3],.025))
    storex(folder(k),c,k,x,m)
    q=evaluate(c,k,x,m);full=evaluate(c,k,x,m,cut,N)
    print(k,c,full['cagr'],full['dd'],flush=True)
    return dict(**q,**{'after_'+f:v for f,v in full.items()if f not in ('key','cost')})
def run2():
    assert sealed(planC)and sealed(parityC)and sealed(stages[0])
    if not sealed(retry):
        freeze(retry,[planC,parityC,stages[0]],dict(firstFailed=digest(initialStage/'failed_run.json'),protocol=digest(initialStage/'protocol.json'),reason='第296期初次回收将未承诺预留耗尽，与原账本房间非零需保留预留的检查冲突。按原资金规则保留首2.5点缓冲。仅修改涉及额外回收的230R、231J与232L的可回收边界，所有标准、其他机制不变，原设计及中断保留。DSR再计1条中断。',code=ids))
        for k in variants:
            for passive in (0.,.01,.025,.035,.20):
                for last in (0.,.025):
                    value=scope_release(k,passive,1.,last,1.)
                    assert passive-value>=min(.025,passive)-1.e-10
                    assert scope_release(k,passive,1.,last,0.)==0.
        end(retry,registered=ids)
    with ProcessPoolExecutor(int(os.getenv('MUF_N','6')))as pool:
        tasks=[]
        for i in range(1,4):
            p=stages[i];g=groups[i]
            if sealed(p):continue
            freeze(p,[retry,planC,stages[0]],dict(group=g,registration=ids,scope='三个预设试验并发，同一开发锁定和评价。三项资金规则保留缓冲，其余原样。'))
            tasks.append((p,g,[pool.submit(work2,(c,k))for k in g for c in costs]))
        for p,g,fs in tasks:
            try:
                csvout(p,'screen',[f.result()for f in fs]);end(p,group=g)
            except Exception:fail(p);raise
if __name__=='__main__':run2()