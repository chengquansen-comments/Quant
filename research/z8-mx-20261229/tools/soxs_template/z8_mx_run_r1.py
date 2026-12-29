"""All frozen regular trials. Do not materialize duplicate R variants as extra trials."""
from .z8_mx_engine import *
import os
from . import z8_mx_engine as core
failed=P
P=HOME/'03-replay-r1'
early=m.d.locally(core.early,P=P)
def latefile(c,k):return P/f'book-{c}-{k}.npz'
def file(c,k):return P/f'joint-{c}-{k}.npz'
def parity(c,k,z):
    ref=None
    if k=='01':ref=j.get(c,'relClip')
    if k=='02':ref=load(SV/'combo'/f'{c}-SV44-live.npz')
    if k=='03':ref=load(rt.out/f'{c}-RT03-14.npz')
    if ref is None:return 0
    for n in ('goal','book','nav','cal','order','decision','ages','limits'):
        np.testing.assert_allclose(z[n],ref[n],atol=1.e-8,rtol=1.e-10,err_msg=k+' '+n)
    return 8
def work(c):
    start=time.time()
    boot()
    cache={('cool','daily'):anchored(c,'R')}
    for k in spec:
        if file(c,k).exists():continue
        cr,v,t=spec[k]
        if k not in anchor and cr not in ('base','own','wide'):
            if (v,t) not in cache:
                cache[v,t]=engine(c,'normal',None,inp(c)['base'],leg(c,v),[t]*1301,['base']*1301,None)
            shadow=cache[v,t]
        else:shadow=None
        if k in anchor:z=anchored(c,k)
        else:
            z=post(c,k,shadow=shadow)
            if cr=='base':cache[v,t]=z
        n=parity(c,k,z)
        y=early(c,k)
        x=join(z,y)
        if k in anchor:
            known=read_json(ROOT/'z8-window-may_20261229/results.json')['results']['metrics']
            v0=next(a['multiple']for a in known if a['cost']==c and a['strategy']==ids[k])
            np.testing.assert_allclose(x['nav'][-1],v0,rtol=1.e-11)
        store(latefile(c,k),**z)
        store(file(c,k),**x)
        print(c,k,round(time.time()-start,1),n,flush=True)
def start():
    if (P/'results.json').exists():return checkcodes(P)
    checkcodes(U)
    seal(P,'joint-r1','前次并行进程在准备参考账本前未初始化，现各自先初始化，参数不变。所有冻结组合各自独立计算。先逐项核实三个单改与来源的目标、余额、订单、仓龄和压力，核实原R和JLR96同窗。对照与联合采用相同原审批。',[U])
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(2)as pool:list(pool.map(work,COST))
    for c in COST:
        for k in spec:
            x=load(file(c,k))
            assert len(x['nav'])==N+1 and min(x['cal'])>0
        for key in ['08','13','14','19']:
            np.testing.assert_allclose(load(file(c,key))['nav'][:LAUNCH+1],load(file(c,'07'))['nav'][:LAUNCH+1],rtol=1.e-10)
    sealend(P,paths=len(spec)*2,parity_fields=8)
if __name__=='__main__':
    try:start()
    except Exception as e:fail(P,e);raise
