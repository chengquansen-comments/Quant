"""MS207–210. Four frozen round groups, official MS185EM as parent."""
import sys
sys.setrecursionlimit(10000)
from .z8_mtt_fit import *
from .z8_mtt_challenge import one,pick
from . import z8_mtt_fit as prior,z8_mtt_book_r1 as engine,z8_mtv_fit_r1 as archive,z8_mtw_base as priorStudy,z8_mtx_fit as lastStudy,z8_mty_fit as studyY
from . import z8_mts_core as core
home=R/'z8-ms207-210_20270101';cat=R.parent/'backtest_catalog'/home.name
plan,wtr,metal,fire,lean,matched,stress,tests,metrics,audit=[home/q for q in ['00-plan','01-phase','02-sync','03-joint','04-lean','05-match','06-risk','07-tests','08-metrics','09-audit']]
stages=[wtr,metal,fire,lean];groups=[['207F','207R'],['208B','208D'],['209C','209G'],['210L','210S']]
D='D06';J='R010';E='Equal';controls=[B,D,J,E];active=sum(groups,[]);keys=controls+active
ids=prior.ids|{E:'Z8.MS199-EQ@0.1.0'}|{k:'Z8.MS'+k+'@0.1.0'for k in active}
extra={k+'-'+tag:ids[k].split('@')[0]+'-'+tag+'@0.1.0'for k in keys for tag in ['risk','low','high','late','noHype','noProxy','same','may']+[f'E{i:02}'for i in range(14)]}
extra.update({j:'Z8.MS210-'+j+'@0.1.0'for j in ['roll','expand','rollSafe','expandSafe']})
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
    code={f.name:digest(f)for t in ('z8_mtz_*.py','z8_mty_*.py','z8_mtx_*.py','z8_mtw_base.py','z8_mtv_*.py','z8_hype_floor.py','z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS207-210-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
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
    if k==E:return lastStudy.wtr
    return next(p for p,g in zip(stages,groups)if k in g)
def path(c,k,mm=False):return load(fp(folder(k),c,k,'normal-mm' if mm else 'normal'))


state_names=['同步走弱','低位修复','形成后回踩','趋势形成','深度调整','调整后回补','扩张转弱','趋势扩张']
def run():
    if sealed(coverage):return
    from . import z8_ms185em_official as formal
    assert formal.identity()['strategy']==read(Path('runbooks/official-portfolio-review.json'))['strategy']==ids[B]
    root=studyY.home;f=studyY.cat/'MS206.binding.json'
    assert digest(f)=='8de76e8d87cdde985e1dfe5d08dc6d0bbba69b606dacd820417c5c309422b720'
    for key,sha in read(f)['seals'].items():assert verify(root/key)==sha
    verify(root/'12-rare')
    for q,file in [('report',root/'report.md'),('state',root/'state.json'),('html',studyY.cat/'MS206.html')]:assert digest(file)==read(f)[q]
    freeze(coverage,[studyY.coverage,studyY.audit,studyY.matched,studyY.stress,prior.raw,archive.coverage,lastStudy.coverage],dict(sha=digest(f),scope='先核实周期及换档支持。不纳入方向阈值寻优。采用原已入篮集合的5、20、60个完整日线对数收益，方向以零为界，效率为累计对数收益除以每日绝对对数收益之和。先检查方向和状态覆盖，冻结后再评价未来收益。'))
    try:
        rows=[];info=[];daily=[]
        _,_,assets,opens,_=j.inputs()
        price=[{r[0]:r[1]for r in s}for s in assets]
        from datetime import date,timedelta
        for c in costs:
            data=load(lastStudy.coverage/(c+'.npz'));ok=data['ok'];ds=data['ds']
            snap=load(archive.coverage/(c+'.npz'));w=snap['request'];held=w>1.e-10
            assert np.all(ok|(~held))
            eff=np.zeros((*ok.shape,3));ps=np.zeros_like(w)
            for i,dt in enumerate(ds):
                days0=[(date.fromisoformat(str(dt))-timedelta(days=off)).isoformat()for off in range(60,-1,-1)]
                assert dt<=dates[cut+i]
                for a0 in np.flatnonzero(ok[i]):
                    assert dt>=opens[a0]
                    tape=np.array([price[a0][t] for t in days0]);assert min(tape)>0.
                    ps[i,a0]=tape[-1];lr=np.diff(np.log(tape))
                    for j0,n in enumerate((5,20,60)):eff[i,a0,j0]=lr[-n:].sum()/max(1.e-14,abs(lr[-n:]).sum())
            state=((eff>0)@np.array([1,2,4]));state[~ok]=-1
            count=np.maximum(ok.sum(1),1);breadth=((state==7).sum(1)-(state==0).sum(1))/count
            z.store(coverage/(c+'.npz'),**data,eff=eff,phase=state,price=ps)
            for key0,flag in [('fast',eff[:,:,0]>0.),('medium',eff[:,:,1]>0.),('slow',eff[:,:,2]>0.),('synchronous',np.broadcast_to((abs(breadth)==1)[:,None],ok.shape)),('mixed',np.broadcast_to((breadth==0)[:,None],ok.shape))]:
                for side in [0,1]:
                    loc=np.flatnonzero((held&(flag==bool(side))).any(1))
                    rows.append(dict(key=key0,cost=c,side=side,n=len(loc),episodes=int(len(loc)>0)+int(sum(np.diff(loc)>21)),pre=int(sum(loc<982)),post=int(sum(loc>=982))))
            for j0,coin in enumerate(('ETH','SOL','HYPE')):
                for h0,tag in enumerate(state_names):
                    loc=np.flatnonzero((state[:,j0]==h0)&held[:,j0])
                    info.append(dict(cost=c,leg=coin,code=h0,label=tag,n=len(loc),episodes=int(len(loc)>0)+sum(np.diff(loc)>21),train=sum(loc<813),pre=sum(loc<982),post=sum(loc>=982)))
                for i in np.flatnonzero(ok[:,j0]):
                    daily.append(dict(cost=c,day=dates[i+cut],asof=ds[i],leg=coin,phase=state[i,j0],e5=eff[i,j0,0],e20=eff[i,j0,1],e60=eff[i,j0,2],original=w[i,j0]))
            assert not ok[:982,2].any()
        csvout(coverage,'support',rows);csvout(coverage,'by_phase',info);csvout(coverage,'days',daily);end(coverage)
    except Exception:fail(coverage);raise
if __name__=='__main__':run()