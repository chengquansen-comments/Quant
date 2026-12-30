"""Ablations on fixed MS61 and MS62b parents. No mutations to the upstream recipes."""
from .z8_msw_proof_r2 import *
from .z8_msv_audit import audit
from . import z8_msu_counter as counter
keys=[k for k in spec if k[:2]!='63']
def parent(k):return spec[k].parent
@lru_cache(50)
def get(c,k):
    if k in refs:return origin(c,k)
    return eng.load((P if k.startswith('63')else E)/f'{c}-{k}.npz')
def latepath(c,k,s):
    if k in ['61','62b']:return gold(c,k,s)
    if k in refs:return prior.recorded(c,k,s)
    path=P if k.startswith('63')else E if s in ['normal','stuck']else U
    return eng.load(path/f'{s}-{c}-{k}.npz')
def low(k,ph='full'):
    return min(z.metric(get(c,k),*spans[ph])['calmar']for c in COST)
def metrics(c,k,ph):return compare(get(c,k),get(c,parent(k)),ph)
def keep(k):
    for c in COST:
        for ph in ('full','pre','post'):
            v=metrics(c,k,ph)
            if v['relative']< -1.e-10 or v['cm']<v['otherCM']-1.e-9 or v['dd']>v['otherDD']+1.e-10:return False
    return True
def picks():
    chosen=[]
    for end in ['L','J']:
        group=[k for k in keys if k[-1]==end]
        chosen.extend([k for k in group if keep(k)]or[max(group,key=low)])
    return chosen
def batch(c):
    for k in keys:
        v,x,side=full(c,k)
        h.store(E/f'{c}-{k}.npz',**v)
        h.store(E/f'normal-{c}-{k}.npz',**x,**side)
        x,t=detailed(c,k,'stuck')
        h.store(E/f'stuck-{c}-{k}.npz',**x,**t)
        print(c,k,metrics(c,k,'full')['relative'],flush=True)
def run():
    valid(P)
    lock(E,'MS64-68',[P,D,ms.P],dict(ablate={k:asdict(spec[k])for k in keys},cases=['normal','stuck'],constraint='预设删项按各自精简前母版比较。保留MS02原决策与审批。两币单账本将倾斜移到自身申请，不用影子批准替换。取消倾斜只涉多币。'),names)
    with ProcessPoolExecutor(2)as pool:list(pool.map(batch,COST))
    tab(E/'screen.csv',[dict(key=k,parent=parent(k),version=names[k],low=low(k),pre=low(k,'pre'),post=low(k,'post'),preserved=keep(k),check=k in picks())for k in keys])
    done(E,focus=picks())
@lru_cache(18)
def resized(c,k,f):
    return full(c,{'61':'63L','62b':'63J'}.get(k,k),scale=f)[0]
def check(c):
    matcher=m.d.locally(counter.match,U=U,get=get,resized=resized)
    equal=[]
    for k in picks():
        for s in ['single','half','half3','exOil','native']:
            x,t=detailed(c,k,s)
            h.store(U/f'{s}-{c}-{k}.npz',**x,**t)
            print(c,s,k,flush=True)
        equal.append(matcher(c,k,parent(k),'full'))
    tab(U/f'equal-{c}.csv',equal)
def review():
    valid(E)
    lock(U,'MS64-68-review',[P,D,E],dict(focus=picks(),cost='0.001内匹配平均总名义，最多四步，缩减申请较高侧。原生仅净值和回撤，不混入前109期代理。'),names)
    with ProcessPoolExecutor(2)as pool:list(pool.map(check,COST))
    done(U,focus=picks())
if __name__=='__main__':
    try:run()
    except Exception as e:fail(E,e);raise
    try:review()
    except Exception as e:fail(U,e);raise
