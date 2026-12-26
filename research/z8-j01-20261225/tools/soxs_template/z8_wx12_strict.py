"""WX12 sensitivity: a partially cancelled request is never counted as physically completed."""
from .z8_wx11_reserve import *
from . import z8_wx11_velocity as clock
from .z8_wx03_review_r2 import risk
from collections import Counter
strict=R/'z8-wx12-strict_20261226'
focus=main+['T95','K95']
def classify(r):
    return ('mixed'if float(r['executed'])>1.e-9 else 'withdrawn') if float(r['withdrawn'])>1.e-9 else r['status']
def prepare_inputs():
    all0=data(exitroot,'episodes')
    for c in cost:
        with np.load(estimate/(c+'.npz'))as z:
            ds=z['dates'].tolist();vel=z['speed'];t=z['clock']
        orders=[r for r in all0 if r['key']=='J01'and r['case']=='normal'and r['cost']==c]
        for r in orders:r['status']=classify(r)
        clock0=read_json(R/'z8-embed-tape_20261224'/'clock.json')['terms']
        opened=np.array([s[1]<s[2]<s[1]+1440 for s in clock0])
        q,h,info,rows=fc.train(orders,t,opened,vel,ds[:-1],clock0,ds,[])
        store(strict/(c+'.npz'),q=q,hours=h)
@lru_cache(None)
def revised(c,two):
    assert not two
    with np.load(strict/(c+'.npz'))as z:return np.nan_to_num(z['q'],nan=0.).max(1),z['hours']
def task(entry):
    c,k=entry
    y=execute(c,k)
    with np.load(path(k,c))as z:np.testing.assert_array_equal(z['nav'],y.nav)
    seq,combined=clock.observe_paths(y,c)
    for r in seq+combined:r['key']=k
    for r in seq:r['status']=classify(r)
    if k in refs or k[0] in 'KS':return seq,combined,None
    a=fixed.locally(replay(),bank=revised)(c,k)
    o,p,b=flowdetail(a);h=heavy(a)[1]
    return seq,combined,(a.nav,a.calendar,p,h,a.risk_budget)
def run():
    strict.mkdir(exist_ok=True)
    p=read_json(out/'protocol.json')
    config={k:'Z8.WX12-strict-'+k+'@0.1.0'for k in focus if k not in refs and k[0]not in 'KS'}
    p.update(strategy_id='Z8.WX12-strict',variants=config,data_visibility=dict(parent=verified(out),speed=verified(estimate),timer=verified(clock.measure),script=digest(Path(__file__))))
    p['parameters'].update(diagnostic='首次按剩余任务结束口径含部分撤回批次。此处另以初始原量全部卖完为完成，未完成严格区分部分撤回、全撤、样本截尾。复核原量完成分位。对含时间估计的主规格及T95，把任何撤回保守按72小时重算整个估计和组合，同一日序，无新参数、不追认走步选择。另对同日同类退出逐分钟同步汇总最大不利损失。')
    freeze(strict,p);prepare_inputs()
    entries=list(product(cost,focus));summary=[];daily=[];delta=[];paths=[];cal0=[];cohorts=[]
    with ProcessPoolExecutor(3,initializer=base.boot,initargs=(base.prepare(),))as pool:
        for i,((c,k),(seq,merged,b))in enumerate(zip(entries,pool.map(task,entries))):
            daily+=merged;cohorts+=seq
            for ph,l,h in spans:
                for kind in ('cut_lot','clear','inventory'):
                    s=[r for r in seq if l<=r['i']<h and r['kind']==kind]
                    if not s:continue
                    stats=ex.quant(s)
                    counts=Counter(t['status']for t in s)
                    stats.update(mixed=counts['mixed'],withdrawn=counts['withdrawn'],revised=counts['mixed']+counts['withdrawn'])
                    assert stats['complete']+stats['revised']+stats['censored']==len(s)
                    summary.append(dict(cost=c,key=k,phase=ph,kind=kind,**stats))
            if b is not None:
                v,u,peak,ext,risk0=b
                baseline=np.load(path('J01',c))['nav']
                old0=np.load(path(k,c))['nav']
                delta.append(dict(i=len(paths),cost=c,key=k,rel=v[-1]/baseline[-1]-1,change=v[-1]/old0[-1]-1,dd=risk(u)['dd'],stress=max(peak[:,2]),fail=sum(ext[:,0]>=1.),mean=risk0[:,7].mean()))
                paths.append(v);cal0.append(u)
            if i%5==0:print(i,flush=True)
    rowsave(strict,'events.csv',cohorts);rowsave(strict,'summary.csv',summary);rowsave(strict,'daily.csv',daily);rowsave(strict,'sensitivity.csv',delta)
    store(strict/'nav.npz',nav=np.stack(paths),cal=np.stack(cal0))
    finish(strict,dict(paths=len(paths),forward=0));print(verified(strict))
if __name__=='__main__':run()
