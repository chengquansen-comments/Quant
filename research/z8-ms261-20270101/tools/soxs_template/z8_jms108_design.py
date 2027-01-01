"""Frozen comparison against the designated historical MS185EM ledger. No account or order access."""
import sys
sys.setrecursionlimit(max(8000,sys.getrecursionlimit()))
from . import z8_mts_audit as a,z8_jms108_model as m
from .z8_mts_core import (R,S,N,cut,train,dates,days,segments,costs,breaks,z,digest,read,load)
from pathlib import Path
import numpy as np, json, csv, time, inspect, traceback, hashlib, io
from functools import lru_cache
from datetime import date
from itertools import permutations
from tools.data_center.storage import atomic_write
home=R/'z8-jms108-111_20261231'
D,I,P,V,T,A=[home/k for k in ('00-design','01-space','02-replay','03-lock','04-challenge','05-robust')]
B='185EM';J='relClip';C='rc185'
M=a.pathN(B);K=R/'z8-ms91-102_20261230/B-signals'
U=R/'z8-jms41-45_20261229/01-support';F=R/'z8-jms01-04_20261228/01-data'
Q=R/'z8-jms106-107_20261229/05-space';H=R/'z8-jms100-104_20261229'
JP=H/'03-replay';JI=H/'02-targets-r1';JA=H/'04-audit'
source=Path(__file__).parent
config={f'{kind}{i:02}':(kind,i,1/3)for i in range(1,11)for kind in 'FI'}
near={f'{kind}{i:02}': [f'{kind}{i:02}L',f'{kind}{i:02}H']for i in range(1,11)for kind in 'FI'}
sides={key+affix:(mode,i,t)for key,(mode,i,_)in config.items()for affix,t in [('L',.25),('H',5/12)]}
allopt={**config,**sides}
controls={B:'Z8.MS185EM@0.1.0',J:'Z8.JMS103-relClip@1.0.0',C:'Z8.JMS111-103-on-185EM@1.0.0'}
ids={k:'Z8.JMS111-'+k+'@1.0.0'for k in allopt}|{f'state{i}':f'Z8.JMS109-S{i:02}@1.0.0'for i in range(1,11)}|{'space':'Z8.JMS108-room@1.0.0'}
assert (cut,train,N,dates[0],dates[-1])==(109,922,1409,'2021-05-03','2026-12-10')
def verify(p):return z.verify(p)
def done(p,**kw):
    z.finish(p,dict(orders=False,promoted=False,**kw));print('sealed',p.name,verify(p),flush=True)
def fail(p):
    if (p/'protocol.json').exists()and not(p/'results.json').exists()and not(p/'failed_run.json').exists():
        z.write_frozen(p/'failed_run.json',dict(protocol=digest(p/'protocol.json'),error=traceback.format_exc()[-2800:]))
