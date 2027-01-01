"""Full MS185EM integrations. Research only, no private data or registry writes."""
import sys
sys.setrecursionlimit(max(9500,sys.getrecursionlimit()))
from . import z8_jms117_verify as j,z8_jms117_engine as ex,z8_jms117_audit as old,z8_jms117_common as norm
from .z8_jms117_design import S,N,train,dates,days,cut,R,B,a,z,breaks,costs,load,read,digest,table,csvout,save,verify,clock
from .z8_jms117_design import np,Path,lru_cache,patch,inspect,json,hashlib,ProcessPoolExecutor,defaultdict
from tools.data_center.storage import atomic_write
from . import z2_robustness as rb
import traceback,os
home=R/'z8-ms188-189_20270101';cat=R.parent/'backtest_catalog'/home.name
plan,raw,fit,stress,challenge,signal,robust,metrics,audit=[home/p for p in ('00-plan','01-raw','02-match','03-stress','04-challenge','05-signal','06-robust','07-metrics','08-audit')]
cand=['D06','R010'];keys=[B,*cand]
ids={B:'Z8.MS185EM@0.1.0','D06':'Z8.MS188D@0.1.0','R010':'Z8.MS189R@0.1.0'}
codes={k:j.ids[k]for k in cand}
extra={k+'-'+t:ids[k].split('@')[0]+'-'+t+'@0.1.0'for k in keys for t in ('joint','clean','noProxy','L','H','noGuard','guardOnly','flow','own','noHype')}
extra.update({t:'Z8.MS189-'+t+'@0.1.0'for t in ['expand','roll']})
for k in cand:
    for tag in [f'event{i+1:02}' for i in range(14)]+[c+n for c in costs for n in ('1','3')]:
        extra[k+'-'+tag]=ids[k].split('@')[0]+'-'+tag+'@0.1.0'
phases=dict(clock,earlyClean=(cut,train),lateTwo=(train,1091))
scenes=['normal','single','half','half3','stuck','omit','slow','entry']
Q=j.root;T=a.home
catQ=cat.parent/Q.name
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
    code={f.name:digest(f)for t in ('z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS188-189-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
      parameters=dict(crypto=codes,events=breaks,base=1.075,scenarios=scenes,detail=detail),
      data_visibility=dict(code=code,parents={str(q.relative_to(R)):digest(q/'results.json')for q in refs},registration='3f469be15e39657cd4f83e5ba0383cd25bfd5bd0efa20b42e38876f7e5942dcc',calendar='按冻结共同日和UTC20加密截止、短市可见时间，分钟只用于执行与压力。首109代理，2021-10-06起1300期原启动库存，原生94期另列。'),
      execution='固定75000 U，净收益复合。正式MS185EM原调拨前参考净值、资金份额时钟和基础申请，按两个版本分别重走持有资格、仓龄、增强、三仓预留、半导体净额、资金费、借贷、调拨、345模拟挂单与在途。保留候选原增量缓冲，统一压力去重计量。',
      scoring='z8-risk-review@1.1.0。双成本共同收盘Calmar各自严格优于对照，排名取较低值。日历回撤含周末，等名义只归因。历史已见，无自动晋升或委托。'))
def end(p,**kw):
    z.finish(p,dict(promoted=False,orders=False,**kw))
    q=cat/p.name/'backtest_record.json';q.parent.mkdir(exist_ok=True,parents=True)
    z.write_frozen(q,dict(strategy_id=read(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=verify(p))))
    print('sealed',p.name,flush=True)
def fail(p):
    if not(p/'results.json').exists():z.write_frozen(p/'failed_run.json',dict(error=traceback.format_exc()[-2800:],protocol=digest(p/'protocol.json')))
def run():
    if sealed(plan):return
    from . import z8_ms185em_official as appointed
    assert appointed.identity()['strategy']==ids[B]
    assert read(Path('runbooks/official-portfolio-review.json'))['strategy']==ids[B]
    assert digest(Q/'state.json')=='bcd93dd2926cf86a666d66a66dad008174e9e51b104d54f739d4f7ed3bcf0c6e'
    assert digest(Q/'candidate.json')=='e69052ac320d37150c13834a934fa7aff39afee06862d632875904cd298e09dd'
    assert digest(catQ/'backtest_record.json')=='a06f671b99ef718895e60a5ecd7f15e3915590251d49f13836fa477e88032536'
    assert digest(cat.parent/T.name/'MS187.binding.json')=='5573d0463482816ddba91bb3cecb5ba0ad79f74fa11249a4782f3bba454c523c'
    for f,h in read(catQ/'backtest_record.json')['artifacts_sha256'].items():assert digest(Q/f)==h
    for f,h in read(Q/'state.json')['code'].items():assert digest(Path(__file__).with_name(f))==h
    refs=[]
    for root,info in [(Q,read(Q/'state.json')['checks']),(T,read(T/'state.json')['seals'])]:
        for n,h in info.items():
            assert verify(root/n)==h,n
            refs.append(root/n)
    assert read(Q/'04-simplify/results.json')['results']['winner']=='R010'
    freeze(plan,refs,dict(hypothesis='风险预算再分配能提高可执行段的收益风险比，去代理后与后487期若退步，说明代理贡献或阶段依赖。D06少一个能量差项，若无稳健差异更偏向精简。两者固定，不据后段选新参数。',
      primary='同时复算官方、R010、D06，校验原批准、目标、成交、净值和分钟。比较组合双核心同步等风险与原加密单仓配平。全窗训练前922期，去代理独立配平区间109至922共813期。每成本只缩高波动侧的1.075倍率，两仓同倍，训练共同日净收益样本波动相对误差<=0.5%，下限0.80，最多四次迭代取最小误差。后487期锁定。原倍率、同倍率切片和重新配平分列。',
      mechanism='上游两条独立参考净值维持正式定义，三仓内部资金与成交反馈逐日重算。单列上游反馈诊断，任何替代标尺均非原版。首段撤销按正式权重与缓冲切回后重新衔接，单列去前109收益、HYPE前982执行期及318期、后487期前169和后318。逐年、仓别、等预留、等名义、静态去前三和原路径撤回并列。',
      validation='交易口径与07b一致，真实成交量和未平义务只计一次，保留内部缓冲报警。原与配平八情景1.3倍无缺口、1.5倍固定本金标准六情景日期并集不多于正式。两成本全窗、去代理与后487期均要求Calmar提高、终值和索提诺不降、回撤不增。原倍率年化双档增20点或回撤少5点。14段单独和最佳、前三切回，邻档0.8与1.2，首尾126/252各4窗60%，六八块PBO20%、DSR95%，至少5正段、最大30%前三60%，原100项及三项扩展/滚动隔21日每126重选，滚动504期，63/126配对5000抽块。原始家族不重复计票。缺少证据保留。'))
    end(plan,inputs=len(refs),selected=None)
if __name__=='__main__':run()