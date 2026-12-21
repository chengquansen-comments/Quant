"""Z3-RT3 independent daily short-horizon probes. Offline historical research only."""
from collections import Counter
from datetime import datetime,timezone
from itertools import product
from pathlib import Path
import math
import numpy as np
from . import z3_rt2 as prior
from .z3_rt2 import (rt,old,f,robust,PANEL,COST,SEED,SYM,utc,describe,read_json,write,
                     digest,catalog_lock,decision,tier,diagnostics,score)

RUN=f.ROOT/'z3-rt3_20261221'
BASE=prior.tag('fast')
VER='0.3.0'


def tag(key):
    return 'Z3-RT3-'+key+'@'+VER


RULES={BASE:(0,0,0,0,20,2,2)}
for flags in product(range(2),repeat=4):
    if any(flags):
        RULES[tag(''.join(map(str,flags)))]=tuple(a*b for a,b in zip(flags,(10,.012,.5,120)))+(20,2,2)
CENTER=tag('1111')
NEAR=[]
for i,values in enumerate(((8,12),(.006,.018),(1/3,2/3),(96,144),(12,30))):
    for side,val in zip(('L','H'),values):
        params=list(RULES[CENTER])
        params[i]=val
        name=tag('TGPDM'[i]+side)
        RULES[name]=tuple(params)
        NEAR.append(name)
for name,params in {'ETHearly':(10,.012,.5,120,20,1,2),'SOLearly':(10,.012,.5,120,20,2,1),
                    'ETHlate':(10,.012,.5,120,20,3,2),'SOLlate':(10,.012,.5,120,20,2,3)}.items():
    RULES[tag(name)]=params
NAMES=list(RULES)[1:]
FAMILY=prior.FAMILY+NAMES
assert len(set(FAMILY))==len(FAMILY)==58


def inherited():
    first=prior.parent()
    r=read_json(prior.RUN/'results.json')
    assert digest(prior.RUN/'protocol.json')==r['protocol_sha256']
    assert digest(prior.RUN/'ledger.json')==r['artifacts_sha256']['ledger.json']
    last=read_json(prior.RUN/'ledger.json')
    assert first['dates']==last['dates']
    for c in COST:
        assert last['paths'][c][prior.BASE]['nav']==first['paths'][c][prior.BASE]['nav']
        last['paths'][c]=first['paths'][c]|last['paths'][c]
    return last


def history(w,p):
    sig=rt.signals(w,p,3)
    samples=[]
    values=[]
    edges={}
    for i,j in enumerate(sig):
        if i>=5 and samples and samples[-1][0]==i-5:
            h,k=samples[-1]
            values.append(float(np.log(p[h+4,k]/p[h+1,k])))
        if j and p[i,0]>p[i-3,0]:
            edges[i]=(int(j),{n:(float(np.mean(values[-n:])) if len(values)>=n else None)
                             for n in (12,20,30)})
            if not samples or i-samples[-1][0]>=5:
                samples.append((i,int(j)))
    return edges


def support(src,p,prev):
    out={}
    for c in COST:
        w=np.asarray(src['targets'][c][old.BASE])
        edges=history(w,p)
        idx=[]
        for i in edges:
            if i+8<len(p) and (not idx or i>=idx[-1]+8):
                idx.append(i)
        trend={}
        for n in (8,10,12):
            trend[str(n)]=dict(Counter(src['dates'][i][:4]+'-'+str(int(p[i,edges[i][0]]>p[i-n,edges[i][0]])) for i in idx))
        room={}
        for n in (12,20,30):
            for hurdle in (.006,.012,.018):
                keep=[]
                for i,(j,ev) in edges.items():
                    if ev[n] is not None and p[i,j]>p[i-10,j] and (not keep or i>=keep[-1]+8):
                        keep.append(i)
                room[f'{n}-{hurdle}']=dict(Counter(src['dates'][i][:4]+'-'+str(int(edges[i][1][n]>hurdle)) for i in keep))
        rows=prev['paths'][c][BASE]['rows']
        peaks=[]
        for row in rows:
            if not row['eligible'] or not row['first_exit']:
                continue
            j=SYM.index(row['symbol'])
            i=src['dates'].index(row['entry_order'])
            stop=src['dates'].index(row['first_exit'])
            r=p[i+1:stop+1,j]/row['fills'][0][2]-1
            high=np.maximum.accumulate(r)
            loss=(high-r)/np.maximum(high,1e-12)
            peaks.append((row['opened'][:4],float(max(np.where(high>0,loss,0)))))
        out[c]=dict(trend=trend,room=room,
           age={str(n):dict(Counter(row['opened'][:4]+'-'+str(int(row['hours']>n)) for row in rows)) for n in (96,120,144)},
           trail={str(n):dict(Counter(year+'-'+str(int(give>=n)) for year,give in peaks)) for n in (1/3,.5,2/3)})
    return out


