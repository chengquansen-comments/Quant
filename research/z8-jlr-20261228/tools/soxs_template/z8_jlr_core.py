"""JLR. Fixed evidence boundary for the JPL37 reconstruction."""
from .z8_jpl_audit import *
from . import z8_jpl_study_r2 as original,z8_jmn_select as jm
from . import z8_jpl_layer as layer0
import sys,time
def outp(t):return R/('z8-jlr-'+t+'_20261228')
V=outp('semis');C=outp('trend')
anchor='JPL37'
refs=[base,anchor]
def version(k):return official.ID if k==base else pid(k)
def freeze0(f,part,params,detail,links=()):
    official.identity()
    f.mkdir(exist_ok=True)
    p=read_json(G/'protocol.json')
    baseline=verified(G);prev=verified(summary)
    ref={x.name:verified(x)for x in links}
    for x in [engine.L,engine.X,SV/'inside',JM/'02-targets']:
        assert verify(x)==p['data_visibility']['sources'][str(x.relative_to(R))]
    p.update(strategy_id='Z8.JLR-'+part,strategy_version='0.1.0',variants={k:version(k)for k in [*refs,*params]},baseline=official.ID,controls={k:version(k)for k in refs},
    parameters=dict(models=params,events=old.blocks,windows=spans,details=detail,inventory=booklet,
        rules='以JPL37为母版，固定原上游许可、份额与时钟，按全组合统一重算。市场指数由固定75000执行收益复合，现金另计。主压10/30bp，日历最大回撤，独立窗口共同收盘Calmar。保留15%及20%次数、深度回撤天数、资金费、调拨、占用、费用、尾部损失及成交量。半导体三账户，日级代理。第三仓次开，旧仓未退不释放。已见历史，禁止委托和自动晋升。',
        clocks='按完成的UTC20加密日线与纽约正式收盘较晚者决策，既有08时报价，分钟仅估成交，分界2025-09-05。禁止小时线买卖点。用原JPL37固定BTC周期、HYPE独立打分、非正常档、底部防守与314/355、345基础执行。',test='结构不超过20组，独立决策信号不超过35项。四个成本基线组合均以未四舍五入CAGR不低、日历最大回撤不高为目标，1e-10仅浮点。年化回撤各自与两个基线比较，全窗和分段分列。双成本最低Calmar作为排名，13段、逐年、首尾126/252、6/8块PBO、DSR与隔离一期扩窗、邻域、等名义和单移。保留负例，z2-robustness@1.0.0不减项。'),
    scoring='20组35项，主压净年化和回撤不输正式JYP06和母版JPL37。无独立前瞻不晋级。')
    p['data_visibility'].update(parent=baseline,review=prev,linked=ref,rebuild={s.name:digest(s)for s in Path(__file__).parent.glob('z8_jlr*.py')})
    freeze(f,p);print(f.name,flush=True)
def count(data0):
    a=np.array(data0,bool);r={}
    for t,v in [('on',a),('off',~a)]:
        r[t]=int(sum(v));r[t+'Runs']=int(sum(v&~np.r_[False,v[:-1]]))
    return r

