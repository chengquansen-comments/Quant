"""Z3 RT2. Frozen historical research only. No changes to registered targets."""
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from . import z3_roundtrips as rt
from .z3_roundtrips import (SEED, PANEL, COST, SYM, describe, utc, old, f, robust, write,
                            digest, read_json, catalog_lock)

RUN=f.ROOT/'z3-rt2_20261221'
BASE=rt.CENTER
VER='0.2.0'
def tag(name):
    return 'Z3-RT2-'+name+'@'+VER


# Tuple: momentum lookback, screen, ETH and SOL loss reviews, size history.
RULES={BASE:(5,'all',0,0,0)}
for a in (0,1):
    for b in (0,1):
        for c in (0,1):
            if a+b+c:
                RULES[tag(f'{a}{b}{c}')]=(5,'btc' if a else 'all',b*2,b*2,c*20)
CENTER=tag('111')
for name,rule in {
    'fast':(3,'btc',2,2,20),'slow':(10,'btc',2,2,20),
    'early':(5,'btc',1,1,20),'late':(5,'btc',3,3,20),
    'shortMemory':(5,'btc',2,2,12),'longMemory':(5,'btc',2,2,30),
    'ETHfirst':(5,'btc',1,2,20),'SOLfirst':(5,'btc',2,1,20),
    'leader':(5,'lead',2,2,20),'confirm':(5,'up',2,2,20),
    'fastExit':(3,'all',2,2,0),'fastBTC':(3,'btc',2,2,0)
}.items():
    RULES[tag(name)]=rule
NEAR=[tag(v) for v in ('fast','slow','early','late','shortMemory','longMemory')]
NAMES=list(RULES)[1:]
FAMILY=list(rt.RULES)+NAMES


def screen(prices,h,j,look,mode):
    if mode=='btc':
        return prices[h,0]>prices[h-look,0]
    if mode=='lead':
        return prices[h,j]/prices[h-look,j]>prices[h,0]/prices[h-look,0]
    if mode=='up':
        return prices[h,j]>prices[h-1,j]
    assert mode=='all'
    return True


def tier(rows,n,last):
    if not n:
        return 1.
    target=.75
    if len(rows)>=n:
        x=[v['r'] for v in rows[-n:]]
        wins=[y for y in x if y>0]
        losses=[-y for y in x if y<0]
        if wins and losses:
            target=.5+.25*(len(wins)/n>=.5)+.25*(sum(wins)/len(wins)>=1.8*sum(losses)/len(losses))
    return min(last+.125,max(last-.125,target))


def decision(age,review,allowed,net,reason,weak,leading):
    if not review:
        return rt.decide(age,3,5,allowed,net,reason,weak)
    if reason:
        return reason
    if not allowed:
        return 'parent'
    if age>=review+2:
        return 'time'
    if age==review+1:
        if net<=0:
            return 'loss'
        if not leading:
            return 'faded'
    if age==review and net<=0:
        return 'half'
    return ''


def parent():
    v=read_json(rt.RUN/'results.json')
    assert v['protocol_sha256']==digest(rt.RUN/'protocol.json')
    for fn,h in v['artifacts_sha256'].items():
        assert digest(rt.RUN/fn)==h
    return read_json(rt.RUN/'ledger.json')


def support(src,p,prior):
    result={}
    for c in COST:
        w=np.array(src['targets'][c][old.BASE])
        groups=result[c]={}
        for look in (3,5,10):
            sig=rt.signals(w,p,look)
            origins=[]
            for i in np.flatnonzero(sig):
                if i+7<len(sig) and (not origins or i-origins[-1]>=8):
                    origins.append(int(i))
            groups[str(look)]={mode:dict(Counter(src['dates'][i][:4]+'-'+str(int(screen(p,i,int(sig[i]),look,mode)))
                                  for i in origins)) for mode in ('btc','lead','up')}
        rows=prior['paths'][c][BASE]['rows']
        for n in (12,20,30):
            groups['memory'+str(n)]=dict(Counter(rows[i]['opened'][:4]+'-'+str(tier(rows[:i],n,.75))
                                                    for i in range(n,len(rows))))
        for lag in (1,2,3,4):
            groups['age'+str(lag)]=dict(Counter(t['opened'][:4]+'-'+str(int(p[i+lag,SYM.index(t['symbol'])]>t['fills'][0][2]))
                for t in rows for i in [src['dates'].index(t['entry_order'])] if i+lag<len(p)))
    return result


