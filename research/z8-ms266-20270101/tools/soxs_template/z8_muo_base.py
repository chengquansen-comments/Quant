"""MS266–269. Incremental second tranche on the official strategy."""
from .z8_mua_fit import *
from . import z8_mua_fit as ua,z8_mtv_fit_r1 as wf,z8_mtz_fit as lateZ,z8_mtt_fit as dcore,z8_jms108_design as hist,z8_jms108_model as btcModel
from . import z8_mum_fit as priorC,z8_muc_fit_r2 as oldC,z8_mud_model as original
home=R/'z8-ms266-269-woodfire_20270101';cat=R.parent/'backtest_catalog'/home.name
planC,coverageC,*rest=[home/q for q in ['00-plan','00-input','01-probe','02-confirm','03-carry','04-lean','05-match','06-pressure','07-metrics','08-checks','09-family','10-audit','11-delay','12-attribution']]
stages=rest[:4];fitC,pressC,metricsC,testsC,familyC,auditC,lagC,attrC=rest[4:]
D='D06';J='R010';W='195WF';L='210L'
G='254C';T='266P';M='267M';F='267C';H='268F';K='269L'
anchors=[B,G]
groups=[[T],[M,F],[H],[K]]
variants=sum(groups,[]);subjects=anchors+variants
labels=dict(zip(variants,['只留首步','固定比例追加对照','修复确认后追加','扩张期保护性延续','单一效率精简']))
parent=lambda k:{T:B,M:T,F:T,H:F,K:H}.get(k,k)
ids={k:priorC.ids[k]for k in anchors}|{k:'Z8.MS'+k+'@0.1.0'for k in variants}
extra={k+'-'+x:'Z8.MS269-'+k+'-'+x+'@0.1.0'for k in subjects for x in ['risk','low','high','expand','roll','remove1-main','remove3-main','remove1-stress','remove3-stress','off']}
modes=['raw','risk'];limit200=2.;alarm=1.
host={k:priorC for k in anchors}
def folder(k):return priorC.folder(k)if k in anchors else stages[int(k[:3])-266]
def raw(c,k,mm=False):
    if k in (B,D,J):return load(fp(dcore.raw,c,k,'normal-mm'if mm else 'normal'))
    return load(fp(folder(k),c,k,'normal-mm'if mm else 'normal'))
def targetVol(c):return vol(raw(c,B),cut)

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
    code={f.name:digest(f)for t in ('z8_muo_*.py','z8_mun_*.py','z8_mum_*.py','z8_mul_*.py','z8_muk_*.py','z8_muj_*.py','z8_mui_*.py','z8_mtf_proof.py','z8_mtq_model.py','z8_jx43_guard.py','z8_jx124_engine.py','z8_muh_*.py','z8_mug_*.py','z8_cw08_stock_r2.py','z8_mtf_model.py','z8_mtf_run.py','z8_muf_*.py','z8_mue_*.py','z8_mts_core.py','z8_mts_model.py','z8_mud_*.py','z8_muc_*.py','z8_mub_*.py','z8_mua_*.py','z8_mtz_*.py','z8_mty_*.py','z8_mtx_*.py','z8_mtw_base.py','z8_mtv_*.py','z8_hype_floor.py','z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py','z8_msy_math.py','z8_msz_capital.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS269-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
      parameters=dict(crypto=codes,events=breaks,base=1.075,scenarios=scenes,detail=detail),
      data_visibility=dict(code=code,parents={str(q.relative_to(R)):digest(q/'results.json')for q in refs},registration='3f469be15e39657cd4f83e5ba0383cd25bfd5bd0efa20b42e38876f7e5942dcc',calendar='按冻结共同日和UTC20加密截止、短市可见时间，分钟只用于执行与压力。首109代理，2021-10-06起1300期原启动库存，原生94期另列。'),
      execution='固定75000 U，净收益复合。正式MS185EM原调拨前参考净值、资金份额时钟和基础申请，在正式MS185EM之上分别重走持有资格、仓龄、增强、三仓预留、半导体净额、资金费、借贷、调拨、345模拟挂单与在途。保留所有硬限制，原持有资格与新增预算分开，统一压力去重计量。',
      scoring='z8-risk-review@1.1.0。先列1.075原倍率净年化和日历回撤。固定正式训练波动。配平双成本共同收盘Calmar各自严格优于正式，较低值另列。日历回撤含周末，等名义只归因。历史已见，无自动晋升或委托。'))
