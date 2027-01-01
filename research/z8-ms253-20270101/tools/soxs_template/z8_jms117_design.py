"""JMS117–123. New, read-only research over frozen 2021-05-03 to 2026-12-10 credentials."""
import sys
sys.setrecursionlimit(max(8500,sys.getrecursionlimit()))
from . import z8_jms112_verify_r1 as h,z8_jms117_rules as rules,z8_jms112_metrics_r1 as prior_metrics
from .z8_jms112_design import (S,N,R,dates,days,train,cut,B,J,a,z,M,K,U,F,Q,source,read,load,digest,verify,done,fail,check,csvout,save,table,clock,breaks,costs,last,atomic_write,inputs,context,panel)
from pathlib import Path
from collections import defaultdict
from itertools import permutations
from functools import lru_cache
from types import SimpleNamespace as NS
from contextlib import contextmanager,nullcontext
from concurrent.futures import ProcessPoolExecutor,as_completed
from unittest.mock import patch
import numpy as np
import os,csv,time,inspect,json,hashlib
root=R/'z8-jms117-123_20270101'
D,I,P,L,E,FLOW,M0,T,A=[root/f for f in ['00-plan','01-input','02-full','03-rank','04-simplify','05-lock','06-metrics','07-validation','08-audit']]
fixed={f'R{i*10+j+1:03}':(i,j)for i in range(10)for j in range(10)}
simple={f'D{j+1:02}':tuple(sorted(r))for j,r in enumerate(rules.omits)}
ids={k:'Z8.JMS121-'+k+'@1.0.0'for k in fixed}|{k:'Z8.JMS122-'+k+'@1.0.0'for k in simple}
diag={n:'Z8.JMS117-'+n+'@1.0.0'for n in ['Q059','Q060','Q051','Q070','S06','Q089','Q069']}
refs={B:h.refs[B],J:h.refs[J]}|{k:('Z8.JMS116-'if k.startswith('S')else 'Z8.JMS115-')+k+'@1.0.1'for k in diag}
bd=prior_metrics.M0
motor=a.a.engine0.rt.motor
def seal(p,stage,links,detail,script):
    p.mkdir(parents=True,exist_ok=True)
    mods=[h,prior_metrics,rules,h.original,h.early,motor,a.a.eng,a.z.engine9,a,sys.modules[__name__]]
    files=[Path(q.__file__) for q in mods]+[Path(script)]
    doc=dict(strategy_id='Z8.JMS117-123-'+stage,strategy_version='1.0.0',baseline=refs[B],controls=refs,variants=ids|diag,
      capital=S,costs=dict(main=.001,stress=.003),windows={k:[dates[l],dates[r],r-l]for k,(l,r)in clock.items()},
      parameters=dict(models=fixed,signals=rules.signals,budgets=rules.actions,prune=simple,descriptions=rules.drops,groups=breaks,detail=detail),
      data_visibility=dict(source={f.name:digest(f)for f in files},links={str(q.relative_to(R)):verify(q)for q in links},parent=digest(M/'protocol.json')),
      execution='冻结1409期。纽约共同日与UTC20已完成日线，短市同旧切点。首109期固定正式上游资本和票，只替换加密申请，重算预留、库存、代理次开和桥接费。2021-10-06恢复原启动库存，后1300期保留V7基础、三仓增强、仓龄、持有资格与实际未平义务、345模拟成交、借贷资金费、调拨、BNO旧仓清空后接BZ。分钟只计价、撮合和压力。固定75000U，净收益复合。',
      scoring='按z8-risk-review@1.1.0及Z2其余门槛，主压成本分别对比，排名取共同收盘较低Calmar，日历回撤含周末。目标分别报告年化收益率翻倍且回撤相对下降5%，年化多100个百分点且回撤下降5个百分点。已见历史，不能当作独立样本外。')
    z.freeze(p,doc)
def writestage(p,key,links,details,fn):
    if not(p/'protocol.json').exists():seal(p,key,links,details,fn)
    else:
        for f,sha in read(p/'protocol.json')['data_visibility']['source'].items():assert digest(source/f)==sha
def pf(p,c,k):return p/f'{c}-{k}.npz'
def host(c):return h.host(c)
def refpath(c,k):
    if k in (B,J):return h.refpath(c,k)
    return h.retrieve(c,k)[0]
@lru_cache(2)
def official(c):
    p=h.bank0(c)('R',c)
    np.testing.assert_array_equal(p.w[-cut-1:-1],context(c)[0][:cut])
    assert list(p.ds[-cut-1:])==dates[:cut+1]
    return p
@lru_cache(2)
def cushion(c):
    tape,levels,members,ops,lastday=inputs()
    ds=context(c)[2]
    feed={}
    for rows,admission in zip([[(q[0],q[2])for q in tape],*members],['1900-01-01',*ops]):
        price=[];lr=[]
        for day,p,*_ in rows:
            if day>lastday:break
            if price:lr.append(np.log(p/price[-1]))
            price.append(p)
            if day>=admission and len(lr)>=66:
                feed[day]=max(feed.get(day,0.),float(np.sqrt(np.mean(np.maximum(lr[-20:],0.)**2)*5)))
    return np.array([min(.25,feed[d])for d in ds])