def freeze(src,p,prior):
    proto=old.protocol()
    proto.update(strategy_id='Z3-RT2',strategy_version=VER,baseline=BASE,center=CENTER,variants=RULES,
        neighbors=NEAR,full_family=FAMILY,order=NAMES,windows=[src['dates'][0],src['dates'][-1]],
        frozen_at_utc=datetime.now(timezone.utc).isoformat(),support=support(src,p,prior),warmup='冻结母版252期，首21期不申请，分窗与PBO跳过126收益。',
        parameters=dict(layout=['回看期','开仓附加筛选','ETH亏损复核期','SOL亏损复核期','仓位历史期'],
          entry='继承原版两币正目标、同期上涨并领先的首次上升沿。只筛当次机会，不补追。btc要求BTC同窗上涨，lead要求本币同窗领先BTC，up要求本币当日上涨。单仓。',
          size='原目标上限、10%、0.004/过去20期波动率取低，再乘分级系数。历史期为0不分级。否则从75%开始，最近N笔已平两币合计胜率≥50%、盈亏比≥1.8各贡献25个百分点，基础50%。不足或缺一侧取75%。每次实际开仓最多移12.5个百分点。',
          exit='复核期0继承3至5。非零时复核未盈利申请半退；下一收盘仅扣费盈利且仍领先同伴才多留一轮；复核后第二次收盘全退。原目标为零优先全退。未平余量继续处理，限价不保证成交。规则在首次成交时锁定。',
          target='两成本各自胜率≥50%、均盈/均亏绝对值≥1.8、平均持有72至120小时，完整单，等权，实际日历。'),
        execution='10万USDT独立复利。纽约共同收盘决策，次北京时间08时起原版限价及成交容量，小时和分钟只作执行。延迟一轮，母目标归零不延迟。每单计交易费与资金费。支付下次卖出手续费后估算净损益。',
        data_visibility='已见历史，UTC实际首尾成交。只用当前或先前信号，分级只读已平仓记录。独立前瞻缺失。支持表按8期去重，年龄以历史首笔与后续收盘做覆盖诊断，记忆窗口有重叠。',
        scoring='交易目标与抗过拟合分开。固定111对上轮中心。累计族按双成本较低Calmar排序。六八块PBO、DSR；126/252首尾。中心与基线两成本持仓并集合并2个恢复收盘，撤最佳事件双方从头重放，等平均敞口缩量。跳过126再训504，隔8收益，126步在新增族和基准中重选，连续留仓至退出。交易质量另报，原风险要求年化不降且共同回撤不增。')
    for path in [Path(__file__),Path(rt.__file__),Path(robust.__file__),PANEL,rt.RUN/'results.json',rt.RUN/'ledger.json']:
        proto['hashes'][path.relative_to(f.x.Z1.REPO).as_posix()]=digest(path)
    write(RUN/'protocol.json',proto)


