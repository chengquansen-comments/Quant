"""Z4-N. Bimonthly conditional risk estimates and revocable idle allocations."""
from simulate import *
from types import FunctionType
import layers,checks
from mechanism import SUP
from pathlib import Path
HOME=ROOT/'z4-active_20261220'
LABEL=['原 Z3.73-20','全期风险，类内调整','持仓风险，类内调整','原比例，类内释放','原比例，跨类释放','持仓风险，类内释放','持仓风险，跨类释放','八腿直接配置，保留现金','八腿直接配置，跨类释放']
CENTRE=['N'+str(i) for i in range(1,9)]
NEIGH={k:[k+'-80',k+'-120'] for k in CENTRE}
FAMILY_N=['O0']+CENTRE+[j for n in NEIGH.values() for j in n]
REGULAR=['O0']+CENTRE
def pct(v):return v/max(1e-15,v.sum())
def arrays(c,ds):
    row=unpack(PANEL,c)
    signed=np.array(row['signed']);sig=np.array(row['signal'])
    unit=np.array(row['unit']);n=len(ds);cut=ds.index(HYPE)
    ix=np.cumsum([(date.fromisoformat(v)-date.fromisoformat(u)).days for u,v in zip(ds,ds[1:])])-1
    qty=np.array([u['qty'] for u in row['isolated']]).T
    paid=np.array([u['fees'] for u in row['isolated']]).T
    at=np.add.reduceat(paid,np.r_[0,ix[:-1]+1],axis=0)>0
    held=abs(signed).sum(2)>1e-12
    held[1:,:4]=abs(qty[ix])>1e-12
    active=held[:-1]|held[1:]
    active[:,:4]|=at
    active[:,4:]|=abs(np.array(row['semi']['parts']))>1e-10
    listed=np.ones((n,8),bool);listed[:cut,3]=False
    active&=listed[:-1]
    signal=abs(signed).sum(2)>1e-12;signal[:,:4]=sig>1e-12
    # Require the shadow holding and the protected intention to agree.
    idle=listed&~signal&~held
    idle[:,:4]&=abs(signed[:,:4]).sum(2)<1e-12
    live=listed&signal&held
    reviews=[i for i,v in enumerate(audit.engine.clocks(ds)) if '2month' in v]
    return dict(signal=signal,unit=unit,held=held,idle=idle,live=live,active=active,listed=listed,reviews=reviews,signed=signed,raw=sig,cut=cut)
def support(c,ds):
    a=arrays(c,ds);reviews=a['reviews'];r=a['unit']
    out=[]
    for j,name in enumerate(s.LEGS):
        active=a['active'][:,j];h=a['held'][:,j];tail=r[active,j]
        def episodes(v):
            return [ds[i] for i in np.flatnonzero(v&~np.r_[False,v[:-1]])]
        off=a['idle'][:,j]
        out.append(dict(name=name,signal_days=int(a['signal'][:-1,j].sum()),held_intervals=int(active.sum()),
            starts=episodes(active),zero_starts=episodes(off),full_rms=float(r[:,j]@r[:,j]/len(r))**.5,held_rms=float(np.mean(tail**2))**.5,
            support={str(t):[ds[i] for i in reviews if active[max(0,i-252):i].sum()>=t] for t in (21,42,63)},
            idle={str(t):[ds[i] for i in reviews if off[i-t+1:i+1].all()] for t in (2,3,5)},
            recipients={str(t):[ds[i] for i in reviews if a['live'][i-t+1:i+1,j].all()] for t in (1,2,3)}))
    return out
def estimator(a,i,unconditional):
    sl=slice(max(0,i-252),i)
    r=a['unit'][sl];held=a['active'][sl];eligible=a['listed'][sl]
    mask=eligible if unconditional else held
    num=mask.sum(0)
    ss=(r**2*mask).sum(0)
    # Same shrinkage for both treatments. Activity is recorded separately.
    raw=np.sqrt(ss/np.maximum(num,1))
    prior=np.median(raw[(num>0)&(raw>0)])
    rms=np.sqrt((ss+42*prior**2)/(num+42))
    return rms,held.sum(0)/np.maximum(eligible.sum(0),1)
