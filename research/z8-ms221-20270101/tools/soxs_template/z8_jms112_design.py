"""JMS112–116. Universe, precommitted strategy set, primary clock and search record."""
import sys
sys.setrecursionlimit(max(8000,sys.getrecursionlimit()))
from . import z8_jms111x_book as last,z8_jms112_rules as rules,z8_jms108_test_r1 as checks
from .z8_jms108_design import (R,S,N,cut,train,dates,days,segments,costs,breaks,z,digest,read,load,a,B,M,U,K,F,Q,J,Path,np,source,
    lru_cache,table,csvout,save,verify,fail,done,check,rows,permutations,atomic_write,time,inspect,json,traceback)
from concurrent.futures import ProcessPoolExecutor,as_completed
from unittest.mock import patch
from .z8_jms108_run import host,baseline
from .z8_jms108_cross import legacy,MX
from . import z8_msr_run_r1 as proxy0
import os
root=R/'z8-jms112-116_20270101'
D,I,P,L,E,T,A=[root/k for k in ['00-design','01-requests','02-search','03-primary','04-reduce','05-verify','06-audit']]
cold=R/'z8-r10-panel_20261229';dual=R/'z8-mx01-20_20261229/02-inputs'
first=last.new
firsts=R/'z8-jms108-111_20261231'
proto=read(D/'protocol.json') if (D/'protocol.json').exists()else None
fixed={f'Q{i*10+j+1:03}':(i,j)for i in range(10)for j in range(10)}
simple={f'S{i+1:02}':tuple(sorted(q))for i,q in enumerate(rules.omits)}
ids={k:'Z8.JMS115-'+k+'@1.0.0'for k in fixed}|{k:'Z8.JMS116-'+k+'@1.0.0'for k in simple}|{k:'Z8.JMS'+k+'@1.0.0'for k in ['112-space','113-alt','114-authority']}
refs={B:'Z8.MS185EM@0.1.0',J:'Z8.JMS103-relClip@1.0.0','F43':'Z8.JMS111-F43@1.1.0','I94':'Z8.JMS111-I94@1.1.0','cash':'Z8.JMS108-cash-F43@1.1.0'}
clock=segments|{'proxy':(0,cut),'dual':(cut,1091),'native94':(N-94,N)}
def seal(p,tag,parents,note,script):
    p.mkdir(exist_ok=True,parents=True)
    files=[Path(__file__),Path(rules.__file__),Path(script),Path(last.__file__),Path(proxy0.__file__)]
    files+=[source/('z8_'+q+'.py') for q in ['jms108_run','mts_core','msv_adapter','msz_engine_r2','mx_engine','mta_run','jms108_test_r1','r10_book_r1']]
    doc=dict(strategy_id='Z8.JMS112-116-'+tag,strategy_version='1.0.0',controls=refs,baseline=refs[B],variants=ids,
        parameters=dict(models=fixed,signals=rules.axes,policies=rules.books,ablation=simple,labels=rules.drops,events=breaks,detail=note),
        capital=S,costs=dict(main=.001,stress=.003),windows={k:[dates[l],dates[h],h-l]for k,(l,h) in clock.items()},
        data_visibility=dict(source={p0.name:digest(p0)for p0 in files},links={str(q.relative_to(R)):verify(q)for q in parents},baseline=digest(M/'protocol.json')),
        execution='纽约常规和UTC20日线均完成后按原可见日期，历史短市沿用冻结截止。开盘代理与原345模拟成交，标记和资金费按原时钟，分钟不选时。前109收益启用原代理账本并在上游信号后替换加密申请，复算代理资金、仓龄、库存差与交接。后1300期上游资本、SV44-live、第三仓、MS185EM增强不改变，按新申请同时重放双币影子及真实执行路径。固定75000U执行，日收益复合。2025-09-05有HYPE，之前只用两币。独立审批及未平在途沿母版。',
        scoring='z8-risk-review@1.1.0 和 z2-robustness@1.0.0。按开发等风险双成本较低共同收盘Calmar，日历回撤含周末。历史已见，前瞻不计分。全窗主压均需净年化相对提高100%且日历最大回撤相对减少5%，同时单列增加100个百分点和减少5个百分点。全部为研究，禁止自动晋升。')
    z.freeze(p,doc)
def writestage(folder,stage,links,detail,fn):
    if not (folder/'protocol.json').exists():seal(folder,stage,links,detail,fn)
    else:
        p=read(folder/'protocol.json')['data_visibility']
        for f,h in p['source'].items():assert digest(source/f)==h
