"""Refutations. All check paths rebuild the full book, including turnover and pending orders."""
from .z8_mtb_run import *
from . import z8_msupr_intraday as intra,z8_wx06_water as tape
T=Y/'05-tests';G=Y/'06-falsify'
def lead():return leaders()[-1]
def variants():
    k=lead();x=saved(k)
    neighbors={k+'a':replace(x,intensity=.5),k+'b':replace(x,intensity=1.5)}
    return neighbors
def allnames():return vnames|{k:'Z8.MS'+k+'@0.1.0'for k in variants()}
def settings():return benchcfg|{k:saved(k)for k in newkeys}|variants()
def eventmasks(k):
    def delta(c,t):return np.diff(np.log(view(c,t)['nav']/view(c,'109b')['nav']))
    sets=m.d.locally(counter.cuts,delta=delta)(k)
    sets['known']=[(dates.index(first),dates.index(end))for first,end in [('2021-11-01','2021-12-01'),('2024-02-01','2024-03-01'),('2025-05-01','2025-06-02')]]
    return sets

def walk(method):
    table=settings()
    route=[table['109b']]*N
    universe=['109b',*newkeys]
    recs=[];pool={c:{k:view(c,k)for k in universe}for c in COST}
    for i in range(504,N,126):
        low=0 if method=='expand'else max(0,i-505);end=min(i+126,N)
        def score(k):return min(z.metric(pool[c][k],low,i-1)['calmar']for c in COST)
        k=max(universe,key=score)
        route[i:end]=[table[k]]*(end-i)
        recs.append(dict(first=dates[i],until=dates[end],train=dates[low],last=dates[i-1],key=k,score=score(k)))
    return route,recs

def worker(c):
    k=lead();table=settings()
    run,fn=entry(table)
    q=run(c,'109b')[0]
    same(q,view(c,'109b'),'MS109b-parity')
    for kk in variants():
        x=run(c,kk)[0]
        h.store(T/f'{c}-{kk}.npz',**x)
    for i in ['109','102']:
        replay=run(c,i)[0];same(replay,view(c,i),'legacy '+i)
    print(c,'parity and neighbors',flush=True)
    for kk in newkeys:
        if kk==k:continue
        x,b=fn(c,kk,'single')
        h.store(T/f'single-{c}-{kk}.npz',**x,**b)
    for s in ('stuck','single','exOil','native'):
        tape0=[]
        oldflow=tape.flowdetail
        def tap(y):
            v=oldflow(y)
            tape0.append(intra.capture(y))
            return v
        if s=='stuck':
            with patch.object(tape,'flowdetail',tap):x,b=fn(c,k,s)
            assert len(tape0)==1
            m0=intra.finish(c,x,tape0[0])
            np.testing.assert_allclose(guard.pressures(x['core'],x['decision'][:,22],1.3,.45,.15),m0['end_stress'],atol=1.e-8)
            assert max(m0['submit_error'])<1.e-5 and max(m0['close_error'])<1.e-5
            h.store(T/f'intra-{c}-{s}.npz',**m0)
        else:x,b=fn(c,k,s)
        if s not in ('normal','half','half3'):h.store(T/f'{s}-{c}.npz',**x,**b)
        print(c,s,flush=True)
def disprove(c):
    k=lead();table=settings()
    run,fn=entry(table)
    @lru_cache(16)
    def resize(c,k,scale):return run(c,k,scale=scale)[0]
    match=m.d.locally(counter.match,U=G,get=view,resized=resize)
    eq=[match(c,k,b,ph)for b,ph in [('109b','full'),('109b','pre'),('109b','post'),('109','full'),('102','full'),('102','post')]]
    tab(G/f'equal-{c}.csv',eq)
    print(c,'matched',flush=True)
    cuts=eventmasks(k);cache={};restore=[]
    for case,regions in cuts.items():
        sig=tuple(tuple(p)for p in regions)
        if sig not in cache:
            route=[table[k]]*N
            for l,r in sig:route[l:r]=[table['109b']]*(r-l)
            x=run(c,k,route=route)[0]
            np.testing.assert_allclose(x['nav'][:sig[0][0]+1],view(c,k)['nav'][:sig[0][0]+1],rtol=1.e-10)
            file='restore-'+c+'-'+case+'.npz';h.store(G/file,**x);cache[sig]=file,x
        file,x=cache[sig]
        for ph in ('full','pre','post'):
            restore.append(dict(key=k,cost=c,case=case,file=file,**compare(x,view(c,'109b'),ph)))
    tab(G/f'restore-{c}.csv',restore)
    print(c,'withdrawal',flush=True)
    out=[]
    for method in ('expand','roll'):
        route,segments=walk(method)
        x=run(c,'109b',route=route)[0]
        np.testing.assert_allclose(x['nav'][:505],view(c,'109b')['nav'][:505],rtol=1.e-10)
        h.store(G/f'{method}-{c}.npz',**x)
        for b in ('109b','109','102'):
            other=view(c,b)
            for t in [dict(key='combined',first=dates[504],until=dates[-1]),*segments]:
                i,l=dates.index(t['first']),dates.index(t['until'])
                stats=a.stat(x,other,i,l)
                out.append(dict(method=method,ref=b,cost=c,first=t['first'],end=t['until'],key=t['key'],otherCM=z.metric(other,i,l)['calmar'],**stats))
    tab(G/f'walk-{c}.csv',out)
def runproof():
    valid(PLAN);valid(INPUTS)
    for k in newkeys:valid(dest(k))
    k=lead()
    print('selected',leaders(),flush=True)
    with ProcessPoolExecutor(2)as ex:
        for out,method,fn in [(T,'stress',worker),(G,'robust',disprove)]:
            if (out/'results.json').exists():valid(out);continue
            if out==T:
                parents=[PLAN,INPUTS,*[dest(n)for n in newkeys],extra.W]
                opts=dict(chosen=leaders(),config={n:asdict(v)for n,v in variants().items()},scenarios=scenes,minute='按原模拟成交时间逐分钟复核加密资金费、义务与权益，V7承诺及第三仓日中冻结，不取盘中数据交易。买入先行另算，原生单列。完全复现109b、109、102才可继续。')
            else:
                parents=[T]
                opts=dict(chosen=k,restore=eventmasks(k),walk={n:walk(n)[1]for n in ['expand','roll']},method='高名义缩至对手，至多四步，差<=0.001即停。撤段按原始时点恢复MS109b，库存不清零。504训练隔一日每126期从109b与全部4条路径取双成本较低Calmar最高者重放，加密目标子路径保持各自预热，组合状态持续。')
            seal(out,'MS115-118-'+method,parents,opts,allnames())
            try:list(ex.map(fn,COST));done(out,chosen=k)
            except Exception as exc:fail(out,exc);raise
if __name__=='__main__':runproof()
