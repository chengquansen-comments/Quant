"""Research only. Matched fills, no ledger, account or order service writes."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import math
import numpy as np
from . import z3_st_audit as old, z2_robustness as robust
from .z3_st_audit import f, read_json, write, digest, catalog_lock

RUN=f.ROOT/'z3-roundtrips_20261221'
COST={'main':.001,'stress':.003}
SYM=['BTC','ETH','SOL','HYPE','SOXS','SOXL','SPY']
SEED=100000.
PANEL=f.d.inp.PANEL
CENTER='Z3-RT-3to5@0.1.0'
BASE='Z3-RT-fixed5@0.1.0'
# lookback, first loss review (0 disables), time exit, volatility budget
RULES={f'Z3-RT-fixed{h}@0.1.0':(5,0,h,.004) for h in [1,3,5,7]}
RULES.update({CENTER:(5,3,5,.004),'Z3-RT-2to4@0.1.0':(5,2,4,.004),
              'Z3-RT-4to6@0.1.0':(5,4,6,.004),'Z3-RT-fast@0.1.0':(3,3,5,.004),
              'Z3-RT-slow@0.1.0':(10,3,5,.004),'Z3-RT-flatSize@0.1.0':(5,3,5,0.)})
NEAR=[n for n in RULES if any(s in n for s in ('2to4','4to6','fast','slow'))]


def utc(origin,m):
    return datetime.fromtimestamp((origin+m*60000)/1000,timezone.utc).isoformat(timespec='minutes')


def classify(data,book,w,cost,hybrid):
    # Reconcile the historical simulator independently, one asset cycle at a time.
    a,fn,terms,_,lots,_,_,_,origin=data
    output=[]
    total=0.
    for j in range(4 if hybrid else 7):
        cum=np.r_[0.,np.cumsum(fn[:,j])]
        units=int(np.trunc(w[0,j]*SEED/a[0,j,0]/lots[j]))
        gross=fees=funding=deployed=0.
        stamp=0
        if units:
            gross=-units*lots[j]*a[0,j,0]
            deployed=abs(gross)
        start=None
        count=0
        for oid,k,h,p,q in book['fills']+[(None,j,len(a),float(a[-1,j,3]),0.)]:
            if k!=j:
                continue
            funding-=units*lots[j]*(cum[h]-cum[stamp])
            stamp=h
            if oid is None and not units:
                break
            if units==0:
                start=h
            before=units
            units+=int(round(q/lots[j]))
            assert units*before>=0
            if q*before>=0:
                deployed+=abs(q*p)
            if oid is not None:
                count+=1
            gross-=q*p
            fees+=abs(q*p)*COST[cost]
            if units==0 or oid is None:
                gross+=units*lots[j]*p
                net=gross+funding-fees
                total+=net
                output.append(dict(symbol=SYM[j],opened=utc(origin,start) if start is not None else None,
                    end=utc(origin,h),closed=not units,eligible=not units and start is not None,
                    hours=(h-start)/60 if start is not None else None,basis=deployed,net=net,gross=gross,
                    fees=fees,funding=funding,r=net/deployed,executions=count))
                gross=fees=funding=deployed=0.
                count=0
                start=None
    error=total+sum(v[8] for v in book['ledger'])+SEED-book['nav'][-1]
    assert abs(error)<.001,error
    return dict(rows=output,error=float(error))


def describe(rows):
    x=[t for t in rows if t['eligible']]
    if not x:
        return dict(n=0)
    w=[t['r'] for t in x if t['r']>0]
    l=[-t['r'] for t in x if t['r']<0]
    mean=lambda z:float(np.mean(z)) if len(z) else None
    odds=mean(w)/mean(l) if w and l else None
    days=[t['hours']/24 for t in x]
    rr=[t['r'] for t in x]
    profit=sum(max(t['net'],0) for t in x)
    loss=sum(max(-t['net'],0) for t in x)
    return dict(n=len(x),wins=len(w),losses=len(l),flat=len(x)-len(w)-len(l),win=len(w)/len(x),
        avg_win=mean(w),avg_loss=mean(l),payoff=odds,breakeven=1/(1+odds) if odds else None,
        expectancy=mean(rr),median=float(np.median(rr)),net=profit-loss,pf=profit/loss if loss else None,
        hours=mean(days)*24,median_hours=float(np.median(days)*24),p90_hours=float(np.percentile(days,90)*24),
        win_hours=mean([t['hours'] for t in x if t['r']>0]),loss_hours=mean([t['hours'] for t in x if t['r']<0]),
        per_day=sum(rr)/sum(days) if sum(days)>0 else None,without_best=mean(sorted(rr)[:-1]),
        without_top3=mean(sorted(rr)[:-3]),best_share=max(w)/sum(w) if w else None,
        fees=sum(t['fees'] for t in x),funding=sum(t['funding'] for t in x))


def signals(w,p,look):
    r=np.zeros_like(p)
    r[look:]=np.log(p[look:]/p[:-look])
    flags=(w[:,1:3]>0)&(r[:,1:3]>0)&(r[:,1:3]>r[:,[2,1]])
    edges=flags&~np.roll(flags,1,axis=0)
    edges[:21]=False
    assert max(edges.sum(1))<=1
    return np.where(edges.any(1),edges.argmax(1)+1,0)


def support(src,p):
    out={}
    for cost in COST:
        w=np.array(src['targets'][cost][old.BASE])
        out[cost]={}
        for look in (3,5,10):
            delta=np.zeros_like(p)
            delta[look:]=np.log(p[look:]/p[:-look])
            ok=(delta[:,1:3]>0)&(delta[:,1:3]>delta[:,[2,1]])
            counts=[]
            for mask in (ok,~ok):
                flag=mask&(w[:,1:3]>0)
                edge=flag&~np.roll(flag,1,axis=0)
                starts=[]
                for i,j in np.argwhere(edge):
                    if i>=21 and i+7<len(w) and (not starts or i-starts[-1][0]>=8):
                        starts.append((int(i),int(j+1)))
                counts.append(dict(n=len(starts),years=dict(Counter(src['dates'][i][:4] for i,j in starts)),
                    vol_below={str(v):sum(int(np.std(np.diff(np.log(p[i-20:i+1,j])),ddof=1)<v) for i,j in starts) for v in (.03,.04,.05)},
                    positive={str(h):sum(int(p[i+h,j]>p[i,j]) for i,j in starts) for h in range(1,8)}))
            out[cost][str(look)]=counts
    return out


def freeze(src,p):
    proto=old.protocol()
    proto.update(strategy_id='Z3-RT',baseline=BASE,center=CENTER,variants=RULES,neighbors=NEAR,
        frozen_at_utc=datetime.now(timezone.utc).isoformat(),support=support(src,p),
        warmup='母版252日，独立策略从序号21开始。统计分窗再跳过126个收益。',
        parameters=dict(cap=.1,capital=SEED,unit='按顺序为强弱回看期、亏损复核期、最长请求期、波动预算。0关闭对应模块。',
        entry='ETH、SOL中母目标为正且自身回看收益正并领先对方，首次进入才试单。单仓，多头，不加码。',
        sizing='净值乘以10%、母目标、波动预算除以最近20个共同收盘对数收益样本标准差中的最小值。仅入场定量。母目标归零退出。',
        exit='首笔成交后首个共同收盘计1。复核日扣除资金费、已付费用和预估退出费仍亏，申请减半；下一收盘仍亏申请退出。到期或母目标归零优先全退，半退只申请一轮，全退余量重挂至平，限价不保证成交。'),
        execution='纽约共同收盘确定意图，下一北京时间08时模拟挂单至下一共同收盘或24小时先到者。开盘重定价及分钟成交量规则复用Z3代理。持仓按真实日历计时。延迟对照加一个共同收盘，母目标归零仍立即要求退出。',
        data_visibility='已见历史。ETH、SOL原生分钟成交代理及资金费。信号只读截至共同收盘的标记和冻结母目标。原版长窗与七合约原生短窗只作分账诊断。无实盘或独立前瞻。',
        scoring='首要报告净胜率、平均盈利率／平均亏损率绝对值、单笔净期望与实际占用日效率。首尾不完整单排除。固定中心与固定5日比双成本Calmar，126/252首尾、延迟、平均成交敞口匹配、邻域、固定后段、6/8块PBO与DSR。自然半年分组只作诊断，逐组阻断新开撤最佳段，独立性不足时不升级。')
    for path in (Path(old.__file__),Path(robust.__file__),Path(__file__),PANEL):
        proto['hashes'][path.relative_to(f.x.Z1.REPO).as_posix()]=digest(path)
    write(RUN/'protocol.json',proto)


def decide(age,review,expiry,allowed,net,reason,weak):
    if reason:
        return reason
    if not allowed:
        return 'parent'
    if age>=expiry:
        return 'time'
    if weak and review and age==review+1 and net<=0:
        return 'loss'
    if age==review and net<=0:
        return 'half'
    return ''


def halfyear(date):
    return date[:4]+('-H1' if int(date[5:7])<=6 else '-H2')


class Market:
    def __init__(self,data,src,p,cost):
        self.a,funds,self.terms,self.tick,self.lot,self.minimum,_,_,self.origin=data
        self.funds={j:np.r_[0.,np.cumsum(funds[:,j])] for j in (1,2)}
        self.w=np.array(src['targets'][cost][old.BASE])
        self.d=src['dates']
        self.p=p
        self.fee=COST[cost]
        self.part=.01 if cost=='main' else .005
        self.cache={}
        self.sig={n:signals(self.w,p,n) for n in (3,5,10)}
        self.vol=np.ones_like(p)
        for i in range(20,len(p)):
            self.vol[i]=np.std(np.diff(np.log(p[i-20:i+1]),axis=0),axis=0,ddof=1)

    def quotes(self,i,j,buy):
        key=(i,j,buy)
        if key in self.cache:
            return self.cache[key]
        t,m,o,e,amp=self.terms[i]
        stop=min(m+1440,e)
        stages=[(m,o,amp[j]),(o,stop,.005)] if m<o<stop else [(m,stop,amp[j])]
        fills=[]
        for left,right,dep in stages:
            limit=f.engine.long_price(self.a[t-1,j,3],self.a[left,j,0],buy,dep,self.tick[j])
            bars=self.a[left+1:right-1,j]
            vol=np.where(bars[:,1]<limit,bars[:,4]-bars[:,5],0.) if buy else np.where(bars[:,2]>limit,bars[:,5],0.)
            lots=np.floor(vol*self.part/self.lot[j])
            for z in np.flatnonzero(lots>0):
                fills.append((int(left+2+z),float(limit),int(lots[z])))

        self.cache[key]=fills
        return fills

    def simulate(self,key,delay=0,scale=1.,skip=None,cut=None):
        look,review,expiry,risk=RULES[key]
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
                j=int(self.sig[look][h]) if h>=21 else 0
                if j and self.w[i,j]>0 and halfyear(self.d[i])!=skip:
                    size=min(.10,self.w[i,j],self.w[h,j],risk/max(1e-8,self.vol[h,j]) if risk else .10)
                    size=min(.10,self.w[i,j],size*scale)
                    lots=math.floor(nav[-1]*size/self.a[t-1,j,3]/self.lot[j])
                    if lots*self.lot[j]*self.a[t-1,j,3]<self.minimum[j]:
                        lots=0
                    attempts['signal']+=1
            else:
                age=i-start_i
                q=held*self.lot[j]
                net=cash+q*self.p[i,j]*(1-self.fee)-start_value
                reason=decide(age,review,expiry,self.w[i,j]>0,net,pending,weak)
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
                trades.append(dict(symbol=SYM[j],entry_signal=self.d[start_i-delay],entry_order=self.d[start_i],
                    opened=utc(self.origin,start),end=utc(self.origin,at),closed=not held,eligible=not held,
                    basis=float(basis),weight=float(basis/start_value),net=profit,r=float(profit/basis),
                    funding=float(-paid),fees=float(fees),hours=(at-start)/60,reason=pending or 'open',
                    first_exit=first_exit,weak=weak,fills=executions,step=float(unit)))
        assert len(nav)==end+1 and abs(sum(t['net'] for t in trades)+SEED-nav[-1])<1e-5
        stats=robust.engine.nav_stats(nav,self.d[:end+1],exposure)
        stats.update(average_exposure=float(np.mean(exposure)),turnover=turnover,attempts=dict(attempts),
                     trades=describe(trades),pending=int(bool(held)),max_holding=max([r['hours'] for r in trades] or [0.]))
        return stats,dict(nav=nav,exposure=exposure,rows=trades)


def verify_history(src,b,data):
    original={}
    sl,dates,md=f.engine.calendar('native',src)
    for c,fee in COST.items():
        w=np.array(src['targets'][c][old.BASE])
        _,hybrid=old.replay(src,b,data,c)
        _,native=f.engine.replay(md,dates,w[sl],None,fee,old.BASE,full=True)
        np.testing.assert_allclose(native['nav'],src['paths'][c][old.BASE]['native'],rtol=1e-10)
        original[c]=dict(long=classify(data,hybrid,w,c,True),native=classify(md,native,w[sl],c,False))
    return original


def run():
    src,b=old.inputs()
    dates=src['dates']
    marks=read_json(PANEL)
    assert marks['dates']==dates
    p=np.array(marks['prices'])
    freeze(src,p)
    print('frozen',flush=True)
    _,ds,data=f.tape.load(dates)
    assert ds==dates
    original=verify_history(src,b,data)
    write(RUN/'original.json',original)
    print('original verified',flush=True)
    scores={}
    paths={}
    details={}
    markets={}
    for c in COST:
        market=markets[c]=Market(data,src,p,c)
        a=scores[c]={}
        l=paths[c]={}
        for k in RULES:
            a[k],l[k]=market.simulate(k)
            print(c,k,a[k]['trades']['n'],a[k]['calmar'],flush=True)
            if k in (CENTER,BASE):
                for stop in (421,845):
                    _,short=market.simulate(k,cut=stop)
                    assert short['nav']==l[k]['nav'][:stop+1]
        nav,ref=(np.array(l[k]['nav']) for k in (CENTER,BASE))
        win={f'{h}-{side}':robust.windows(dates[126:],nav[126:],ref[126:],h,side=='tail')
             for h in (126,252) for side in ('head','tail')}
        diff=np.diff(np.log(nav/ref))
        contrib=defaultdict(float)
        for day,x in zip(dates[:-1],diff):
            contrib[halfyear(day)]+=float(x)
        delayed={k:market.simulate(k,delay=1)[0] for k in (CENTER,BASE)}
        # Scale down only the higher-exposure rule. Do not loosen any limit.
        high,low=sorted([CENTER,BASE],key=lambda k:-a[k]['average_exposure'])
        scale=1.
        for _ in range(4):
            scale=min(1.,scale*a[low]['average_exposure']/a[high]['average_exposure'] if scale==1 else
                      scale*a[low]['average_exposure']/matched['average_exposure'])
            matched=market.simulate(high,scale=scale)[0]
        pair={low:a[low],high:matched}
        def fold(i,e):
            return [robust.engine.nav_stats(y[i:e],dates[i:e])['calmar'] for y in (nav,ref)]
        details[c]=dict(windows=win,events=dict(contrib),concentration=robust.concentration(contrib),
                        delay=delayed,matched=pair,scale=scale,late=fold(630,None),
                        folds=[fold(i,i+127) for i in range(630,len(nav)-126,126)],omit={})
    names=list(RULES)
    matrix={c:np.column_stack([np.expm1(np.diff(np.log(paths[c][k]['nav']))) for k in names])[126:] for c in COST}
    pbo={str(n):robust.audit.pbo(matrix,n,names) for n in (6,8)}
    best={v['concentration']['best'] for v in details.values()}-{None}
    for c,d in details.items():
        d['dsr']=robust.dsr(matrix[c],names.index(CENTER),len(names))
        for day in sorted(best):
            d['omit'][day]={k:markets[c].simulate(k,skip=day)[0]['calmar'] for k in (CENTER,BASE)}
    def better(v,k=CENTER):
        return v[k]['calmar']>v[BASE]['calmar']
    matches=[abs(v['matched'][CENTER]['average_exposure']-v['matched'][BASE]['average_exposure'])<1e-4 for v in details.values()]
    gate=robust.decide({c:v['windows'] for c,v in details.items()},{c:v['dsr'] for c,v in details.items()},
          pbo['8']['pbo'],[all(better(a,k) for a in scores.values()) for k in NEAR],
          all(better(v['matched']) for v in details.values()) if all(matches) else None,
          all(better(v['delay']) for v in details.values()),all(better(a) for a in scores.values()),
          walk_forward=False if any(v['late'][0]<=v['late'][1] for v in details.values()) else None)
    write(RUN/'ledger.json',dict(dates=dates,origin=data[-1],paths=paths))
    write(RUN/'results.json',dict(strategy_id='Z3-RT',strategy_version='0.1.0',baseline=BASE,center=CENTER,
        scores=scores,checks=details,pbo=pbo,gate=gate,protocol_sha256=digest(RUN/'protocol.json'),
        artifacts_sha256={n:digest(RUN/n) for n in ('original.json','ledger.json')}))
    print(gate)


if __name__=='__main__':
    RUN.mkdir()
    with catalog_lock(RUN):
        try:
            run()
        except Exception as exc:
            write(RUN/'failed_run.json',dict(error=repr(exc)))
            raise
