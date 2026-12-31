"""Prefetch the next required rungs before branch 2 approaches its own stop of the third independent branch using identical protocol and code."""
from .z8_mtr_train import *
def prefetch(pool):
    n=2
    parent=anchors[n];hist=[dict(point(parent),eligible=1)]
    running=True
    for lev in [30,35,40,45,50]:
        if (rounds[1]/'results.json').exists() or directory(1,35).exists():return
        k=tag(n,lev);p=pathN(k)
        if not check(p):
            freeze(p,str(180+n)+'-ceiling',[planN,priorQ.pathN(parent)]+([pathN(hist[-1]['key'])]if len(hist)>1 else []),dict(ids={k:diag(k),k+'-risk':diag(k+'-risk')},key=k,parent=parent,config=asdict(spec(k)),devEligible=running,train=train))
            try:
                list(pool.map(worker,costs,[[k],[k]]))
                collect(p,[k])
                end(p,'按封存阶梯继续。',selected=k)
            except Exception as e:failed(p,e);raise
        hist.append(dict(point(k),eligible=int(running)))
        if not methodR.advance(hist,('raw','risk')):return

if __name__=='__main__':
    with ProcessPoolExecutor(2)as pool:prefetch(pool)
