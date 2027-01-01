"""Extra fixed-risk comparison, separate from the user-named shortlist."""
from .z8_mub_base import *
from . import z8_mtq_train as oldq,z8_mtv_fit_r1 as oldv
extraKeys=['179X','195WF','196A','178D']
def replay(c,k,lv):
    if k.startswith('17'):
        x,_,m=oldq.replayN(c,k,oldq.spec(k),oldq.officialM(c),lv)
        return x,m
    return oldv.sim(c,k,lv)
def work(task):
    c,k=task;target=float(one(table(planB,'fit'),key=B,cost=c,mode='risk')['goal'])
    if k.startswith('17'):x,m=oldq.normal(c,k)
    else:x,m=oldv.path(c,k),oldv.path(c,k,True)
    q=one(table(histB,'observations'),key=k,cost=c,mode='raw',phase='actual')
    np.testing.assert_allclose(a.metric(x,x,cut,N)['multiple'],float(next(v['multiple']for v in table(perfB,'metrics')if v['key']==B and v['cost']==c and v['mode']=='raw' and v['phase']=='actual'))*(1+float(q['relative'])),rtol=1.e-9)
    trace=[(1.075,vol(x,cut)/target-1.)]
    best=(abs(trace[0][1]),1.075,x,m)
    for j0 in range(4):
        if best[0]<=.0024:break
        lv,gap=trace[-1];slope=(gap+1)/lv
        if len(trace)>1:
            prev,err=trace[-2]
            slope=float(np.clip((gap-err)/(lv-prev),.15,2.))
        prop=float(np.clip(lv-gap/slope,.8,1.075))
        if min(abs(q0-prop)for q0,_ in trace)<1.e-9:break
        y,minute=replay(c,k,prop)
        e=vol(y,cut)/target-1.
        trace.append((prop,e))
        if abs(e)<best[0]:best=(abs(e),prop,y,minute)
    _,level0,y,minute=best
    gap=vol(y,cut)/vol(normal(c,B,'risk'),cut)-1.
    rows=[]
    for mode,series,mm in [('raw',x,m),('risk',y,minute)]:
        base=normal(c,B,mode)
        if k.startswith('17'):peak=oldq.downside(series,mm)[1]
        else:peak=j.checks.stress(series,mm)[1]
        z.store(fp(walkB,c,k,mode),nav=series['nav'],cal=series['cal'],rows=series['rows'],core=series['core'],goal=series['goal'],pressure=peak)
        for ph in ('actual','dual','post','late','native94'):
            l,r=phases[ph];v=a.metric(series,base,l,r);b0=a.metric(base,base,l,r)
            rows.append(dict(key=k,cost=c,phase=ph,mode=mode,scale=level0 if mode=='risk'else 1.075,steps=json.dumps(trace),gap=gap,match=abs(gap)<=.005,relative=v['relative'],cm=v['calmar'],cmDelta=v['excessCM'],dd=v['dd'],ddDelta=v['dd']-b0['dd'],cagr=v['cagr'],pressure=max(peak[l-cut:r-cut])))
    print('rematched',c,k,level0,gap,flush=True)
    return rows
def run():
    if sealed(walkB):return
    assert sealed(histB)
    parents=[planB,histB,*[oldq.pathN(k)if k.startswith('17')else oldv.folder(k) for k in extraKeys]]
    for p in parents:verify(p)
    freeze(walkB,parents,dict(variants={k:'Z8.MS'+k+'-MS215risk@0.1.0' for k in extraKeys},scope='额外核验。先用原倍率入篮门槛排除，再对旧验收有压力失败或旧越线、原倍率通过而配平标尺不同的三项补算；另测同源178D作为非越线参照。不是独立前瞻，不据此选参。与MS185EM同一813期及同一正式标尺，原倍率仅向下调，最多四次，按训练波动误差锁定。常规情景外不外推。'))
    try:
        with ProcessPoolExecutor(int(os.getenv('MUB_N','4')))as pool:rows=sum(pool.map(work,[(c,k)for k in extraKeys for c in costs]),[])
        csvout(walkB,'metrics',rows);end(walkB,additional=extraKeys)
    except Exception:fail(walkB);raise
if __name__=='__main__':run()