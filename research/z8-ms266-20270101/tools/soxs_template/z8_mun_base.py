"""MS261–265. Frozen headroom diagnostics, never a promotion tournament."""
from .z8_mua_fit import *
from . import z8_mua_fit as ua,z8_mtv_fit_r1 as wf,z8_mtz_fit as lateZ,z8_mtt_fit as dcore,z8_jms108_design as hist,z8_jms108_model as btcModel
from . import z8_mum_fit as priorC,z8_muc_fit_r2 as oldC,z8_mud_model as original
from .z8_mul_serial import serial
from . import z8_mul_book as led
home=R/'z8-ms261-265-elements_20270101';cat=R.parent/'backtest_catalog'/home.name
coverageC,planC,parityC,rawC,matchC,analysisC,checkC=[home/t for t in ('00-input','00-plan','00-check','01-probes','02-risk','03-ceiling','04-checks')]
cycle=R/'z8-wx02-cycle_20261226'
standard=R/'z8-wx41-review_20261227'
G='254C';anchors=[B,G]
elements=['261W','262M','263F','264E','265K']
title=dict(zip(elements,'水木火土金'))
labels=dict(zip(elements,['兑现退出','修复参与','扩张增持','回撤承载','尾部约束']))
modes=['raw','risk'];limit200=2.;alarm=1.
variants=[k+t for k in elements for t in ('1','2')]
ids={k:priorC.ids[k] for k in anchors}|{b+'-'+k:'Z8.MS'+k+'-on'+b+'@0.1.0' for b in anchors for k in variants+['off']}
extra={k+'-risk':v.replace('@','-risk@')for k,v in ids.items()if '-'in k}
def ref(c,b,mode='raw',mm=False):return priorC.book(c,b,mode,mm)
def targetVol(c):return priorC.targetVol(c)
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
    code={f.name:digest(f)for t in ('z8_mun_*.py','z8_mum_*.py','z8_mul_*.py','z8_muk_*.py','z8_muj_*.py','z8_mui_*.py','z8_mtf_proof.py','z8_mtq_model.py','z8_jx43_guard.py','z8_jx124_engine.py','z8_muh_*.py','z8_mug_*.py','z8_cw08_stock_r2.py','z8_mtf_model.py','z8_mtf_run.py','z8_muf_*.py','z8_mue_*.py','z8_mts_core.py','z8_mts_model.py','z8_mud_*.py','z8_muc_*.py','z8_mub_*.py','z8_mua_*.py','z8_mtz_*.py','z8_mty_*.py','z8_mtx_*.py','z8_mtw_base.py','z8_mtv_*.py','z8_hype_floor.py','z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py','z8_msy_math.py','z8_msz_capital.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS265-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
      parameters=dict(crypto=codes,events=breaks,base=1.075,scenarios=['normal'],detail=detail),
      data_visibility=dict(code=code,parents={str(q.relative_to(R)):digest(q/'results.json')for q in refs},registration='3f469be15e39657cd4f83e5ba0383cd25bfd5bd0efa20b42e38876f7e5942dcc',calendar='按冻结共同日和UTC20加密截止、短市可见时间，分钟只用于执行与压力。首109代理，2021-10-06起1300期原启动库存，原生94期另列。'),
      execution='固定75000 U，净收益复合。正式MS185EM原调拨前参考净值、资金份额时钟和基础申请，在正式MS185EM之上分别重走持有资格、仓龄、增强、三仓预留、半导体净额、资金费、借贷、调拨、345模拟挂单与在途。保留所有硬限制，原持有资格与新增预算分开，统一压力去重计量。',
      scoring='仅估算五行职责与有限干预空间。双成本、两基线、等风险。时间段先知估计放宽切换与状态连续约束。已见历史，非策略选型、不晋升。'))
def end(p,**kw):
    z.finish(p,dict(promoted=False,orders=False,**kw))
    q=cat/p.name/'backtest_record.json';q.parent.mkdir(exist_ok=True,parents=True)
    z.write_frozen(q,dict(strategy_id=read(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=verify(p))))
    print('sealed',p.name,flush=True)
def fail(p):
    if not(p/'results.json').exists():z.write_frozen(p/'failed_run.json',dict(error=traceback.format_exc()[-2800:],protocol=digest(p/'protocol.json')))




@lru_cache(2)
def clock():
    with np.load(cycle/'clock.npz')as f:
        assert list(f['dates'])==list(dates[cut:])
        return np.stack([f['mix'+str(i)][:-1]for i in [5,21,42]],1)
def run():
    if sealed(coverageC):return
    assert read(Path('runbooks/official-portfolio-review.json'))['strategy']==ids[B]
    for q in (standard,cycle):verify(q)
    binding=read(priorC.cat/'MS260.binding.json')
    for tag,h in binding['seals'].items():assert verify(priorC.home/tag)==h
    assert all(priorC.sealed(p)for p in [priorC.metricsC,priorC.fitC])
    freeze(coverageC,[standard,cycle,priorC.metricsC,priorC.fitC,priorC.pressC],dict(goal='按 WX41 职责，先核对时钟、风险和执行支持度。各版本从同一真实可见的独立双核等权市场指数读取周期。',source=binding['report']))
    try:
        rows=[]
        for c in costs:
            for b in anchors:
                x=ref(c,b);v=x['nav'][cut:-1];dd=1.-v/np.maximum.accumulate(v)
                y=x['order'];sell=y[:,1:,0].sum(1);late=sell-y[:,1:,1].sum(1)
                price=engine.a.risk_fn(S);stress=np.array([price(abs(u),o)for u,o in zip(x['goal'],x['decision'][:,22])])
                v0=clock();flags={'sell':sell>0,'residual':late>1.e-6,'both':(sell>0)&(y[:,0,0]>0),'wood':v0[:,1]==0,'fire':v0[:,1]==1}
                flags.update({'dd'+str(i):dd>=i for i in [.025,.05,.075]})
                flags.update({'stress'+str(i):stress>=i for i in [.80,.85,.90]})
                for label,side in flags.items():
                    for bit in (0,1):
                        i=np.flatnonzero(side==bit)
                        rows.append(dict(key=b,cost=c,tag=label,side=bit,n=len(i),train=sum(i<813),dual=sum(i<982),post=sum(i>=982),start=int((side==bit)[0])+sum(np.diff((side==bit).astype(int))>0)))
                z.store(coverageC/(c+'-'+b+'.npz'),cycle=v0,dd=dd,stress=stress)
        csvout(coverageC,'support',rows)
        end(coverageC,n=len(rows))
    except Exception:fail(coverageC);raise
if __name__=='__main__':run()