def freeze(src,p,prev):
    proto=old.protocol()
    proto.update(strategy_id='Z3-RT3',strategy_version=VER,baseline=BASE,center=CENTER,variants=RULES,
        neighbors=NEAR,full_family=FAMILY,order=NAMES,windows=[src['dates'][0],src['dates'][-1]],
        frozen_at_utc=datetime.now(timezone.utc).isoformat(),support=support(src,p,prev),
        warmup='母版252期，信号前21个收盘不申请，统计跳过126收益。空间不足历史等待，另列共同可用起点。',
        parameters=dict(layout=['趋势期','毛空间门槛','回吐比例','自然小时','已成熟样本数','ETH复核期','SOL复核期'],
          entry='承接RT2 fast。原目标正、三期上涨领先同伴的首次同时成立，BTC同期上涨。T额外要求本币10期上涨，G要求此前20个已成熟同类信号的3期平均对数涨幅大于1.2%。同类信号为过BTC的3期触发，跨币合并间隔至少5个收盘。h+1至h+4，h+5起可见。毛空间代理不能当作成交收益。',
          size='继承fast上限与20笔分级，不加码。上限为母目标、10%、0.4%除以20期波动率三者最小值。初始75%，每次最多移动12.5个百分点。历史充分时50%起，胜率50%、盈亏比1.8达标各加25个百分点。',
          exit='原复核为2，亏损半退、次收仅允许盈利且强势续持，再一次全退。P首次共同收盘净利自正峰回吐至少一半，申请减1/4一次，下一次仍在回吐区则全退。原半退优先。D若再等一个决策预计首挂距首笔成交≥120小时，本轮即申请退出。原归零、全退余量优先。限价不保证成交。',
          target='两成本各自胜率≥50%、盈亏比≥1.8、按成交小时平均72至120。主方案、所有失败路径同报。'),
        execution='独立10万USDT复利，纽约共同日收盘决策，次北京时间08时原模拟限价。延迟对照再推迟一个决策，母版归零优先。用交易日历，不读取未来价格。分钟只模拟执行与资金费。',
        data_visibility='同窗已见。支持诊断按8个收盘间隔去重，回吐支持以旧版首笔价格与收盘价估计。仅研究，不交易。',
        scoring='固定1111对RT2 fast，辅助对上一固定111，累计58组双成本较低Calmar。126与252首尾窗口，6/8块PBO、DSR。事件按两成本重叠仓位并两期恢复合并，双方撤最佳组，匹配平均成交敞口，延迟及十个邻档。跳过126收益后训练504，隔8，126步在本轮和基准重选，持有中不切规则。年化不降、共同回撤不增。不自动晋升。')
    for path in (Path(__file__),Path(rt.__file__),Path(prior.__file__),Path(robust.__file__),PANEL,
                 rt.RUN/'ledger.json',rt.RUN/'results.json',prior.RUN/'ledger.json',prior.RUN/'results.json'):
        proto['hashes'][path.relative_to(f.x.Z1.REPO).as_posix()]=digest(path)
    write(RUN/'protocol.json',proto)


