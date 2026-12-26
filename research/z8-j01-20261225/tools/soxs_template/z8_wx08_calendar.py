"""WX08 calendar-matched blocked sell diagnostic. Do not infer a failure probability."""
from .z8_wx08_check import *
from . import z8_wx07_risk_r2 as core,z8_wx08_eval_r2 as primary
from .z8_wx06_eval import metric
challenge=R/'z8-wx08-calendar_20261226'
def patched(src):
    src=core.edit(src);s='elif cap<1 and (cap>0 or rotate):'
    assert src.count(s)==1
    return src.replace(s,'elif cap<1 and (cap>0 or blocked[i]):')
compile_fn=lru_cache(None)(fixed.locally(core.instrument.__wrapped__,edit=patched))
def rerun(task):
    c,k,h=task
    z=np.load(path(h,c,'stuck'))['stage']
    locked=(z[:,5]>0)&(z[:,6]>0)
    def inst(amt,fix):return fixed.locally(compile_fn(amt,fix),blocked=locked)
    y=fixed.locally(core.execute,instrument=inst)(c,k,'stuck')
    d=observe(y,c);o,p,b=flowdetail(y)
    d.update(sales=o,peaks=p,bought=b,stage=y.stage,first=peaks(y),severe=heavy(y)[1][:,:2],chosen=y.source['chosen'])
    assert o[locked,:,:,2].sum()<1.e-6
    if k==h:
        with np.load(path(k,c,'stuck'))as v:np.testing.assert_array_equal(y.nav,v['nav'])
    return d
def run():
    challenge.mkdir(exist_ok=True)
    p=read_json(out/'protocol.json')
    p.update(strategy_id='Z8.WX08-calendar',data_visibility=dict(parent=verified(primary.final),code=digest(Path(__file__))))
    p['parameters'].update(reason='事后反证。常规旧仓受阻情景随每个策略自己的换仓日变化。改用J01、B50各自受阻路径上同时有买入和卖出请求的日期，向所有候选同步施加卖单完全受阻。用于诊断，不能用于交易指令。两套日期不择优。')
    freeze(challenge,p)
    jobs=list(product(cost,['J01','B50'],main))
    jobs=[(c,k,h)for c,h,k in jobs]
    ds=read_json(du.signal.sleeves/'ledger.json')['main']['dates'];D=np.array([(date.fromisoformat(d)-date.fromisoformat(ds[0])).days for d in ds])
    C=dict(np.load(study/'clock.npz'))
    tab=[];daily=[];nav=[];clocks0=[]
    with ProcessPoolExecutor(2,initializer=base.boot,initargs=(base.prepare(),))as pool:
        for (c,k,h),z in zip(jobs,pool.map(rerun,jobs)):
            if k=='J01':
                ref=z
                st0=np.load(path(h,c,'stuck'))['stage']
                blocked=(st0[:,5]>0)&(st0[:,6]>0)
                for i in np.flatnonzero(blocked):clocks0.append(dict(cost=c,anchor=h,i=i,signal=ds[i]))
            for phase,l,r in spans:
                info=dict(i=len(nav),cost=c,key=k,anchor=h,phase=phase)
                tab.append(metric(z,ref,ds,C,D,[],l,r,info)|primary.extra(z,ref,l,r,ds))
            nav.append(z['nav'])
            for i in np.flatnonzero((z['peaks'][:,2]>=.85)|((np.array(ds[:-1])>='2023-11-09')&(np.array(ds[:-1])<='2023-11-16'))):
                daily.append(dict(cost=c,key=k,anchor=h,day=ds[i],blocked=int(blocked[i]),first=z['first'][i,1],peak=z['peaks'][i,2],newfirst=z['peaks'][i,3],severe=z['severe'][i,0],buy=z['stage'][i,5],sell=z['stage'][i,6],sold=z['sales'][i,:,:,1].sum(),bought=z['bought'][i]))
    rowsave(challenge,'dates.csv',clocks0);rowsave(challenge,'daily.csv',daily);rowsave(challenge,'summary.csv',tab)
    store(challenge/'paths.npz',nav=np.stack(nav))
    finish(challenge,dict(paths=len(jobs),forward=0));print(verified(challenge))
if __name__=='__main__':run()
