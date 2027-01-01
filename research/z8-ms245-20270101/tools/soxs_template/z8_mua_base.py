"""MS211–214. Four frozen round groups, official MS185EM as parent."""
import sys
sys.setrecursionlimit(10000)
from .z8_mtt_fit import *
from .z8_mtt_challenge import one,pick
from . import z8_mtt_fit as prior,z8_mtt_book_r1 as engine,z8_mtv_fit_r1 as archive,z8_mtw_base as priorStudy,z8_mtx_fit as lastStudy,z8_mty_fit as studyY,z8_mtz_fit as studyZ
from . import z8_mts_core as core
home=R/'z8-ms211-214_20270101';cat=R.parent/'backtest_catalog'/home.name
plan,wtr,metal,fire,lean,matched,stress,tests,metrics,audit=[home/q for q in ['00-plan','01-room','02-queue','03-protect','04-lean','05-match','06-risk','07-tests','08-metrics','09-audit']]
stages=[wtr,metal,fire,lean];groups=[['211H','211U'],['212O','212Q'],['213P','213A'],['214L','214S']]
D='210S';J='R010';E='Equal';controls=[B,D,J,E];active=sum(groups,[]);keys=controls+active
ids=prior.ids|{D:studyZ.ids[D],E:'Z8.MS199-EQ@0.1.0'}|{k:'Z8.MS'+k+'@0.1.0'for k in active}
extra={k+'-'+tag:ids[k].split('@')[0]+'-'+tag+'@0.1.0'for k in keys for tag in ['risk','low','high','late','noHype','noProxy','same','may']+[f'E{i:02}'for i in range(14)]}
extra.update({j:'Z8.MS214-'+j+'@0.1.0'for j in ['roll','expand','rollSafe','expandSafe']})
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
    code={f.name:digest(f)for t in ('z8_mua_*.py','z8_mtz_*.py','z8_mty_*.py','z8_mtx_*.py','z8_mtw_base.py','z8_mtv_*.py','z8_hype_floor.py','z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS211-214-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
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

coverage=home/'00-input'
def folder(k):
    if k==D:return studyZ.lean
    if k in (B,J):return prior.raw
    if k==E:return lastStudy.wtr
    return next(p for p,g in zip(stages,groups)if k in g)
def path(c,k,mm=False):return load(fp(folder(k),c,k,'normal-mm' if mm else 'normal'))



def run():
    if sealed(coverage):return
    from . import z8_ms185em_official as formal
    assert formal.identity()['strategy']==read(Path('runbooks/official-portfolio-review.json'))['strategy']==ids[B]
    root=studyZ.home;f=studyZ.cat/'MS210.binding.json'
    assert digest(f)=='b491d5e48bae91c2c9ecd599b0da22cc948c313ea4edbcd9a41594862f036b26'
    for key,sha in read(f)['seals'].items():assert verify(root/key)==sha
    for q,file in [('report',root/'report.md'),('state',root/'state.json'),('html',studyZ.cat/'MS210.html')]:assert digest(file)==read(f)[q]
    freeze(coverage,[studyZ.coverage,studyZ.audit,studyZ.matched,studyZ.lean,studyZ.stress,prior.raw,archive.coverage],dict(binding=digest(f),scope='只从已封存的MS210S观测0.8和0.85原风控边界两侧的申请、审批、库存、净占用、超线和分段覆盖。分钟压力只供事后诊断，信号只用5、20、60个完整加密日线。'))
    try:
        rows=[];peaks=[]
        for c in costs:
            data=load(studyZ.coverage/(c+'.npz'))
            eff=data['eff'];ok=data['ok']
            vote=np.sign(eff).mean(2)
            mean=np.sum(np.where(ok,vote,0.),axis=1)/np.maximum(ok.sum(1),1)
            z.store(coverage/(c+'.npz'),**data,vote=mean)
            x=path(c,D);f0=x['allocationX'];mm=path(c,D,True)
            assert np.all((f0[:,:,0]<1.e-10)|ok)
            a0=x['approval'][:,2]
            total=f0[:,:,0].sum(1)
            extra=f0[:,:,1].sum(1)>total+1.e-10
            for name,flag in [('positive',mean>0.),('expanded',extra),('e80',a0>=.8),('e85',a0>=.85),('existing',(f0[:,:,10].sum(1)>=total)&extra),('clash',(x['goal'][:,4:]!=0).any(1)&extra)]:
                for side in [0,1]:
                    loc=np.flatnonzero((flag==bool(side))&(total>1.e-10))
                    rows.append(dict(key=name,cost=c,side=side,n=len(loc),episodes=int(len(loc)>0)+int(sum(np.diff(loc)>21)),pre=int(sum(loc<982)),post=int(sum(loc>=982))))
            for i in np.unique(np.r_[np.flatnonzero(mm['peak_buy_first']>=1.),mm['peak_buy_first'].argmax()]):
                for j0 in range(max(i-5,0),i+1):
                    peaks.append(dict(cost=c,day=dates[cut+j0],vote=mean[j0],held=f0[j0,:,10].sum(),request=total[j0],cycle=f0[j0,:,1].sum(),target=x['goal'][j0,1:4].sum(),proposed=x['limits'][j0,3],pending=mm['peak_pending'][j0],allFirst=mm['peak_buy_first'][j0],added=x['limits'][j0,1],allowed=x['limits'][j0,2]))
        csvout(coverage,'support',rows);csvout(coverage,'peak_history',peaks);end(coverage)
    except Exception:fail(coverage);raise
if __name__=='__main__':run()