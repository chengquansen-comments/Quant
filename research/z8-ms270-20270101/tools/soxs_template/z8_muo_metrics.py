"""All risk cells, event and window tests recomputed against MS185EM."""
from .z8_muo_fit import *
from . import z8_mua_metrics as metrics0
normal=book
focus=variants
from .z8_hype_floor import evaluate as floor0
def run():
    if sealed(metricsC):return
    assert sealed(fitC)
    freeze(metricsC,[fitC,lateZ.metrics,ua.metrics],dict(design='按共同收盘净值再算各段收益、波动、Calmar和时间窗口，日历回撤含周末。同时与254C、首步、机械追加、确认追加、扩张延续、正式版比较。重叠期不另行计为独立证据。固定63组与原执行事件并列。正贡献段份额取对数相对收益，参照正式版。'))
    try:
        tab=defaultdict(list)
        for mode in modes:
            data={c:{k:normal(c,k,mode)for k in subjects}for c in costs}
            for c,rows in data.items():
                for k,x in rows.items():
                    np.testing.assert_allclose(x['nav'],x['cal'][days],rtol=1.e-8)
                    np.testing.assert_allclose(x['rows'][:,:3].sum(1),np.diff(x['nav'])/x['nav'][:-1],atol=1.e-9)
                    j.checks.invariant(x)
                    for i,v in enumerate(x['nav']):tab['nav'].append(dict(key=k,cost=c,mode=mode,day=dates[i],nav=v))
                    for i,v in enumerate(x['cal']):tab['calendar'].append(dict(key=k,cost=c,mode=mode,i=i,nav=v))
                    metrics0.report0(tab,c,rows,k,mode,B)
                    if k in variants:
                        for g in (G,T,M,F,H):
                            if g!=k:metrics0.report0(tab,c,rows,k,mode,g)
            for k in focus:metrics0.sample(tab,data['main'],data['stress'],k,mode,B)
        for k in focus:
            rows=pick(tab['metrics'],key=k,phase='post',ref=B)
            for q in rows:
                q['n']=318;q['refMultiple']=one(tab['metrics'],key=B,phase='post',mode=q['mode'],cost=q['cost'])['multiple']
            matched0={c:abs(float(one(table(fitC,'fit'),key=k,cost=c)['gap']))<=.005 for c in costs}
            state,detail=floor0(rows,start=dates[1091],end=dates[-1],count=318,reference=B,matched=matched0)
            tab['hype'].extend(dict(key=k,allCells=state,**r)for r in detail)
        for name,items in tab.items():csvout(metricsC,name,items)
        end(metricsC,compared=focus)
    except Exception:fail(metricsC);raise
if __name__=='__main__':run()
