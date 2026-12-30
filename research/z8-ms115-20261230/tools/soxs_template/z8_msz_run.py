"""Sealed deletions, fixed schedule. Reuse only the unaffected prefix and exact parity paths."""
from .z8_msz_parity_r2 import *
from .z8_msu_audit_r2 import sheet,conditioned
from . import z8_msu_counter as counter
from dataclasses import replace
@lru_cache(64)
def get(c,k):
    if k in refs:return master(c,k)
    f=P if k in ('69L','69J')else E
    return eng.load(f/f'{c}-{k}.npz')
def raw(c,k,s):
    if k in ('69L','69J'):k=k.replace('69','63')
    if k in ('63L','63J'):return archive(c,k,s)
    if k in refs:return prior0(c,k,s)
    return eng.load((E if s in ['normal','single']else U)/f'{s}-{c}-{k}.npz')
def prior0(c,k,s):return parent.prior.recorded(c,k,s)
def low(k,ph='full'):
    return min(z.metric(get(c,k),*spans[ph])['calmar']for c in COST)
def compare0(c,k,ph):return compare(get(c,k),get(c,'63L'),ph)
def keep(k,ph):
    for c in COST:
        u=compare0(c,k,ph)
        if u['cagr']<u['otherCAGR']-1.e-10 or u['cm']<u['otherCM']-1.e-10 or u['dd']>u['otherDD']+1.e-10:return False
    return True
def qualified(k):return all(keep(k,ph)for ph in ('full','pre','post'))
def leader():
    ok=[k for k in pool if qualified(k)]
    return max(ok,key=lambda k:(deleted[k],low(k)))if ok else max(pool,key=low)
def focus():return list(dict.fromkeys([leader(),'70']))
def earnings(c,k):
    x,y,b=full(c,k)
    np.testing.assert_allclose(x['nav'],x['cal'][days],atol=1.e-9)
    h.store(E/f'{c}-{k}.npz',**x)
    h.store(E/f'normal-{c}-{k}.npz',**y,**b)
    x,b=late(c,k,'single')
    h.store(E/f'single-{c}-{k}.npz',**x,**b)
    print(c,k,compare0(c,k,'full')['relative'],time.strftime('%H:%M:%S'),flush=True)
def worker0(c):
    for k in pool:earnings(c,k)
def run0tests():
    valid(P)
    lock(E,'MS70-80',[P,I,D],dict(items=pool,individual=roles,cases=['normal','single'],clock='原收盘信号、延迟一期只移动一次。入篮前后分别重设评价高水位。',screen='保全全窗和前后段的年化、日历回撤与两档Calmar，按已冻结删项数和低Calmar排序。'),names)
    with ProcessPoolExecutor(2)as ex:list(ex.map(worker0,COST))
    tab(E/'screen.csv',[dict(version=names[k],key=k,low=low(k),pre=low(k,'pre'),post=low(k,'post'),fullKeep=keep(k,'full'),preKeep=keep(k,'pre'),postKeep=keep(k,'post'),preserved=qualified(k),check=k in focus())for k in pool])
    done(E,lead=leader(),focus=focus())
if __name__=='__main__':
    try:run0tests()
    except Exception as e:fail(E,e);raise
