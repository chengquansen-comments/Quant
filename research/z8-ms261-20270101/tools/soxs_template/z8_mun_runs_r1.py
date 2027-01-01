"""Independent fixed-dose account paths; scales use only the first 813 returns."""
from .z8_mun_book_r1 import *
from . import z8_muk_book as original
def file(p,c,b,k):
    return p/(c+'-'+b+'-'+k+'.npz')
fields=('goal','nav','cal','book','order','rows','turn','core','prior','third','act','quoted','decision')
def save(p,c,b,k,x,m):
    _,stress,heavy=j.checks.stress(x,m)
    assert sum(m['minutes'])==2723100
    z.store(file(p,c,b,k),**{f:x[f]for f in fields if f in x},pressure=stress,heavy=heavy)
def rawJob(job):
    c,b,k=job
    if k=='base':
        x,m=ref(c,b),ref(c,b,mm=True)
    else:x,m=sim(c,b,k)
    save(rawC,c,b,k,x,m)
    q=original.evaluate(c,b,x,m)
    print('raw',k,b,c,flush=True)
    return dict(key=k,ref=b,cost=c,vol=q['vol'],devCagr=q['cagr'],devDD=q['dd'],devCM=q['cm'],asks=(int((x['quoted'][:,1]>0).sum())if k.startswith('261')else int((abs(x['act'][:,5])>1.e-12).sum())) if k!='base'else 0)
def fitJob(job):
    c,b,k=job
    target=targetVol(c)
    if k=='base':
        x,m=ref(c,b,'risk'),ref(c,b,'risk',True)
        level=priorC.scale(c,b,'risk')
        gap=vol(x,cut)/target-1.
        steps=[(level,gap)]
        save(matchC,c,b,k,x,m)
    else:
        x=load(file(rawC,c,b,k));steps=[(1.075,vol(x,cut)/target-1.)]
        best=(abs(steps[0][1]),1.075,x,None)
        for i in range(6):
            if best[0]<=.0024:break
            q,e=steps[-1];slope=.55*(1.+e)/q
            if len(steps)>1:
                a0,e0=steps[-2];slope=float(np.clip((e-e0)/(q-a0),.15,2.))
            test=float(np.clip(q-e/slope,.8,1.25))
            if min(abs(test-a)for a,g in steps)<1.e-9:break
            y,n=sim(c,b,k,test)
            miss=vol(y,cut)/target-1.
            steps.append((test,miss))
            if abs(miss)<best[0]:best=(abs(miss),test,y,n)
        _,level,x,m=best;gap=vol(x,cut)/target-1.
        if m is None:atomic_write(file(matchC,c,b,k),file(rawC,c,b,k).read_bytes())
        else:save(matchC,c,b,k,x,m)
    print('risk',k,b,c,round(level,6),round(gap,6),flush=True)
    return dict(key=k,ref=b,cost=c,scale=level,vol=target*(1+gap),target=target,gap=gap,match=int(abs(gap)<=.005),steps=json.dumps(steps))
def run():
    assert sealed(planC)and sealed(parityC)
    for p,worker in ((rawC,rawJob),(matchC,fitJob)):
        if sealed(p):continue
        freeze(p,[parityC,planC]+([rawC]if p==matchC else []),dict(method='原倍率逐项重放' if p==rawC else '固定正式标尺仅调整加密，沿用MS257至260匹配过程。',variants=variants))
        try:
            jobs=[(c,b,k)for b in anchors[::-1]for k in ['base',*variants]for c in costs]
            rows=list(serial(worker,jobs))
            csvout(p,'summary',rows);end(p,count=len(rows))
        except Exception:fail(p);raise
if __name__=='__main__':run()