def end(p,**kw):
    z.finish(p,dict(promoted=False,orders=False,**kw))
    q=cat/p.name/'backtest_record.json';q.parent.mkdir(exist_ok=True,parents=True)
    z.write_frozen(q,dict(strategy_id=read(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=verify(p))))
    print('sealed',p.name,flush=True)
def fail(p):
    if not(p/'results.json').exists():z.write_frozen(p/'failed_run.json',dict(error=traceback.format_exc()[-2800:],protocol=digest(p/'protocol.json')))



from .z8_mul_serial import serial

from . import z8_mun_runs_r1 as previous,z8_muo_model as rule
def features():
    with np.load(previous.cycle/'clock.npz')as f:
        assert list(f['dates'])==list(dates[cut:])
        p=f['price'][2,:-1]
        v=f['volume'][:-1,1:]
        ph=f['mix21'][:-1]
    ok=priorC.inputsD('main')['ok']
    assert ok.shape==v.shape and not ok[:982,2].any()
    np.testing.assert_array_equal(ok,priorC.inputsD('stress')['ok'])
    assert not np.any(np.isfinite(v[:982,2]))
    return p,v,ok,ph
def run():
    if sealed(coverageC):return
    assert read(Path('runbooks/official-portfolio-review.json'))['strategy']==ids[B]
    for ref0,name in [(previous,'MS265'),(priorC,'MS260')]:
        binding=read(ref0.cat/(name+'.binding.json'))
        for tag,h in binding['seals'].items():assert verify(ref0.home/tag)==h
        for tag,p in [('report',ref0.home/'report.md'),('html',ref0.cat/(name+'.html')),('state',ref0.home/'state.json')]:assert digest(p)==binding[tag]
    assert digest(previous.home/'report.md')==read(previous.cat/'MS265.binding.json')['report']
    freeze(coverageC,[previous.cycle,previous.checkC,priorC.fitC,priorC.familyC,priorC.pressC],dict(scope='独立双核市场指数21和63均线，既有的成分币日成交额对前21日均值的比和当期合格集合。采用共同收盘已知数据，不取结果标签。正式MS185EM为唯一母版，MS254C只作对照。'))
    try:
        p,v,ok,ph=features()
        panel=rule.panel(p,v,ok,ph)
        valid=(ph==0)&(panel[:,2]>=2)
        indices=np.arange(len(valid))
        fixed=float(panel[valid&(indices<train-cut),7].mean())
        assert 0.<fixed<1.
        rows=[]
        for tag,flag in [('probe',ph==0),('later',valid),('progress',valid&(panel[:,4]>0)),('up',valid&(panel[:,5]>0)),('volume',valid&(panel[:,6]>=1)),('score',valid&(panel[:,7]>0)),('extension',(ph==1)&(panel[:,3]>0)&(panel[:,3]<=5))]:
            for side in [1,0]:
                i=np.flatnonzero(flag==bool(side))
                rows.append(dict(condition=tag,side=side,n=len(i),train=sum(i<813),dual=sum(i<982),post=sum(i>=982),clusters=len(set(panel[i,1])-{-1.})))
        csvout(coverageC,'support',rows)
        z.store(coverageC/'signal.npz',state=panel,price=p,ok=ok,volume=v,phase=ph)
        end(coverageC,matched=fixed,eligible=int(sum(valid&(indices<train-cut))),note='机械对照仅用前813期可能追加日的原始确认强度均值。实际审批与仓位未强制配平，差异单列。')
    except Exception:fail(coverageC);raise
if __name__=='__main__':run()