@lru_cache(2)
def context(c):
    bank=a.a.eng.early_bank(c,'live','price',False)('R',c)
    w=bank.w[-cut-1:-1]
    assert list(bank.ds[-cut-1:])==dates[:cut+1] and not w[:,3].any()
    latest,cap,ds=last.data(c)
    stamps=dates[:cut]+ds
    assert len(stamps)==N+1 and all(d<=t for d,t in zip(stamps,dates))
    # Raw in proxy sleeve units, then in protected upstream ledger units.
    return np.vstack((w,latest)),np.r_[np.ones(cut),cap],stamps
@lru_cache(1)
def inputs():
    tape,floors,coins,opens=rows()
    return tape,floors,coins,['2021-01-04','2021-01-04',opens[-1]],dates[-1]
@lru_cache(2)
def panel(c):return rules.panel(context(c)[2],rules.indicators(*inputs()))
def target(c,i,j,rm=(),amp=1.):
    q,g,_=context(c)
    return rules.compute(panel(c),q,g,i,j,rm,amp)
def run():
    if (D/'results.json').exists():return check(D)
    reg=read(Path('runbooks/official-portfolio-review.json'))
    assert reg['strategy']==refs[B]and digest(R.parent/'research_champions/MS185EM-v0.1.0.json')==reg['registration']
    assert a.check(M)
    for k,h in read(first/'state.json')['archive'].items():assert digest(R/k/'results.json')==h
    support=[]
    for c in costs:
        w,g,ds=context(c);ref,f,ok=panel(c)
        for tag,l,h in [('pre',0,cut),('dev',0,train),('late',train,N),('trio',1091,N)]:
            for j in range(10):
                values=np.where(ok,f[:,:,j],0)
                for s0 in [0,1,2]:
                    sel=ok[l:h,s0]&(w[l:h,s0+1]>1e-10);up=(values[l:h,s0]>0)&sel
                    support.append(dict(cost=c,period=tag,axis=j+1,member=s0,n=int(sum(sel)),up=int(sum(up)),other=int(sum(sel&~up)),
                        runs=int(sum(np.diff(np.r_[0,up].astype(int))>0)),downruns=int(sum(np.diff(np.r_[0,sel&~up].astype(int))>0))))
    seal(D,'plan',[M,K,U,F,Q,cold,dual,first/'05-audit',first/'02-full',first/'04-validation',MX],
        dict(support=support,reason='上轮F43的实际增益未超过同条件留现。将领涨识别、减弱币、买BTC及提高强币预算拆开。若增长集中在代理或单一危机、等风险失效或增压则否定。前109期原样会锁住主成本回撤，修订必须先复现原版。',
        mechanism='十类因子×十种预算预先登记。每币相同的绝对20日、相对BTC、上行下行能量及本轮信号汇合。BTC和广度只进入市场许可，BTC突破记忆独立，只有承接模式可从释放额度买入。其他模式释放留现，恢复不高于当前审批。原始零申请不新开成分币，同一币最大不超原目标两倍。分币倾斜、扩张每日最多1/8，减仓最多1/4，急跌禁止扩张。成分缺失和库存不改变授权。复用历史资本分层，原生BTC不直接削减。',
        select='100轮全账本，每轮按固定顺序存档。主压分别以2021-05-03到2024-12-31前922期组合净收益样本标准差校准，先1.075，只降高侧，最小0.80，最多四次，相对容差0.5%，后487期锁定。按配平成功、开发较低等风险Calmar、较差Calmar增量、原低Calmar和低换手。安全及盈利验收单列。禁止按后段结果改选。另与原MS185EM、旧JMS103、F43、I94、F43留现复用对比。',
        simpler='从开发赢家单项剥离分币倾斜、BTC共同项、广度、绝对、相对、波动不对称、方向主因子，再三组大删减。10项预定，不按每轮数据反调。两档原及配平训练相对母体Calmar至少99.5%，年化至多低0.5个百分点，回撤至多多0.1点，等价不冒充收益。优先删项最多、低换手、低Calmar高者。无合格时保留原型，另报最接近的简化反证。',
        audit='两代表验证风险邻档0.8和1.2、撤最大及前三段、自然二季度、前109期不变复核、六种压力含延迟、加密与第三仓半量、积压和去油，1.3不超限，1.5不增。按每504观察、21隔离、126期扩展和滚动重选第一组100及原版，锁定重放。日历及共同收盘单列。14组、年度、首尾126/252、63/126期抽块、6及8块PBO/DSR全历史族，门槛沿根标准。后续简化不纳入早于其选择日的滚动。全窗和后段两档Calmar改善、收益索提诺不降、回撤不增。明确不够的证据与失败。'),__file__)
    csvout(D,'counts',support);done(D,loops=100,simplify=10)
if __name__=='__main__':
    try:run()
    except Exception:fail(D);raise