def risk_panel(a):
    out={}
    for i in a['reviews']:
        risk,activity=estimator(a,i,False)
        out[i]=dict(active=activity,risk=risk,unconditional=estimator(a,i,True)[0])
    return out
def base_plan(mode,size,a,panel,shares):
    # Changes in the risk estimator alone do not change the Z3 class rebalance schedule.
    n=len(shares);cut=a['cut']
    count=a['listed'].astype(float)
    units=np.repeat(np.column_stack([count[:,:4].sum(1),count[:,4:].sum(1)]),4,axis=1)
    original=np.repeat(shares,4,axis=1)/units*count
    if mode in (0,3,4):return original,units,[]
    direct=mode>=7
    factor=np.ones(8);last=np.zeros(8);waiting=None;reviews=[]
    ledger=[];balance=original[0].copy()
    for i in range(n):
        if direct and i:
            # Keep actual interval returns causal. Use the frozen contribution per unit.
            growth=1+a['unit'][i-1]*units[i-1]
            assert growth.min()>0
            balance=pct(balance*growth)
        if waiting is not None:
            if direct:balance=pct(balance+waiting*np.minimum(1,np.min(balance[waiting<0]/(-waiting[waiting<0]))) if np.any(waiting<0) else balance)
            else:factor+=waiting
            waiting=None
        if not direct:
            balance=original[i]*factor
            for sl in [slice(0,4),slice(4,8)]:balance[sl]=pct(balance[sl])*shares[i,sl.start//4]
        ledger.append(balance.copy())
        if i not in panel:continue
        risk=panel[i]['unconditional' if mode==1 else 'risk'];live=a['listed'][i].astype(float)
        score=live/(risk*units[i])
        if direct:
            gap=pct(score)-balance
            # Same 25 percentage point test, extended to half the L1 distance.
            drift=abs(gap).sum()/2
            if drift>.25:
                repeated=last@gap>0
                step=(.05 if not repeated else .10)*size
                waiting=gap*min(1.,step/drift)
                reviews.append(i)
                last=gap
            else:last*=0
        else:
            wish=np.ones(8)
            for sl in [slice(0,4),slice(4,8)]:
                wish[sl]=np.where(live[sl]>0,pct(score[sl])*live[sl].sum(),1)
            gap=wish-factor
            step=np.where(last*gap>0,.10,.05)*size
            step[[0,3]]*=.5
            waiting=np.clip(gap,-step,step)
            last=gap;reviews.append(i)
    return np.array(ledger),units,reviews
def grant(a,panel,capital,mode,size,block=None):
    n=len(capital);cross=mode in (4,6,8)
    flows=np.zeros((n,8,8));track=np.zeros(8)
    if mode not in (3,4,5,6,8):return flows
    matrix=np.zeros((8,8));pending=None
    for i in range(n):
        if pending is not None:matrix=pending;pending=None
        # Cancel on a returning signal or recipient exit; never reroute between reviews.
        matrix[~a['idle'][i]]=0
        matrix[:,~a['signal'][i]]=0
        take=matrix*capital[i,:,None]
        take*=np.minimum(1,.30*capital[i]/np.maximum(take.sum(0),1e-15))[None,:]
        flows[i]=take
        if i not in panel:continue
        empty=a['idle'][i-2:i+1].all(0)
        if block is not None:empty&=~block[i]
        recipients=a['live'][i-1:i+1].all(0)
        track=np.where(empty,track+1,0)
        fraction=np.select([track>=3,track==2,track==1],[.50,.25,.10],default=0.)*size
        fraction[[0,3]]*=.5
        # Freeze risk scores and destinations at the common decision close.
        priority=recipients/panel[i]['risk']
        pending=np.zeros_like(matrix)
        for j in np.flatnonzero(empty):
            peers=np.ones(8,bool) if cross else np.arange(8)//4==j//4
            pending[j]=fraction[j]*pct(priority*peers)
    return flows
def configure(a,panel,shares,key,block=None):
    mode=0 if key=='O0' else int(key[1])
    size=float(key.split('-')[1])/100 if '-' in key else 1.
    cap,units,ix=base_plan(mode,size if mode in [1,2,7] else 1.,a,panel,shares)
    transfers=grant(a,panel,cap,mode,size,block)
    used=cap-transfers.sum(2)+transfers.sum(1)
    np.testing.assert_allclose(used.sum(1),1,atol=1e-12)
    assert used.min()>-1e-10 and (transfers.sum(2)<=cap+1e-12).all()
    assert not np.any((transfers.sum(2)>0)&~a['idle'])
    assert not np.any((transfers.sum(1)>0)&~a['signal'])
    return dict(cap=cap,coef=used*units,flow=transfers,units=units,reviews=ix)
def freeze_run():
    ds=unpack(PANEL,'clock')['dates']
    prior=read_json(SUP/'effects.json')['keys']
    src=[Path(__file__),Path(__file__).with_name('research.py'),Path(layers.__file__),Path(checks.__file__),Path(f.__file__),Path(engine.__file__),Path(audit.__file__),qa.src.align.SIGNAL,g.TIERS]
    evidence={u.name:z.pool.shared.old.verified(u) for u in [s.RUN,s.shared.SOURCE,PANEL,STUDY,PATH,SUP,f.RUN,OUT]}
    proto=dict(strategy_id='Z4-N',strategy_version='0.1.0',baseline=FULL,capital=SEED,costs=COST,windows=[ds[0],HYPE,ds[-1],engine.WINDOWS['native']],
      parameters=dict(ids={k:('Z4-N0' if k=='O0' else 'Z4-'+k)+V for k in FAMILY_N},labels=LABEL,neighbors=NEIGH,
        prior=prior,events=read_json(PATH/'protocol.json')['parameters']['events'],support={c:support(c,ds) for c in COST},
        risk='双月首共同收盘回看最多252期。N1全期均方根，N2起只用期初或期末在仓、期中成交或有V7原始损益的区间，42个中位风险先验观测。对每腿按实际可用期另算活跃率。类内配置每轮向倒风险目标移动5点，连续同向10点，BTC和HYPE折半。N3/N4不改原比例。',
        release='双月检查，原大类252日倒波份额、35/65目标带、偏离25点门槛和漂移保留至N6。连续3次收盘无仓无信号，向连续2次有仓有信号的腿按条件风险倒数分配。下一轮生效，每次连续双月确认释放10%、25%、50%，BTC与HYPE折半，每接收腿不超过原本金30%额外。信号复活立即撤销，不在轮间另找接收方。V7按有符号分量判断，不用合约净额。借出为预算权重，不认作现金。',
        direct='N7/N8 专门放开固定大类层，保留共同的双月审查及25点半L1门槛。以Z3初始权重独立分量净收益漂移，条件单位风险倒数为目标，首步总调拨5点，连续确认10点。成员无本金时须等待调拨。N7留现金，N8跨类。N1/2/7邻域改变调拨步幅，借出组只调整释放比例为0.8/1.2倍。',
        controls='1.05、趋势30%按实时暴露居中、21/252动态预算日步5点上限1.20、原预测递推和成交保证金检查。V7主路径扣相对原日代理新增调拨成本，原生合约另列。'),
      execution='纽约共同日收盘判定，北京08时被动，分钟只估成交和压力。原生七合约与长窗日代理独立。额外迟一个决策、半量减仓及极端保证金逆向压力。主压10/30bp。每日基础交易时钟不变，低频指令次轮生效。',
      scoring='z2-robustness@1.0.0 双成本较低Calmar。126预热后126/252首尾、累计和本次6/8块PBO及DSR、13段撤销双成本共同最佳、总名义及实现波动事后对照、504扩训隔一期126外推。无前瞻。只研究，不晋升。',data_visibility=dict(history=evidence,hashes={str(v.relative_to(x.Z1.REPO)):digest(v) for v in src}))
    freeze(HOME,proto)
    return ds