class Market(rt.Market):
    def simulate(self,key,delay=0,scale=1.,skip=None,cut=None,schedule=None):
        risk=.004
        last=.75
        active=key
        cash=SEED
        nav=[cash]
        exposure=[0.]
        trades=[]
        attempts=Counter()
        held=0
        j=0
        end=len(self.terms) if cut is None else cut
        pending=''
        half_pending=False
        turnover=0.
        for i in range(end):
            t,m,o,e,_=self.terms[i]
            buy=held==0
            lots=0
            if buy:
                h=i-delay
                active=key if schedule is None else schedule[max(0,h)]
                look,mode,eth,sol,n=RULES[active]
                j=int(self.sig[look][h]) if h>=21 else 0
                if j and self.w[i,j]>0 and screen(self.p,h,j,look,mode) and not (skip and skip[0]<=i<skip[1]):
                    review=eth if j==1 else sol
                    history=trades if not delay else [v for v in trades if v['fills'][-1][0]<self.terms[h][0]]
                    factor=tier(history,n,last)
                    size=min(.10,self.w[i,j],self.w[h,j],risk/max(1e-8,self.vol[h,j]) if risk else .10)
                    size=min(.10,self.w[i,j],size*scale*factor)
                    lots=math.floor(nav[-1]*size/self.a[t-1,j,3]/self.lot[j])
                    if lots*self.lot[j]*self.a[t-1,j,3]<self.minimum[j]:
                        lots=0
                    attempts['signal']+=1
            else:
                age=i-start_i
                q=held*self.lot[j]
                net=cash+q*self.p[i,j]*(1-self.fee)-start_value
                leading=self.p[i,j]/self.p[i-look,j]>self.p[i,3-j]/self.p[i-look,3-j]
                reason=decision(age,review,self.w[i,j]>0,net,pending,weak,leading)
                if reason=='half':
                    weak=True
                urgent=self.w[i,j]<=0
                if urgent or pending or (not delay and reason and reason!='half'):
                    pending=reason
                    lots=held
                elif delay and reason and reason!='half':
                    pending=reason
                    if half_pending:
                        lots=held//2
                    half_pending=False
                elif half_pending or (reason=='half' and not delay):
                    lots=held//2
                    half_pending=False
                elif reason=='half':
                    half_pending=True
                if reason and not first_exit and reason!='half':
                    first_exit=self.d[i]
            if not lots and buy:
                nav.append(cash)
                exposure.append(0.)
                continue
            unit=self.lot[j]
            fund=self.funds[j]
            cursor=t
            remain=lots
            if lots:
                attempts['open' if buy else 'reduce']+=1
                for stamp,price,cap in self.quotes(i,j,buy):
                    if not held and buy:
                        last=factor
                        start_i=i
                        start_value=cash
                        start=stamp
                        pending=first_exit=''
                        half_pending=weak=False
                        fees=paid=basis=0.
                        executions=[]
                    payment=held*unit*(fund[stamp]-fund[cursor])
                    paid+=payment
                    cash-=payment
                    cursor=stamp
                    count=min(cap,remain)
                    signed=count if buy else -count
                    amount=signed*unit*price
                    charge=abs(amount)*self.fee
                    cash-=amount+charge
                    basis+=max(0.,amount)
                    fees+=charge
                    turnover+=abs(amount)/nav[-1]
                    executions.append([stamp,signed,float(price)])
                    held+=signed
                    assert held>=0 and cash>0 and t<stamp<e
                    remain-=count
                    if not remain:
                        break
                if remain==lots:
                    attempts['miss_open' if buy else 'miss_sell']+=1
                elif remain:
                    attempts['partial_open' if buy else 'partial_sell']+=1
            if held:
                payment=held*unit*(fund[e]-fund[cursor])
                paid+=payment
                cash-=payment
            mark=held*unit*self.a[e-1,j,3]
            equity=cash+mark
            nav.append(float(equity))
            exposure.append(float(mark/equity))
            if (not held and not buy) or (held and i==end-1):
                at=cursor if not held else e
                profit=float(equity-start_value)
                gross=mark-sum(q*unit*px for _,q,px in executions)
                assert abs(gross-fees-paid-profit)<1e-6
                trades.append(dict(rule=active,factor=factor,symbol=SYM[j],entry_signal=self.d[start_i-delay],entry_order=self.d[start_i],
                    opened=utc(self.origin,start),end=utc(self.origin,at),closed=not held,eligible=not held,
                    basis=float(basis),weight=float(basis/start_value),net=profit,r=float(profit/basis),
                    funding=float(-paid),fees=float(fees),hours=(at-start)/60,reason=pending or 'open',
                    first_exit=first_exit,weak=weak,fills=executions,step=float(unit)))
        assert len(nav)==end+1 and abs(sum(t['net'] for t in trades)+SEED-nav[-1])<1e-5
        stats=robust.engine.nav_stats(nav,self.d[:end+1],exposure)
        stats.update(average_exposure=float(np.mean(exposure)),turnover=turnover,attempts=dict(attempts),
                     trades=describe(trades),pending=int(bool(held)),max_holding=max([r['hours'] for r in trades] or [0.]))
        return stats,dict(nav=nav,exposure=exposure,rows=trades)



