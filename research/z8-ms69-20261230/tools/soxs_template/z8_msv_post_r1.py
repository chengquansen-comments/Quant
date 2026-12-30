"""MS62b. A locked post-selection check, not an eleventh round."""
from .z8_msv_audit import *
from .z8_msv_controls import resize as resized
V=H/'16-neighbor-r1'
best='62b'
def workerB(c):
    k=best
    x0=get(c,k)
    stats=[];risk=[];event=[];match=[];win=[]
    for case in ['stuck','single','half','half3','exOil','native','normal']:
        if case=='normal':
            v,x,b=full(c,family[k])
            for n in v:np.testing.assert_array_equal(v[n],x0[n])
        else:x,b=late(c,family[k],case)
        h.store(V/f'{c}-{case}.npz',**x,**b)
        for ref in ['D','29','51']:
            target=recorded(c,ref,case)
            stats.append(dict(key=k,cost=c,case=case,ref=ref,**a.stressrow(x,target,case)))
            if case=='native':continue
            for mult in (1.1,1.3,1.5):
                y=sheet(target,mult)
                for n,val in sheet(x,mult).items():
                    risk.append(dict(cost=c,key=k,ref=ref,case=case,mult=mult,stage=n,**audit.conditioned(val,y[n])))
        print(c,case,flush=True)
    adjust=m.d.locally(counter.match,U=V,get=get,resized=sized)
    for baseline in ['D','29']:
        match.append(adjust(c,k,baseline,'full'))
        for ph in ['full','pre','post']:
            l,r=spans[ph]
            for width in (126,252):
                for tail in (0,1):
                    w=rb.windows(dates[l:r+1],x0['nav'][l:r+1],get(c,baseline)['nav'][l:r+1],width,bool(tail))
                    win.append(dict(cost=c,ref=baseline,phase=ph,width=width,tail=tail,wins=w['wins'],n=w['count'],status=w['status']))
    cache={}
    for t,periods in masks(k).items():
        token=tuple(map(tuple,periods))
        if token not in cache:
            schedule=[family[k]]*N
            for l,r in token:schedule[l:r]=[GateRule()]*(r-l)
            x=full(c,family[k],schedule=schedule)[0]
            file=f'omit-{c}-{t}.npz';h.store(V/file,**x)
            cache[token]=file,x
        file,x=cache[token]
        event.append(dict(key=k,cost=c,case=t,file=file,**compare(x,get(c,'D'),'full')))
    for name,v in [('performance',stats),('pressure',risk),('withdraw',event),('matched',match),('windows',win)]:tab(V/f'{name}-{c}.csv',v)
def runB():
    valid(Q)
    lock(V,'MS62b-review',[Q,G,Y],dict(failure=digest(H/'16-neighbor'/'failed_run.json'),repair='邻域没有主档成交副本，直接重演并复核正常主窗相等。各压力情景用同一引擎，未修改模型。',key=best,events=masks(best),scope='原有95%邻域中事后发现的诊断项。其他配置不变，按原六种执行敏感性、1.1、1.3、1.5倍冲击，撤最佳与前三段，MS02和MS29配平、窗口。不能视为预设中心或独立新证据。'),labels)
    with ProcessPoolExecutor(2)as pool:list(pool.map(workerB,COST))
    done(V,key=best)
if __name__=='__main__':
    try:runB()
    except Exception as e:fail(V,e);raise