class Market(rt.Market):
    def __init__(self,data,src,p,c):
        super().__init__(data,src,p,c)
        self.edges=history(self.w,p)
        for n in (421,845):
            assert history(self.w[:n],p[:n])=={i:x for i,x in self.edges.items() if i<n}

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
        part_pending=0
        turnover=0.
        for i in range(end):
            t,m,o,e,_=self.terms[i]
            buy=held==0
            lots=0
            if buy:
                h=i-delay
                active=key if schedule is None else schedule[max(0,h)]
                trend,hurdle,trail,hours,memory,eth,sol=RULES[active]
                look=3
                n=20
                j=0
                edge=None
                if h in self.edges:
                    j,values=self.edges[h]
                    edge=values[memory]
                    if trend and self.p[h,j]<=self.p[h-trend,j]:
                        j=0
                    if hurdle and (edge is None or edge<=hurdle):
                        j=0
                if j and self.w[i,j]>0 and not (skip and skip[0]<=i<skip[1]):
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
                peak=max(peak,net)
                gave=bool(trail and peak>0 and net<=peak*(1-trail))
                # Only the next scheduled submission time, never a future price.
                if not pending and reason not in ('parent','time','loss','faded'):
                    if hours and i+1<len(self.terms) and self.terms[i+1][1]-start>=hours*60:
                        reason='calendar'
                    elif gave and trail_at==i-1:
                        reason='trail_exit'
                    elif gave and trail_at is None and not reason:
                        reason='trim'
                        trail_at=i
                if reason=='half':
                    weak=True
                part={'half':2,'trim':4}.get(reason,0)
                full=bool(reason and not part)
                if self.w[i,j]<=0 or pending or (not delay and full):
                    pending=reason
                    lots=held
                elif delay:
                    if part_pending:
                        lots=held//part_pending
                    part_pending=part
                    if full:
                        pending=reason
                elif part:
                    lots=held//part
                if full and not first_exit:
                    first_exit=self.d[i]
                marks.append([self.d[i],float(net/basis),float(peak/basis),reason,int(lots)])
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
                        part_pending=0
                        weak=False
                        trail_at=None
                        peak=0.
                        marks=[]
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
                trades.append(dict(marks=marks,edge=edge,rule=active,factor=factor,symbol=SYM[j],entry_signal=self.d[start_i-delay],entry_order=self.d[start_i],
                    opened=utc(self.origin,start),end=utc(self.origin,at),closed=not held,eligible=not held,
                    basis=float(basis),weight=float(basis/start_value),net=profit,r=float(profit/basis),
                    funding=float(-paid),fees=float(fees),hours=(at-start)/60,reason=pending or 'open',
                    first_exit=first_exit,weak=weak,fills=executions,step=float(unit)))
        assert len(nav)==end+1 and abs(sum(t['net'] for t in trades)+SEED-nav[-1])<1e-5
        stats=robust.engine.nav_stats(nav,self.d[:end+1],exposure)
        stats.update(average_exposure=float(np.mean(exposure)),turnover=turnover,attempts=dict(attempts),
                     trades=describe(trades),pending=int(bool(held)),max_holding=max([r['hours'] for r in trades] or [0.]))
        return stats,dict(nav=nav,exposure=exposure,rows=trades)



