"""A pre-declared factorial attribution check. No new candidates or optimization."""
from .z8_j34_run import *
from . import z8_j34_run as model
ablation=out.with_name('z8-j33-boost_20261225')
keys33={'both':j1,'none':'Z8.J33-no351@0.1.0','crypto':'Z8.J33-crypto351@0.1.0','v7':'Z8.J33-v7351@0.1.0'}
def test(job):
    c,mode,t=job
    raw=inspect.getsource(du.budget_bind)
    needle='inc=p[\'cap\']*np.array([frac,1.-frac])'
    assert raw.count(needle)==1
    enable=[int(mode in ('both','crypto')),int(mode in ('both','v7'))]
    raw=raw.replace(needle,needle+'*np.asarray(switches)')
    env=dict(vars(du),switches=enable)
    exec(compile(raw,'<factorial vote>','exec'),env)
    proxy=SimpleNamespace(**(vars(du)|dict(budget_bind=env['budget_bind'])))
    compound=t=='compound'
    fn=simulator(100000 if compound else size,not compound)
    facade=SimpleNamespace(observed=lambda:locally(parent.engine,du=SimpleNamespace(settled=SimpleNamespace(replay=fn))))
    scope=dict(vars(guard24),du=proxy,cfg=cfg,spec=spec,realized_schedule=budget,m20=facade)
    exec(compile(bind_engine(),'<factorial sizing>','exec'),scope)
    y=scope['engine'](c,j1,'normal'if compound else t)
    a=y.source
    if mode=='both':
        i=next(i for i,v in enumerate(data(runpath,'metrics'))if(v['key'],v['cost'],v['scenario'])==(j1,c,t))
        with np.load(runpath/'paths.npz')as z:
            np.testing.assert_array_equal(y.calendar,z['cal'][i]);np.testing.assert_array_equal(y.nav,z['nav'][i])
    return y.nav,y.calendar,a['raw'],y.gross,np.array([[q['cratio'],q['vratio']]for q in y.trace])
def run():
    ablation.mkdir(exist_ok=True)
    p=read_json(runpath/'protocol.json')
    tasks=list(product(cost,keys33,['normal','compound','delay','stuck','half','thin']))
    p.update(strategy_id='Z8.J33-factorial',variants=keys33,parameters=dict(tasks=tasks,events=groups()),
      data_visibility=dict(parent=verified(runpath),plan=verified(out),code=digest(Path(__file__))),
      scoring='观察到高压力日收益与风险同时增加后追加的归因，不作参数选择。固定预算规则，分别移除一侧或两侧的351申请，不转给另一仓，保留所有其他行为，重放实际库存。分别评价全期及前后段相对对数增量、回撤与交互项。此诊断不具晋升资格。')
    freeze(ablation,p)
    rr=[]
    with ProcessPoolExecutor(5,initializer=boot,initargs=(state(),))as pool:
        for i,r in enumerate(pool.map(test,tasks)):
            rr.append(r)
            if i%10==0:print(i+1,len(tasks),flush=True)
    store(ablation/'paths.npz',dates=du.dates,**{n:np.stack([r[i]for r in rr])for i,n in enumerate(['nav','cal','legs','gross','multipliers'])})
    meta=[];items=[];ds=du.dates;ix=du.ctx['main','funded'].ix
    for i,(c,m,t)in enumerate(tasks):
        meta.append(dict(cost=c,mode=m,key=keys33[m],scenario=t))
        for label,l,h in spans:
            y=rr[i][0][l:h+1];d=rr[i][1][ix[l]:ix[h]+1]
            def gain(s):
                v=rr[tasks.index((c,s,t))][0]
                return np.log(v[h]/v[l])
            leg=np.sum(rr[i][2][l:h],axis=0)
            dd=1.-d/np.maximum.accumulate(d)
            items.append(dict(cost=c,mode=m,key=keys33[m],scenario=t,phase=label,cagr=gate.engine.nav_stats(y,ds[l:h+1])['cagr'],
                relative=np.expm1(gain(m)-gain('both')),versus_none=np.expm1(gain(m)-gain('none')),log_interaction=gain('both')-gain('crypto')-gain('v7')+gain('none'),
                dd=max(dd),n15=sum(np.maximum.reduceat(dd,np.flatnonzero(dd==0))>.15),n20=sum(np.maximum.reduceat(dd,np.flatnonzero(dd==0))>.20),
                cash=sum(leg),crypto=leg[0],semi=leg[1],third=leg[2]))
    rowsave(ablation,'index.csv',meta);rowsave(ablation,'summary.csv',items)
    finish(ablation,dict(count=len(tasks),forward=0));print(verified(ablation))
if __name__=='__main__':run()
