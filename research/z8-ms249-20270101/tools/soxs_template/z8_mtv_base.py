"""MS194–197. Four frozen round groups, official MS185EM as parent."""
import sys
sys.setrecursionlimit(10000)
from .z8_mtt_fit import *
from .z8_mtt_challenge import one,pick
from . import z8_mtt_fit as prior,z8_mtt_book_r1 as engine,z8_mtu_fit_r1 as archive
from . import z8_mts_core as core
home=R/'z8-ms194-197_20270101';cat=R.parent/'backtest_catalog'/home.name
plan,wtr,metal,fire,lean,matched,stress,tests,metrics,audit=[home/q for q in ['00-plan','01-wood','02-fire','03-restore','04-lean','05-match','06-risk','07-tests','08-metrics','09-audit']]
stages=[wtr,metal,fire,lean];groups=[['194W','194T'],['195F','195WF'],['196R','196WR','196A'],['197S','197L']]
D='D06';J='R010';controls=[B,D,J];active=sum(groups,[]);keys=controls+active
ids=prior.ids|{k:'Z8.MS'+k+'@0.1.0'for k in active}
extra={k+'-'+tag:ids[k].split('@')[0]+'-'+tag+'@0.1.0'for k in keys for tag in ['risk','low','high','late','noHype','noProxy','same','may']+[f'E{i:02}'for i in range(14)]}
extra.update({j:'Z8.MS197-'+j+'@0.1.0'for j in ['roll','expand','rollSafe','expandSafe']})
codes=prior.codes
def sealed(p):
    if not(p/'results.json').exists():return False
    h=verify(p)
    assert read(cat/p.name/'backtest_record.json')['artifacts_sha256']==dict(protocol=digest(p/'protocol.json'),results=h)
    info=read(p/'protocol.json')['data_visibility']
    for n,sha in info['code'].items():assert digest(Path(__file__).with_name(n))==sha,n
    for n,sha in info['parents'].items():assert digest(R/n/'results.json')==sha,n
    return True
def freeze(p,refs,detail):
    assert __debug__ and not (p/'protocol.json').exists()
    p.mkdir(exist_ok=True,parents=True)
    code={f.name:digest(f)for t in ('z8_mtv_*.py','z8_hype_floor.py','z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS194-197-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
      parameters=dict(crypto=codes,events=breaks,base=1.075,scenarios=scenes,detail=detail),
      data_visibility=dict(code=code,parents={str(q.relative_to(R)):digest(q/'results.json')for q in refs},registration='3f469be15e39657cd4f83e5ba0383cd25bfd5bd0efa20b42e38876f7e5942dcc',calendar='按冻结共同日和UTC20加密截止、短市可见时间，分钟只用于执行与压力。首109代理，2021-10-06起1300期原启动库存，原生94期另列。'),
      execution='固定75000 U，净收益复合。正式MS185EM原调拨前参考净值、资金份额时钟和基础申请，在正式MS185EM之上分别重走持有资格、仓龄、增强、三仓预留、半导体净额、资金费、借贷、调拨、345模拟挂单与在途。保留所有硬限制，原持有资格与新增预算分开，统一压力去重计量。',
      scoring='z8-risk-review@1.1.0。双成本共同收盘Calmar各自严格优于对照，排名取较低值。日历回撤含周末，等名义只归因。历史已见，无自动晋升或委托。'))
def end(p,**kw):
    z.finish(p,dict(promoted=False,orders=False,**kw))
    q=cat/p.name/'backtest_record.json';q.parent.mkdir(exist_ok=True,parents=True)
    z.write_frozen(q,dict(strategy_id=read(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=verify(p))))
    print('sealed',p.name,flush=True)
def fail(p):
    if not(p/'results.json').exists():z.write_frozen(p/'failed_run.json',dict(error=traceback.format_exc()[-2800:],protocol=digest(p/'protocol.json')))

def folder(k):return prior.raw if k in controls else next(p for p,g in zip(stages,groups)if k in g)
def path(c,k,mm=False):return load(fp(folder(k),c,k,'normal-mm' if mm else 'normal'))

coverage=home/'00-support'
@lru_cache(2)
def signals(c):
    ref,z0,ok=j.panel(c)
    # Use exactly the frozen as-of panel, zero before admission.
    g=z0[cut:-1].copy()
    assert len(g)==1300 and not np.any(g[:982,2,:])
    return g,ok[cut:-1],ref[cut:-1]
def cover(c):
    gt=engine.motor.Gate
    method=gt.start;log=[]
    def start(self,i,total,snap,common):
        if i==0:log.clear()
        assert len(log)==i
        log.append((snap[:,1:4].copy(),common[1:4].copy()))
        return method(self,i,total,snap,common)
    with patch.object(gt,'start',start):
        x,mm=engine.replay(c,j.intent(c,B),minute=True,guard=False)
    for k,v in path(c,B).items():np.testing.assert_array_equal(x[k],v,err_msg=k)
    for k,v in path(c,B,True).items():np.testing.assert_array_equal(mm[k],v,err_msg=k)
    assert len(log)==1300
    snap=np.stack([q[0]for q in log]);plan0=np.stack([q[1]for q in log])
    np.testing.assert_allclose(snap[:,4],snap[:,0]*(snap[:,1]-snap[:,2]),atol=1.e-6)
    z0,ok,ref=signals(c)
    ready=(plan0>1.e-10)&ok;held=snap[:,0]>1.e-10
    pos=snap[:,4]>1.e-9
    w20=z0[:,:,10];w5=z0[:,:,5]
    counts=[]
    for n,mask,universe in [('trend',w20>0,ready),('lead',z0[:,:,11]>0,ready),('repair',w5>0,ready&(w20<0)),('profit',pos,ready&held),('carry',pos&(w20>0),ready&held),('new',~np.vstack([np.zeros((1,3),bool),ready[:-1]]),ready)]:
        for side in [0,1]:
            selected=universe&(mask==bool(side))
            ii=np.where(selected.any(1))[0]
            counts.append(dict(cost=c,tag=n,side=side,legs=int(selected.sum()),days=len(ii),dev=int(sum(ii<813)),late=int(sum(ii>=813)),post=int(sum(ii>=982)),clusters=int(len(ii)>0)+int(sum(np.diff(ii)>21))))
    z.store(coverage/(c+'.npz'),snap=snap,request=plan0,panel=z0,admitted=ok,btc=ref)
    return counts
def run():
    if sealed(coverage):return
    from . import z8_ms185em_official as official
    assert official.identity()['strategy']==ids[B]==read(Path('runbooks/official-portfolio-review.json'))['strategy']
    src=archive.cat/'MS193.binding.json';assert digest(src)=='d5e193f85a7cf46841e6368dfec19da38b5ce557dadb589e7d911717baa49c99'
    for k,h in read(src)['seals'].items():assert verify(archive.home/k)==h
    assert prior.sealed(prior.raw)
    freeze(coverage,[prior.raw,archive.audit,j.I],dict(why='只复现原版既有完整账本取得模拟浮盈和入场覆盖，不搜索候选。按同一币相对零线统计两侧支持。'))
    try:
        with ProcessPoolExecutor(2)as pool:out=sum(pool.map(cover,costs),[])
        csvout(coverage,'counts',out);end(coverage)
    except Exception:fail(coverage);raise
if __name__=='__main__':run()