def diagnostics(s,l,d,reference):
    rows=l['rows']
    ts=s['trades']
    assert ts['n']>0 and ts['payoff'] is not None
    s['quality']=bool(ts['win']>=.50 and ts['payoff']>=1.8 and 72<=ts['hours']<=120)
    nav=np.array(l['nav'])
    returns=nav[1:]/nav[:-1]-1
    ref=np.array(reference)
    r=ref[1:]/ref[:-1]-1
    dd=1-nav/np.maximum.accumulate(nav)
    a=np.flatnonzero(dd==0)
    s['capture']=float(returns[r>0].sum()/r[r>0].sum())
    s['dd_periods']=int(((dd[:-1]==0)&(dd[1:]>0)).sum())
    s['dd_length']=int(max(np.diff(np.r_[a,len(dd)]))-1)
    s['by_asset']={v:describe([t for t in rows if t['symbol']==v]) for v in ('ETH','SOL')}
    s['by_year']={y:describe([t for t in rows if t['opened'][:4]==y]) for y in sorted(set(t['opened'][:4] for t in rows))}
    s['size_counts']=dict(Counter(str(t['factor']) for t in rows))
    s['mean_weight']=float(np.mean([v['weight'] for v in rows]))
    s['over_120']=sum(v['hours']>120 for v in rows if v['closed'])
    s['lagged_exits']=sum(v['closed'] and v['first_exit']!=d[np.searchsorted(l['times'],v['fills'][-1][0])] for v in rows)
    s['reasons']=dict(Counter(v['reason'] for v in rows))


def score(nav,d):
    return robust.engine.nav_stats(nav,d)['calmar']


def grouped(paths,d):
    periods=[]
    for c in COST:
        for k in (BASE,CENTER):
            l=paths[c][k]
            for t in l['rows']:
                i=d.index(t['entry_order'])
                e=int(np.searchsorted(l['times'],t['fills'][-1][0]))+1 if t['closed'] else len(d)-1
                periods.append((i,min(len(d)-1,e+2)))
    spans=[]
    for i,e in sorted(periods):
        if spans and i<=spans[-1][1]:
            spans[-1][1]=max(e,spans[-1][1])
        else:
            spans.append([i,e])
    return {d[i]:(i,e) for i,e in spans}


def forward(paths,markets,d):
    start=638
    folds=[]
    schedule=[BASE]*len(d)
    for i in range(start,len(d)-1,126):
        end=min(i+126,len(d)-1)
        def merit(k):
            return min(score(paths[c][k]['nav'][126:i-7],d[126:i-7]) for c in COST)
        choice=max(RULES,key=merit)
        schedule[i:end]=[choice]*(end-i)
        folds.append(dict(train_until=d[i-8],first=d[i],until=d[end],choice=choice,metric=merit(choice)))
    out={}
    for c,m in markets.items():
        _,l=m.simulate(BASE,schedule=schedule)
        out[c]=dict(nav=l['nav'][start:],selected=score(l['nav'][start:],d[start:]),
                    fixed=score(paths[c][CENTER]['nav'][start:],d[start:]),base=score(paths[c][BASE]['nav'][start:],d[start:]))
    return dict(folds=folds,results=out)


