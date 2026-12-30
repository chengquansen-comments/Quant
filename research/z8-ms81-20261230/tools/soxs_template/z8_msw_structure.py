"""Single-book diagnostic and restoration of parent signals in the 10-day tilt deletion."""
from .z8_msw_delete import *
V=H/'05-structure'
cases=['66L','66J','67L','67J']
def removal(c,k):
    delta=np.diff(np.log(get(c,k)['nav']/get(c,parent(k))['nav']))
    positive=sorted([(l,r) for l,r in blocks if sum(delta[l:r])>1.e-10],key=lambda x:-sum(delta[x[0]:x[1]]))
    out={'spring':[(dates.index('2026-04-08'),dates.index('2026-07-09'))]}
    for n in (1,3):
        if len(positive)>=n:out[str(n)]=sorted(positive[:n])
    return out
def restore(c,k,segments):
    cfg=spec[k];assert not cfg.own and not cfg.tilt
    normal=book.vectors(c,'02');adjusted=book.vectors(c,'12B')
    np.testing.assert_array_equal(normal[1],adjusted[1])
    w=adjusted[0].copy()
    for i,j0 in segments:
        lo=max(i-CUT,0);hi=max(j0-CUT,0)
        w[lo:hi]=normal[0][lo:hi]
    late,early=endpoints(cfg)
    archived=late.__globals__['base']
    altered=m.d.locally(archived.engine,caps=lambda c,scale:(w,normal[1]))
    calc=m.d.locally(late,base=NS(late=archived.late,engine=altered))
    x,b=calc(c,cfg)
    y,_=early(c,cfg,None)
    result=eng.join(x,y)
    np.testing.assert_allclose(result['nav'][:segments[0][0]+1],get(c,k)['nav'][:segments[0][0]+1],atol=1.e-9)
    return result
def workerX(c):
    st=[];eq=[];ab=[];pressure=[]
    for k in cases:
        if k not in picks():
            for s in ['single','half','half3','exOil','native']:
                x,t=detailed(c,k,s);h.store(V/f'{s}-{c}-{k}.npz',**x,**t)
                y=gold(c,parent(k),s)
                st.append(dict(cost=c,key=k,case=s,ref=parent(k),**a.stressrow(x,y,s)))
                if s!='native':
                    for mult in (1.1,1.3,1.5):
                        before=audit.sheet(y,mult)
                        for stage,v in audit.sheet(x,mult).items():
                            pressure.append(dict(cost=c,key=k,case=s,stage=stage,power=mult,**audit.conditioned(v,before[stage])))
            f=m.d.locally(counter.match,U=V,get=get,resized=resized)
            eq.append(f(c,k,parent(k),'full'))
            print(c,k,'alternate',flush=True)
        if k.startswith('67'):
            cache={}
            for source in COST:
                for label,segs in removal(source,k).items():
                    token=tuple(segs)
                    if token not in cache:
                        x=restore(c,k,segs)
                        name=f'omit-{c}-{k}-{source}-{label}.npz';h.store(V/name,**x);cache[token]=name,x
                    name,x=cache[token]
                    ab.append(dict(cost=c,key=k,selector=source,mask=label,file=name,**compare(x,get(c,parent(k)),'full')))
            print(c,k,'omit',flush=True)
    for k,t in [('stress',st),('equal',eq),('withdraw',ab),('risk',pressure)]:
        if t:tab(V/f'{k}-{c}.csv',t)
def runX():
    valid(U)
    events={f'{c}-{k}':removal(c,k)for c in COST for k in cases if k.startswith('67')}
    lock(V,'MS66-67-review',[D,E,U],dict(events=events,note='针对删除双币参照账本和多币倾斜的两项单独补充验证，未通过常规条件不重新纳入候选。撤回窗口只切回母版预先生成的加密申请序列，保留两套原时钟、调拨、压力、库存及费用，其他条件固定。'),names)
    with ProcessPoolExecutor(2)as pool:list(pool.map(workerX,COST))
    done(V,diagnostic=cases)
if __name__=='__main__':
    try:runX()
    except Exception as e:fail(V,e);raise
