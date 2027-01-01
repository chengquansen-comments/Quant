"""MS280-283 frozen design. Never touches live state."""
import sys
sys.setrecursionlimit(max(sys.getrecursionlimit(),6000))
from . import z8_mus_book_r1 as b
from . import z8_ms275e_official as registration
from .z8_muq_base import R,S,N,train,cut,dates,days,phases,scenes,breaks,z,verify,read,digest,costs,np
from pathlib import Path
import traceback
from tools.data_center.storage import atomic_write

HOME=R/'z8-ms280-283-btc-leverage_20270102'
CAT=R.parent/'backtest_catalog'/HOME.name
P=HOME/'00-design'
D=HOME/'01b-screen'
M=HOME/'02-match'
T=HOME/'03-execution'
V=HOME/'04-review'
F='275E';B='280B';L='281L';J='282J'
primary=[F,B,L,J]
# (core base, maximum EM multiplier, independent BTC, BTC request factor)
models={F:(1.075,1.45,False,1.), B:(1.075,1.45,True,1.),
        L:(1.5,2.25,False,1.),J:(1.5,2.25,True,1.),
        '283A':(1.5,1.45,False,1.),'283E':(1.075,2.25,False,1.),
        '283AB':(1.5,1.45,True,1.),'283EB':(1.075,2.25,True,1.)}
for k,btc in [(L,False),(J,True)]:
    for suffix,a,v in [('lo',1.25,1.85),('hi',1.75,2.65),('max',2.,3.)]:
        models[k+suffix]=(a,v,btc,1.)
for k in [B,J]:
    for suffix,amp in [('thin',.8),('wide',1.2)]:models[k+suffix]=(*models[k][:3],amp)
ids={k:'Z8.MS'+k+'@0.1.0' for k in models}
extensions={k+'-'+v:'Z8.MS'+k+'-'+v+'@0.1.0' for k in models if k!=F for v in ['risk','omit1','omit3']}
def seal(p):
    h=verify(p)
    assert read(CAT/p.name/'backtest_record.json')['artifacts_sha256']=={'protocol':digest(p/'protocol.json'),'results':h}
    return h
def finish(p,**kw):
    z.finish(p,dict(orders=False,promoted=False,**kw))
    d=CAT/p.name;d.mkdir(parents=True,exist_ok=True)
    obj=dict(strategy_id=read(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=verify(p)))
    if not (d/'backtest_record.json').exists():z.write_frozen(d/'backtest_record.json',obj)
    seal(p)
def freeze(p,parents,detail):
    p.mkdir(parents=True,exist_ok=True)
    src={f.name:digest(f) for f in Path(__file__).parent.glob('z8_mus_*.py')}
    src.update({n:digest(Path(__file__).with_name(n)) for n in ['z8_muc_model.py','z8_muc_book_r2.py','z8_muq_book_r1.py','z8_mts_core.py','z8_mts_model.py','z8_mur_family.py','z2_robustness.py']})
    z.freeze(p,dict(strategy_id='Z8.MS280-283-'+p.name,strategy_version='0.1.0',variants=ids|extensions,
      baseline=ids[F],capital=S,costs={'main':.001,'stress':.003},
      windows={k:[dates[l],dates[h],h-l] for k,(l,h) in phases.items()},
      parameters=dict(models=models,primary=primary,scenarios=scenes,events=breaks,detail=detail),
      data_visibility=dict(code=src,registration=digest(registration.REC),parents={str(q.relative_to(R)):verify(q) for q in parents},
      clock='纽约原共同收盘和 UTC 20 加密截止，沿用原短市可见规则。仅日级决策，下窗执行。不得用分钟生成信号。HYPE 2025-09-05 实际入篮。'),
      execution='主压10及30基点，75000 U固定执行，净值按日复合，资金费调拨借贷与挂单保持原账本。前109期代理保持不动，1300期按新规则。保持原上游份额、第三仓、加密卖出步速和硬限制。',
      scoring='训练为执行前813期，后487期仅检验。原始及等风险分别看主压共同收盘Calmar取低，要求双档严格胜、索提诺不退，原始双档年化增20点或回撤降5点为实质。200%上限含1.3压力与1.5固定，100%预警。HYPE四格逐项终值、Calmar不低、日历回撤不高。按z8-risk-review@1.1.0、z8-hype-floor@1.0.0和原稳健门槛，未通过或缺证不得晋升。历史已见。'))