def run():
    prior=parent()
    src,_=old.inputs()
    d=src['dates']
    marks=read_json(PANEL)
    assert d==prior['dates']==marks['dates'] and COST==f.x.Z1.FEES
    p=np.array(marks['prices'])
    freeze(src,p,prior)
    print('frozen',RUN,flush=True)
    _,ds,data=f.tape.load(d)
    assert ds==d
    paths={}
    scores={}
    checks={}
    markets={}
    matrix={}
    for c in COST:
        market=markets[c]=Market(data,src,p,c)
        s=scores[c]={}
        l=paths[c]={}
        for k in RULES:
            v,t=market.simulate(k)
            s[k]=v
            l[k]=t
            t['times']=[int(term[3]) for term in market.terms]
            diagnostics(v,t,d,l[BASE]['nav'])
            if k==BASE:
                ref=prior['paths'][c][BASE]
                assert t['nav']==ref['nav'] and t['exposure']==ref['exposure']
                assert [row['fills'] for row in t['rows']]==[row['fills'] for row in ref['rows']]
            for cut in (421,845):
                _,prefix=market.simulate(k,cut=cut)
                assert prefix['nav']==t['nav'][:cut+1]
        all_paths=prior['paths'][c]|l
        matrix[c]=np.column_stack([np.expm1(np.diff(np.log(all_paths[k]['nav']))) for k in FAMILY])[126:]
        print(c,'reproduced',s[CENTER]['trades']['n'],'quality',[k for k in s if s[k]['quality']],flush=True)
    spans=grouped(paths,d)
    walk=forward(paths,markets,d)
    pbo={str(n):robust.audit.pbo(matrix,n,FAMILY) for n in (6,8)}
    for c,m in markets.items():
        s=scores[c]
        q=checks[c]={}
        nav,ref=[np.array(paths[c][k]['nav']) for k in (CENTER,BASE)]
        gain=np.diff(np.log(nav/ref))
        events={day:float(gain[i:e].sum()) for day,(i,e) in spans.items()}
        q.update(events=events,concentration=robust.concentration(events),residual=float(sum(gain)-sum(events.values())),
                 windows={f'{h}-{end}':robust.windows(d[126:],nav[126:],ref[126:],h,end=='tail')
                          for h in (126,252) for end in ('head','tail')},
                 dsr=robust.dsr(matrix[c],FAMILY.index(CENTER),len(FAMILY)),
                 delay={k:m.simulate(k,delay=1)[0] for k in (BASE,CENTER)},omit={})
        high,low=sorted([BASE,CENTER],key=lambda k:-s[k]['average_exposure'])
        scale=1.
        x=s[high]
        for _ in range(5):
            scale=min(1.,scale*s[low]['average_exposure']/x['average_exposure'])
            x=m.simulate(high,scale=scale)[0]
        q.update(matched={low:s[low],high:x},scale=scale)
    best={v['concentration']['best'] for v in checks.values()}-{None}
    for c,m in markets.items():
        for day in sorted(best):
            checks[c]['omit'][day]={k:m.simulate(k,skip=spans[day])[0]['calmar'] for k in (CENTER,BASE)}
    def beats(s,k=CENTER):
        return s[k]['calmar']>s[BASE]['calmar']
    matched=all(abs(q['matched'][CENTER]['average_exposure']-q['matched'][BASE]['average_exposure'])<1e-4 for q in checks.values())
    gates=robust.decide({c:q['windows'] for c,q in checks.items()},{c:q['dsr'] for c,q in checks.items()},
         pbo['8']['pbo'],[all(beats(s,k) for s in scores.values()) for k in NEAR],
         all(beats(q['matched']) for q in checks.values()) if matched else None,
         all(beats(q['delay']) for q in checks.values()),all(beats(s) for s in scores.values()),
         independent_events={c:q['events'] for c,q in checks.items()},
         omissions={c:{day:v[CENTER]>v[BASE] for day,v in q['omit'].items()} for c,q in checks.items()},
         walk_forward=all(min(v['fixed'],v['selected'])>v['base'] for v in walk['results'].values()),
         original_limits=all(s[CENTER]['cagr']>=s[BASE]['cagr'] and s[CENTER]['drawdown']<=s[BASE]['drawdown'] for s in scores.values()))
    for c in COST:
        for t in paths[c].values():
            del t['times']
    write(RUN/'ledger.json',dict(dates=d,origin=data[-1],paths=paths,groups=spans))
    write(RUN/'results.json',dict(strategy_id='Z3-RT2',strategy_version=VER,baseline=BASE,center=CENTER,
        scores=scores,checks=checks,walk=walk,pbo=pbo,gate=gates,protocol_sha256=digest(RUN/'protocol.json'),
        artifacts_sha256={'ledger.json':digest(RUN/'ledger.json')}))
    print(gates)


if __name__=='__main__':
    RUN.mkdir()
    with catalog_lock(RUN):
        try:
            run()
        except Exception as exc:
            write(RUN/'failed_run.json',dict(error=repr(exc)))
            raise