def csvout(p,name,rows):
    assert rows
    text=io.StringIO();w=csv.DictWriter(text,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
    w.writeheader();w.writerows(rows)
    atomic_write(p/(name+'.csv'),text.getvalue().encode('utf-8-sig'))
def table(p,name):return list(csv.DictReader((p/(name+'.csv')).open(encoding='utf-8-sig')))
def save(p,name,obj):atomic_write(p/name,json.dumps(obj,ensure_ascii=False,indent=2,default=lambda v:v.item(),allow_nan=False).encode())
def check(p):
    v=read(p/'protocol.json')['data_visibility']
    for k,h in v['source'].items():assert digest(source/k)==h,k
    for k,h in v['links'].items():assert digest(R/k/'results.json')==h,k
    return verify(p)
def freeze(p,stage,links,note,fn):
    p.mkdir(exist_ok=True,parents=True)
    files=[Path(__file__),Path(m.__file__),Path(fn)]+[source/('z8_'+k+'.py')for k in ['mts_core','mts_train','mts_audit','msz_daily','jmt_features','mx_engine','mta_run','msz_engine_r2','mtf_run','msv_adapter']]
    doc=dict(strategy_id='Z8.JMS108-111-'+stage,strategy_version='1.0.0',baseline=controls[B],controls=controls,variants=ids,
        capital=S,costs=dict(main=.001,stress=.003),windows={k:[dates[l],dates[r],r-l]for k,(l,r)in segments.items()},
        parameters=dict(loops=m.loops,trial=config,neighbors=near,rates=sides,groups=breaks,detail=note),
        data_visibility=dict(source={f.name:digest(f)for f in files},links={str(f.relative_to(R)):verify(f)for f in links},manifest=digest(M/'protocol.json')),
        execution='MS185EM历史协议。UTC20已完成日线和纽约共同收盘，沿用历史短市切点。首109期共享，2021-10-06库存差交接后1300期独立重演。固定75000 U净收益逐日复合。原345成交、资金费、第三仓、V7内账、调拨、现有义务和压力审批。小时分钟只归集已完成日线、成交和核压。保留母版分段切换，早期双币共同分配与贴现，后318期三币同权。',
        scoring='z8-risk-review@1.1.0 与 z2-robustness@1.0.0。先比较开发段双成本等风险较低Calmar，压力缺口和未匹配单列。前瞻不计分。全部结果是已见历史，锁定段不得反选。')
    z.freeze(p,doc)
def rows():
    u=read(F/'raw.json')
    return (u['tape'],read(F/'floor.json'),[u['daily'][k]for k in ('ETHUSDT','SOLUSDT')]+[u['hype']],['2021-08-01']*2+['2025-09-05'])
@lru_cache(1)
def features():return m.signals(*rows(),dates[-1])
def data(c):
    req=load(K/f'{c}.npz')['no03B'];info=load(U/f'{c}.npz')
    assert not req[:982,3].any()
    cap=info['scale'][:,0]*info['mult']
    assert np.all(info['cut']<=np.array(dates[cut:])) and np.all(cap>=0)
    return req,cap,info['cut'].tolist()
def run():
    if (D/'results.json').exists():return check(D)
    assert a.check(M) and a.subject()==B and a.spec(B).scale==1.075
    official=read(Path('runbooks/official-portfolio-review.json'));assert official['strategy']==controls[B]
    rec=R.parent/'research_champions/MS185EM-v0.1.0.json'
    assert digest(rec)==official['registration']
    assert digest(M/'results.json')==read(a.home/'state.json')['seals'][M.name]
    for k,h in read(H/'state.json')['hashes'].items():assert digest(H/k/'results.json')==h
    counts=[];feat=features()
    for c in costs:
        req,cap,ds=data(c)
        np.testing.assert_array_equal(req,a.a.pack(c)['no03B'])
        np.testing.assert_array_equal(req[:982],a.a.eng.inp(c)['base'][:982])
        for phase,l,r in [('dev',0,train-cut),('held',train-cut,1300),('trio',982,1300)]:
            for i,tag in enumerate(m.loops):
                mask=np.array([feat[d]['target'][i]>0 and not feat[d]['blocked']for d in ds[l:r]])
                for name,sel in [('eligible',np.ones(r-l,bool)),('fixed',req[l:r,1:].sum(1)>0),('idle',req[l:r].sum(1)<cap[l:r])]:
                    runs=lambda w:int(sum(np.diff(np.r_[0,w].astype(int))>0))
                    counts.append(dict(cost=c,phase=phase,loop=i+1,type=name,yes=int(sum(mask&sel)),no=int(sum(~mask&sel)),yesRuns=runs(mask&sel),noRuns=runs(~mask&sel)))
    freeze(D,'plan',[M,K,U,F,Q,JP,JI,JA,a.auditN],dict(
        idea='BTC绝对趋势可能在成分币疲弱时提出额外有效需求。固定模式若只稀释ALT上涨则淘汰。闲置模式若只靠增加风险、单次行情或挤占其他核心，不能升级。10轮20个主规格同批预定，逐轮保留训练期领先者，不按后段补参数。',
        tests='01四态。02加20日相对中位领先。03改63日趋势效率。04多数领先且自身上涨。05牛市突破及延续。06牛市中期向上短期回调。07成分多数走弱而BTC上涨。08熊市先行修复。09中期向上短势降档。10二期共振极简。日线强势为价在20日线上且20日正收益，牛熊沿140日滞后带。日申请每共同期上升1/8、下降1/4。保护阻断、三倍压力、非普通熊档原全空时新增归零。压力1.25至3倍渐减。币组按当时合格成员同规则，不动原生BTC，不向暂停币补仓。',
        sizing='F按上游加密总需求乘1/3与状态强度提出BTC需求，抵扣原BTC后由成分币同比提供，绝不增加上游总名义。I按本期BTC一倍可用上游授权×1/3×强度，扣原BTC，最多使用该一倍授权与总申请的正差，成分不减。两组新增均受BTC授权和原硬限。申请进入双币影子和实际两条路径，重新分配本金、审批与成交。固定约束只在策略申请层，另核实际偏差。邻档1/4及5/12。先用目标差与净标记收益估算事后五期空间，再做全部完整回测。',
        selection='每成本按截至2024-12-31的922期净收益标准差，仅压高波动侧，原1.075最低0.8最多四次，误差0.5%。后487期锁定。优先配平且开发期原档及风险档1.3冲击无缺口，再按等风险候选双成本较低Calmar、较差Calmar增量、原倍率较低Calmar、低换手。每模式锁定1项和全组代表。正式基线同列不强制升级。另以103自身旧三仓和103放入185EM做对照。',
        audit='主族全数校准并验首尾126/252、按年、三币前后、共同分段、回撤与频率。两模式代表做邻档、全策略延迟、加密及第三仓半量、积压、无油、1.3及1.5压力、主压最大段与前三切回、去2026Q2。14组。按504观察加21间隔每126重选，扩展与滚动。PBO六八块、DSR，历史大族分列并累计。重大门槛为双成本净年化+20点或日历回撤少5点，并要求原与等风险Calmar提升，年化及Sortino不退，日历回撤不深，主压各段稳定，PBO≤20%，DSR≥95%，126/252首尾≥60%，最大30%前三60%，5个独立正事件，邻域70%，1.3无缺口、1.5不增，历史不过不晋升。',counts=counts),__file__)
    csvout(D,'coverage',counts);done(D,clock='2026-12-10',cases=20)
if __name__=='__main__':
    try:run()
    except Exception:fail(D);raise
