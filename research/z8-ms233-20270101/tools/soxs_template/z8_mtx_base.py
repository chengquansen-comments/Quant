"""MS199–202. Four frozen round groups, official MS185EM as parent."""
import sys
sys.setrecursionlimit(10000)
from .z8_mtt_fit import *
from .z8_mtt_challenge import one,pick
from . import z8_mtt_fit as prior,z8_mtt_book_r1 as engine,z8_mtv_fit_r1 as archive,z8_mtw_base as priorStudy,z8_mtx_model as policy
from . import z8_mts_core as core
home=R/'z8-ms199-202_20270101';cat=R.parent/'backtest_catalog'/home.name
plan,wtr,metal,fire,lean,matched,stress,tests,metrics,audit=[home/q for q in ['00-plan','01-overlap','02-residual','03-relay','04-lean','05-match','06-risk','07-tests','08-metrics','09-audit']]
stages=[wtr,metal,fire,lean];groups=[['199D','199C'],['200R','200DR'],['201P','201X','201A'],['202S','202L']]
D='D06';J='R010';E='Equal';controls=[B,D,J,E];active=sum(groups,[]);keys=controls+active
ids=prior.ids|{E:'Z8.MS199-EQ@0.1.0'}|{k:'Z8.MS'+k+'@0.1.0'for k in active}
extra={k+'-'+tag:ids[k].split('@')[0]+'-'+tag+'@0.1.0'for k in keys for tag in ['risk','low','high','late','noHype','noProxy','same','may']+[f'E{i:02}'for i in range(14)]}
extra.update({j:'Z8.MS202-'+j+'@0.1.0'for j in ['roll','expand','rollSafe','expandSafe']})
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
    code={f.name:digest(f)for t in ('z8_mtx_*.py','z8_mtw_base.py','z8_mtv_*.py','z8_hype_floor.py','z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS199-202-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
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
    if k in (B,D,J):return prior.raw
    if k==E:return wtr
    return next(p for p,g in zip(stages,groups)if k in g)
def path(c,k,mm=False):return load(fp(folder(k),c,k,'normal-mm' if mm else 'normal'))
def make(c):
    tape,_,assets,opens,last=j.inputs()
    ds=j.context(c)[2][cut:-1]
    maps=[{r[0]:r[2] for r in tape}]+[{r[0]:r[1]for r in s}for s in assets]
    out=np.zeros((1300,3,3));rho=out.copy();trend=np.zeros((1300,3));beta=trend.copy();masks=np.zeros_like(trend,bool)
    days0=np.array(sorted(maps[0]))
    import datetime
    for i,d in enumerate(ds):
        t=int(np.searchsorted(days0,d));window=days0[t-63:t+1]
        assert window[-1]==d and d<=dates[cut+i] and (datetime.date.fromisoformat(d)-datetime.date.fromisoformat(window[0])).days==63
        ok=[b for b in range(3)if d>=opens[b] and all(day in maps[1+b]for day in window)]
        if not ok:continue
        price=np.array([[maps[q][day]for q in [0,*[b+1 for b in ok]]]for day in window])
        assert np.all(price>0.)
        s,r,g,beta0=policy.features(np.diff(np.log(price),axis=0))
        out[i][np.ix_(ok,ok)]=s;rho[i][np.ix_(ok,ok)]=r
        masks[i,ok]=True;trend[i,ok]=g;beta[i,ok]=beta0
    assert not masks[:982,2].any()
    snap=load(archive.coverage/(c+'.npz'));w=snap['request']
    assert np.all((w<=1.e-12)|masks)
    counts=[]
    sold=np.diff(snap['snap'][:,0],axis=0,prepend=snap['snap'][:1,0])< -1.e-10
    for title,flag in [('positive',trend>0),('profit',snap['snap'][:,4]>0),('sold',sold),('joint',(trend>0)&(snap['snap'][:,4]>0)&sold.any(1)[:,None])]:
        for side in [0,1]:
            loc=np.where(((flag==bool(side))&(w>1.e-10)).any(1))[0]
            counts.append(dict(key=title,cost=c,side=side,n=len(loc),episodes=int(len(loc)>0)+int(sum(np.diff(loc)>21)),pre=int(sum(loc<982)),post=int(sum(loc>=982))))
    z.store(coverage/(c+'.npz'),cov=out,rho=rho,pulse=trend,beta=beta,ok=masks,ds=np.array(ds))
    return counts
def run():
    if sealed(coverage):return
    from . import z8_ms185em_official as official
    assert official.identity()['strategy']==read(Path('runbooks/official-portfolio-review.json'))['strategy']==ids[B]
    refs=[prior.raw,archive.coverage,archive.audit,priorStudy.results,j.I]
    for pub,prefix,sha in [(archive,'MS197','b240b58ba68743707515d8303c399c9ebbd3d4418b196fedb53235337ff59cb7'),(priorStudy,'MS198','65a48a86fd531681a4d3bc6774b374db760e122a42c852b4d448040da438ee25')]:
        f=pub.cat/(prefix+'.binding.json');assert digest(f)==sha
        for n,h in read(f)['seals'].items():assert verify(pub.home/n)==h
        for label,file in [('report',pub.home/'report.md'),('state',pub.home/'state.json'),('html',pub.cat/(prefix+'.html'))]:assert digest(file)==read(f)[label]
    freeze(coverage,refs,dict(method='原冻结现货日线及真实准入时点。63日负收益二阶矩和负收益相关。以同期BTC回报估计beta，过去20期对冲残差的方向效率。新上市预热不影响已入篮标的。先核对实际在仓、盈利、净卖出覆盖。'))
    try:
        counts=sum([make(c)for c in costs],[])
        csvout(coverage,'support',counts);end(coverage)
    except Exception:fail(coverage);raise
if __name__=='__main__':run()