def design():
    if (P/'results.json').exists():return seal(P)
    reg=registration.identity()
    assert reg['strategy']==ids[F]==read(Path('runbooks/official-portfolio-review.json'))['strategy']
    assert digest(registration.REC)=='415035a8f0b359939dc2e959a9c3dae3b1a8d3ae41812fa285389347cb6d3d65'
    roots=[b.coverageC,b.stages[2],b.pressC,b.home/'06b-pressure',b.oldC.coverageC,b.oldC.home/'02b-replace']
    counts=[]
    for base,key in [(b.home,'MS275'),(b.oldC.home,'MS220')]:
        binding=read(CAT.parent/base.name/(key+'.binding.json'))
        assert digest(base/'report.md')==binding['report']
        for r in roots:
            if r.parent==base:assert verify(r)==binding['seals'][r.name]
    for c in costs:
        unit=b.oldC.panel(c);ref=b.raw(c,F);old=b.load(b.oldC.home/'02b-replace'/(c+'-217W-normal.npz'))
        np.testing.assert_allclose(unit['state'][:-1],old['btcUnit'][:,:5],atol=1.e-12)
        np.testing.assert_allclose(b.features(c)['base'][cut:,0],unit['request'][:,0],atol=1.e-12)
        for name,q in [('独立许可',unit['state'][:-1,2]>0),('轮换',ref['nativeBTC'][:,0]>0),('增强超过25点',np.max(ref['conditional'][:,12:14],1)>1.25+1e-10)]:
            v=q[:train-cut];counts.append([c,name,int(v.sum()),int((~v).sum()),int(sum(v&~np.r_[False,v[:-1]]))])
    freeze(P,roots,dict(coverage=counts,order=['双核基础','EM总上限','独立BTC','BTC强度'],
        hypothesis='独立趋势可能利用闲置余额。若放大收益仅来自波动、使回撤增长更快、入篮后失效或旧仓挤占，则否决。只用原217W的20及63日、八分之一升四分之一降，替掉轮换，不挤出三币。ETH、SOL、HYPE同规则。基础同时改变双核，EM只改趋势条件上限，原85%及其他硬审批不变。',
        selection='用户点名三种机制各一个固定代表，双核1.50与EM2.25，无后验重选。先日级筛查及无分钟盯市回放，固定三对照完整复核执行和极端风险，未入围仅作指定反证。邻档含1.25、1.75和2.0，拆分基础与EM、BTC规模0.8和1.2，不替补。开发榜按主压较低Calmar，仅用于描述。',
        match='保持条件上限、BTC开关与预算，按训练逐成本校准双核共用基础倍率至正式波动，0.65到1.60，至多7次，误差0.5%。同一上限、BTC和预算路径复用。后段不改。等名义仅归因。',
        robustness='固定原13段及滚动63分组，首尾126和252期、年分、后487、累计家族八块PBO及DSR，单段30%前三60%及邻档70%。对代表撤最佳和前三段，延迟一期、部分成交、换仓积压和先买后卖，模拟在途，训练后固定观察。失败不替换。'))
    finish(P,coverage=counts)
def fail(p):
    if not (p/'failed_run.json').exists():z.write_frozen(p/'failed_run.json',dict(error=traceback.format_exc()[-2000:],protocol=digest(p/'protocol.json') if (p/'protocol.json').exists() else None))
if __name__=='__main__':design()