def target(c,i,j,rm=(),amp=1.):
    w,unit,_=context(c)
    return rules.generate(panel(c),w,unit,i,j,rm,amp)
def run():
    if (D/'results.json').exists():return check(D)
    officialptr=read(Path('runbooks/official-portfolio-review.json'))
    assert officialptr['strategy']==refs[B] and digest(R.parent/'research_champions/MS185EM-v0.1.0.json')==officialptr['registration']
    assert a.check(M)
    for name,sha in read(h.root/'state.json')['hashes'].items():assert verify(h.root/name)==sha
    support=[]
    for c in costs:
        w,_,ds=context(c);ref,traits,allowed=panel(c)
        for phase,(l,r)in clock.items():
            if phase not in ('design','late','post','proxy'):continue
            for sig,v in [('rel',traits[:,:,11]),('energy',traits[:,:,12]),('short',traits[:,:,5]),('fade',traits[:,:,6]),('speed',traits[:,:,8]),('volume',traits[:,:,7]),('trend',traits[:,:,9]),('own',traits[:,:,10])]:
                for j in range(allowed.shape[1]):
                    m0=(w[l:r,j+1]>1.e-12)&allowed[l:r,j]
                    plus=m0&(v[l:r,j]>0.)
                    counts=lambda mask:int(sum(np.diff(np.r_[0,mask].astype(int))>0))
                    support.append(dict(cost=c,phase=phase,signal=sig,leg=j,n=int(sum(m0)),positive=int(sum(plus)),other=int(sum(m0&~plus)),upRuns=counts(plus),otherRuns=counts(m0&~plus)))
    seal(D,'intent',[M,U,K,F,Q,h.P,h.E,bd,h.A,h.G],dict(coverage=support,
        hypothesis='上轮等风险缩小全组合，V7承担了高额机会成本。此轮只缩加密名义，冻结V7基础；保留Q051的市场退潮和现金防守，检验Q060相对领先才加及Q059独立扩张，再用实际库存和上行波动限制新增冲击。若提升只来自早期、单组或过量风险，拒绝晋升。',
        license='输入沿原成分资格、独立信号及退出和入篮日期，ETH SOL HYPE同一算法，2025-09-05之前只用两币。按自身标准化5日和20日方向差、20日回吐、相对变化、成交量、上行差异和趋势延续等组合。主因子双权，方向、相对及能量差各一权。共同脉冲为成分均分双权、BTC方向与广度各一权。领先防守为半数负脉冲和BTC熊市突破时相对弱势降档，增强来源和分配方法见逐项配置。强度增1/8退1/4，停牌、清仓及硬保护优先，ALT上限两倍原申请，不替换BTC原授权。早段正式p.share、p.vote及V7全输入冻结。实际V7目标可随现金、年龄、旧仓和压力反馈变化。',
        pressure='不更改交易点和资格。原有新增审批基础上，将持有和所有可能先成交的新增币风险按最近20日上行均方根×根号5计入缓冲，取时点合格成员和BTC最高，最多25%，再按原分档和80%压力线审批。代理段同样约束新增。没有BTC和成分互相重复增配。成交压力以实际分钟场景另验。',
        selection='新100项，前922个共同收益至2024年底锁定。等风险对照在原倍率1.075不变下，压缩组合净收益样本标准差较高一方的加密申请乘数，从1到0.25最多5步，分档与库存全部重放。正式侧首先复用0.01刻度的训练倍率，误差>0.5%判失败。后487期固定。按校准合格、双档较低等风险Calmar、较差Calmar差、原低Calmar及低换手选。安全独立否决。另保留两倍率开发无日级压力缺口最高者。正式仓位仅为对照，不自动晋升。',
        simplify='在开发最高分上做10个独立删除方案。先判两档原倍率和配平均保留99.5%训练期Calmar、年化至多退0.5点、回撤至多深0.1点。优先删项最多、低换手、低Calmar高。等价单列，若无合格取最接近的真实改动做反证。后段观察不反选。',
        controls='复用正式、原103、上轮原版并重新将059/060/051/070/089/069/S06置于只缩加密的口径。只作隔离归因。全数首尾126和252、逐年、主压独立、等名义与同预留归因，首109期冻结反证。开发代表运行六情景分钟压力1.3无缺口、1.5不得增加，实际库存和资格分开，14组及63期组、撤销最佳与前三段、2026Q2、邻档0.8/1.2、5000次循环块，滚动504和扩展、隔离21、锁定126；6/8块PBO与DSR留存旧族。收益和索提诺不退、日历回撤不深及双档Calmar升，所有历史，独立前瞻不计分。'),__file__)
    csvout(D,'support',support);done(D,candidates=100,compress=10)
if __name__=='__main__':
    try:run()
    except Exception:fail(D);raise
