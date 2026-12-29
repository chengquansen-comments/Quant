"""MS51. Follow-up after the slow recovery missed trend returns. No search or substitution."""
from .z8_msu_native import *
from . import z8_msu_counter as ctr
F=H/'06-pair'
new={'51':Policy('hard',water=True),'51a':Policy('hard',.85,True),'51b':Policy('hard',.95,True)}
experiments=spec|new
versions=names|{k:'Z8.MS'+k+'@0.1.0'for k in new}
def extra(c,k,scale=None,route=None):
    return full(c,'41',scale,route=[new[k]]*N if route is None else route)
def worker51(c):
    for k in new:
        x,r,y,b=extra(c,k)
        h.store(F/f'{c}-{k}.npz',**x)
        h.store(F/f'late-{c}-{k}.npz',**r)
        h.store(F/f'flow-{c}-{k}.npz',decision=y,submit=b)
        print(c,k,flush=True)
    for s in ['stuck','single','half','half3','exOil','native']:
        n=94 if s=='native'else 1300
        def wrap(c,k,scene,route):return shifted(c,'41',scene,route=[new[k]]*n)
        m.d.locally(proof,E=F,late=wrap,spec=experiments)(c,'51',s)
        if s=='stuck':m.d.locally(proof,E=F)(c,'46b',s)
        print(c,s,flush=True)
    def fetch(c,k):return eng.load(F/f'{c}-{k}.npz') if k in new else get(c,k)
    def shrink(c,k,f):return extra(c,k,scale=f)[0] if k in new else ctr.shrink(c,k,f)
    match=m.d.locally(ctr.match,get=fetch,resized=shrink,U=F)
    tab(F/f'equal-{c}.csv',[match(c,'51','D','full')])
    masks=m.d.locally(ctr.cuts,delta=m.d.locally(ctr.delta,get=fetch))('51')
    filters={};stats=[]
    for v,sections in masks.items():
        key=tuple(map(tuple,sections))
        if key not in filters:
            route=[new['51']]*N
            for l,r in sections:route[l:r]=[Policy()]*(r-l)
            file=f'omit-{c}-{v}.npz'
            x=extra(c,'51',route=route)[0]
            h.store(F/file,**x)
            filters[key]=file,x
        file,x=filters[key]
        stats.append(dict(file=file,groups=str(key),**ctr.row(c,'51',v,x)))
    tab(F/f'events-{c}.csv',stats)
def run51():
    valid(P)
    lock(F,'51-pair',[P,prior.A,prior.P],dict(paired={k:asdict(v)for k,v in new.items()},note='事后机制对照，不参与第一轮排名。把MS29分别与MS44及邻域结合，隔离MS47的恢复代价。51较MS02、MS29和MS44分列，复算六场景、等名义及切回。46b仅附阻塞检验。沿用完整历史、双成本较低Calmar和所有失败项。'),versions)
    with ProcessPoolExecutor(2)as pool:list(pool.map(worker51,COST))
    done(F,paired=True)
if __name__=='__main__':
    try:run51()
    except Exception as e:fail(F,e);raise