def grouped(paths,d,center):
    periods=[]
    for c in COST:
        for k in (BASE,center):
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
    prev=inherited()
    src,_=old.inputs()
    d=src['dates']
    marks=read_json(PANEL)
    assert d==prev['dates']==marks['dates'] and COST==f.x.Z1.FEES
    p=np.array(marks['prices'])
    freeze(src,p,prev)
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
                ref=prev['paths'][c][BASE]
                assert t['nav']==ref['nav'] and t['exposure']==ref['exposure']
                assert [row['fills'] for row in t['rows']]==[row['fills'] for row in ref['rows']]
            for cut in (421,845):
                _,prefix=market.simulate(k,cut=cut)
                assert prefix['nav']==t['nav'][:cut+1]
        all_paths=prev['paths'][c]|l
        matrix[c]=np.column_stack([np.expm1(np.diff(np.log(all_paths[k]['nav']))) for k in FAMILY])[126:]
        print(c,'reproduced',s[CENTER]['trades']['n'],'quality',[k for k in s if s[k]['quality']],flush=True)
    walk=forward(paths,markets,d)
    pbo={str(n):robust.audit.pbo(matrix,n,FAMILY) for n in (6,8)}
    delay={}
    delayed={}
    for c,m in markets.items():
        delay[c]={}
        delayed[c]={}
        for k in RULES:
            delay[c][k],delayed[c][k]=m.simulate(k,delay=1)
    start=max(next(i for i,(_,v) in m.edges.items() if v[30] is not None) for m in markets.values())
    similar={c:{k:score(l['nav'][start:],d[start:]) for k,l in paths[c].items()} for c in COST}
    for k in NAMES:
        spans=grouped(paths,d,k)
        info=checks[k]={}
        for c,m in markets.items():
            s=scores[c]
            q=info[c]={}
            nav,ref=[np.array(paths[c][v]['nav']) for v in (k,BASE)]
            gain=np.diff(np.log(nav/ref))
            events={day:float(gain[i:e].sum()) for day,(i,e) in spans.items()}
            q.update(events=events,concentration=robust.concentration(events),residual=float(sum(gain)-sum(events.values())),
                     windows={f'{h}-{end}':robust.windows(d[126:],nav[126:],ref[126:],h,end=='tail')
                              for h in (126,252) for end in ('head','tail')},
                     dsr=robust.dsr(matrix[c],FAMILY.index(k),len(FAMILY)),omit={})
            high,low=sorted([BASE,k],key=lambda v:-s[v]['average_exposure'])
            scale=1.
            x=s[high]
            for _ in range(5):
                scale=min(1.,scale*s[low]['average_exposure']/x['average_exposure'])
                x=m.simulate(high,scale=scale)[0]
            q.update(matched={v:{name:y[name] for name in ('average_exposure','calmar')} for v,y in [(low,s[low]),(high,x)]},scale=scale)
        best={v['concentration']['best'] for v in info.values()}-{None}
        for c,m in markets.items():
            for day in sorted(best):
                info[c]['omit'][day]={u:m.simulate(u,skip=spans[day])[0]['calmar'] for u in (k,BASE)}
    main=checks[CENTER]
    def beats(s,k=CENTER):
        return s[k]['calmar']>s[BASE]['calmar']
    matched=all(abs(q['matched'][CENTER]['average_exposure']-q['matched'][BASE]['average_exposure'])<1e-4 for q in main.values())
    gates=robust.decide({c:q['windows'] for c,q in main.items()},{c:q['dsr'] for c,q in main.items()},
         pbo['8']['pbo'],[all(beats(s,k) for s in scores.values()) for k in NEAR],
         all(beats(q['matched']) for q in main.values()) if matched else None,
         all(beats(q) for q in delay.values()),all(beats(s) for s in scores.values()),
         independent_events={c:q['events'] for c,q in main.items()},
         omissions={c:{day:v[CENTER]>v[BASE] for day,v in q['omit'].items()} for c,q in main.items()},
         walk_forward=all(min(v['fixed'],v['selected'])>v['base'] for v in walk['results'].values()),
         original_limits=all(s[CENTER]['cagr']>=s[BASE]['cagr'] and s[CENTER]['drawdown']<=s[BASE]['drawdown'] for s in scores.values()))
    for c in COST:
        for t in paths[c].values():
            del t['times']
    for filename,books in [('ledger.json',paths),('delay.json',delayed)]:
        write(RUN/filename,dict(dates=d,origin=data[-1],paths=books))
    write(RUN/'results.json',dict(strategy_id='Z3-RT3',strategy_version=VER,baseline=BASE,center=CENTER,
        scores=scores,checks=checks,delay=delay,common_start=d[start],common_calmar=similar,
        walk=walk,pbo=pbo,gate=gates,protocol_sha256=digest(RUN/'protocol.json'),
        artifacts_sha256={name:digest(RUN/name) for name in ('ledger.json','delay.json')}))
    print(gates)

if __name__=='__main__':
    RUN.mkdir()
    with catalog_lock(RUN):
        try:
            run()
        except Exception as exc:
            write(RUN/'failed_run.json',dict(error=repr(exc)))
            raise
