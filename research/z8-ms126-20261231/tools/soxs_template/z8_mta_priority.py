"""Isolate the carry-over versus new-leg priority on the same risk ledger."""
from .z8_mta_proof import *
AA=Y/'18-priority'
def masks():
    def delta(c,t):return np.diff(np.log(view(c,t)['nav']/view(c,'104')['nav']))
    parts=m.d.locally(counter.cuts,delta=delta)('108')
    assert len(parts)==5
    return parts
def worker(c):
    settings={k:saved(k)for k in ('108','104')}
    assert replace(settings['108'],tier='same')==settings['104']
    fn,_=entry(settings)
    x,y=view(c,'108'),view(c,'104')
    pct=lambda a,l,r:a['nav'][r]/a['nav'][l]
    cache={};out=[]
    for key,parts in masks().items():
        sig=tuple(map(tuple,parts))
        if sig not in cache:
            route=[settings['108']]*N
            for l,r in parts:route[l:r]=[settings['104']]*(r-l)
            w=fn(c,'108',route=route)[0]
            np.testing.assert_allclose(w['nav'][:sig[0][0]+1],x['nav'][:sig[0][0]+1],rtol=1.e-10)
            file=f'{c}-{key}.npz';h.store(AA/file,**w);cache[sig]=(file,w)
        name,w=cache[sig]
        for ph in ('full','pre','post'):
            l,r=spans[ph]
            out.append(dict(key='108',ref='104',cost=c,case=key,file=name,prior=pct(x,l,r)/pct(y,l,r)-1,**compare(w,y,ph)))
    tab(AA/f'restore-{c}.csv',out)
def run_extra():
    valid(dest('108'));valid(dest('104'))
    seal(AA,'MS108-priority',[dest('108'),dest('104'),PLAN],dict(masks=masks(),diagnostic='事后归因。MS104同一缓冲下评估MS108对同向存量的优先。在指定整段撤回优先权，沿用原14段，另测2024年11月。后续成交和库存持续传递。单项不重新参与排名。'))
    try:
        with ProcessPoolExecutor(2)as ex:list(ex.map(worker,COST))
        done(AA,posthoc=True)
    except Exception as exc:fail(AA,exc);raise
if __name__=='__main__':run_extra()
