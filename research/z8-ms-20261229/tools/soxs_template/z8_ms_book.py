"""One pure signal kernel and an isolated adapter for the frozen R account."""
from .z8_ms_study import *
from functools import lru_cache
def parent(k):return hosts[variants[k]['host']]
def short(k):return aliases[variants[k]['host']]
def original(c,k,case='normal'):
    key=parent(k)
    if case=='normal':return h.raw(c,key)
    return eng.load(h.K/f'{case}-{key}-{c}.npz')
@lru_cache(2)
def input0(c):return eng.load(D/f'{c}.npz')
def vectors(c,k):
    q=input0(c);v=variants[k]
    return q[k],q['v'+v.get('gate','original')],v.get('own',False)
def monthly(roster,s,unused):
    # Four original instruments only. The ranking is performed once on each scheduled monthly close.
    method=roster[0]
    assert method in ('14','price')and all(q==method for q in roster)
    sel=eng.monthly(method,s=='exOil')
    class Selection:
        leverage=1.5 if s=='single' else 1.
        def __init__(self,*args):pass
        def decide(self,i,old,cap,ceiling,bank,pnl,need,gross,profits):
            assert cap<=ceiling+1.e-12
            slot=sel[i]
            self.info=dict(winner=rt.assets[slot]if slot>=0 else 'CASH',hot=False,cut=0.,pause=False,returning=0,refund=0.,growth=0.,rotation=0.,filled=0.,bank=bank,profit=pnl)
            return rt.proposal(slot,len(old),cap)
    return Selection
def driver(brake):
    return m.d.locally(h.form(brake),policy=monthly)
@lru_cache(6)
def reference(c,key,case,scale,gate):
    fn=driver(input0(c)['v'+gate])
    return fn(c,case,scale,eng.inp(c)['base'],eng.leg(c,'live'),[z.spec[key[:2]][2]]*1301,['base']*1301,None)
def simulate(c,k,case='normal',scale=None,route=None,wide=None):
    eng.boot()
    if case=='native':eng.native()
    key=parent(k);p=key[:2]
    req,brake,own=vectors(c,k)
    mode=['own'if own else 'clip']*1301
    leg=eng.leg(c,'live');th=[z.spec[p][2]]*1301
    if route is not None:
        req=req.copy();brake=brake.copy()
        assert len(route)==1300 and all(parent(t)==key for t in route)
        for i,t in enumerate([*route,route[-1]]):
            w,b,direct=vectors(c,t)
            req[i]=w[i];brake[i]=b[i];mode[i]='own'if direct else 'clip'
    if wide is not None:
        req=wide;mode=['wide']*1301
    fn=driver(brake)
    ref=None
    if case!='native'and 'clip'in mode[:982]:
        if route is None:ref=reference(c,key,case,scale,variants[k].get('gate','original'))
        else:ref=fn(c,case,scale,eng.inp(c)['base'],leg,th,['base']*1301,None)
    x=fn(c,case,scale,req,leg,th,mode,ref)
    assert np.isfinite(x['nav']).all() and min(x['cal'])>0
    return x
def join(c,k,x):return h.joined(c,parent(k)[:2],x)
def strict(c,k,case,x):
    y=original(c,k,case)
    assert set(x)==set(y)
    for n in x:
        assert x[n].dtype==y[n].dtype and x[n].shape==y[n].shape,(n,c,k,case)
        np.testing.assert_array_equal(x[n],y[n],err_msg=f'{k} {c} {case} {n}')
    if case=='normal':
        a0=join(c,k,x);b=h.hist(c,parent(k))
        for n in a0:np.testing.assert_array_equal(a0[n],b[n],err_msg=n)
    return dict(cost=c,key=k,version=names[k],case=case,n=len(x['nav'])-1,fields=len(x),navError=float(abs(x['nav']-y['nav']).max()),exact=True)
def worker(c):
    parity=[];clock=time.time()
    for k in variants:
        dst=P/f'{k}-{c}.npz'
        x=simulate(c,k)
        if k in ('01','02'):parity.append(strict(c,k,'normal',x))
        h.store(dst,**x);h.store(P/f'{k}-{c}-full.npz',**join(c,k,x))
        print(c,k,round(time.time()-clock,1),flush=True)
    for s in scenes[1:]:
        for k in ('01','02'):
            x=simulate(c,k,s)
            parity.append(strict(c,k,s,x))
            print(c,k,s,flush=True)
    tab(P/f'parity-{c}.csv',parity)
def main():
    check(D)
    start(P,'book','两档独立，常规所有删减；等价版对照每种情景的全部可见字段。审批前目标由日线核独立生成。',[D,h.K,h.J])
    with ProcessPoolExecutor(2)as pool:list(pool.map(worker,COST))
    done(P,parity=28,economic=19)
if __name__=='__main__':
    try:main()
    except Exception as e:fail(P,e);raise
