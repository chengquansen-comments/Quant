"""JMS93–97: deterministic decisions on closed daily bars. No IO or historical target lookup."""
from math import fsum
from statistics import fmean
import numpy as np
from .z8_jmt_core import breadth
from .z8_jmq_auction import clear

def regimes(tape,floors,opt=None):
    """Return three sizing regimes with the bull-market flag retained as an independent guard."""
    opt=opt or {}
    close=[];high=0.;ema=None
    bull=limited=carry=reserve=False
    age=0  # -1 outside bear, 0 unseasoned, otherwise consecutive bear days capped at two
    out={}
    for day,_,price,*_ in tape:
        close.append(price);high=max(high,price)
        ema=price if ema is None else ema+(price-ema)*2/148
        if len(close)<350:continue
        line=fmean(close[-140:])
        band=line if opt.get('sma') else ema if opt.get('ema') else max(line,ema)
        if price>band*1.02:bull=True
        elif price<band*(1-.025):bull=False
        dd=1-price/high
        limited=bull and (dd>.25 or (limited and dd>=.22))
        slope=price>close[-21];mean=fmean(close[-20:])
        recovery=slope and price>mean
        low=price<floors.get(day,0.)
        # Leaving a true low resets carry. Only a new deep rebound can arm it again.
        keep=carry and dd>.57 and (price>=mean or slope)
        deep=not bull and not low and (dd>.60 and recovery or (keep and not opt.get('instant')))
        if opt.get('lowOnly'):deep=False
        state=('defend' if limited else 'trend') if bull else ('defend' if low or deep else 'bear')
        blocked=age>=0 and ((state=='defend' and low and age<2) or (state=='trend' and (age<2 or not slope)))
        if blocked:state='bear'
        carry=deep and not blocked
        age=min(2,max(0,age)+1) if state=='bear' else -1
        ratio=price/fmean(close[-90:])
        if ratio>1.03:reserve=True
        elif ratio<=.97:reserve=False
        free=state=='bear' and not blocked
        probe=free and recovery and price>=band*.94
        bounce=free and recovery and price/band>=.9 and not opt.get('noIdle')
        allocation=free and reserve
        if opt.get('noReserve'):allocation=False
        elif opt.get('probeOnly'):allocation=probe
        elif opt.get('oneBear'):probe=allocation=bounce=False
        out[day]=dict(mode=state,bull=bull,blocked=blocked,probe=probe,reserve=allocation,bounce=bounce)
    return out

class Bottom:
    """One reversal phase per asset, shared by the single-asset and aggregate requests."""
    def __init__(self):
        self.phase=0   # 0 idle, 1 armed, 2 active
        self.units=0
        self.rose=False

    def update(self,q,opt):
        top,weak=q['absolute']
        falling=q['direction']<0
        if q['inside'] and (self.phase==2 or self.phase==1 and falling and weak):
            self.phase=2
            self.units=min(8,self.units+int(not self.units or falling))
            self.rose=False
        else:
            self.phase=int(top and weak)
            rose=q['direction']>0
            if rose and (self.rose or opt.get('oneRise')):self.units=max(0,self.units-1)
            self.rose=rose
        return 1-self.units/8

class Request:
    def __init__(self):
        self.defense=Bottom()
        self.hot=self.soft=self.div=False
        self.until=self.unlock=0
    def next(self,i,q,mode,probe,opt):
        if mode!='trend':
            self.hot=self.soft=self.div=False
            self.until=0
        if mode=='defend':
            keep=self.defense.update(q,opt)
            bid=.25+.5*q['rel']
            budget=q['gear']
            if opt.get('gearOnly'):bid=budget
            if opt.get('rankOnly'):budget=bid
            return keep*bid,keep*budget
        self.defense=Bottom()
        if mode=='bear':return (.25 if probe else 0.),0.
        self.hot=q['breakout'] or (self.hot and q['above'])
        div=self.hot and q['divergence']
        if not self.hot or i<self.until and q['price']>self.unlock:self.until=0
        elif div and not self.div and i>=self.until:
            self.until=i+5;self.unlock=q['price']*(1+q['vol'])
        self.div=div
        warning=q['weak']or q['broken']
        level=0. if i<self.until else .25 if self.soft or warning else 1.5 if self.hot else .7
        self.soft=warning and i>=self.until
        return level,0.

class Safety:
    def __init__(self):
        self.last=self.repair=self.warning=False
        self.until=0;self.keep=1.
    def halt(self,i,market,permit,own,btc,opt):
        alert=breadth([btc['alarm']]+[q['alarm'] for q in own.values()])
        if not permit or not (market['bull'] or opt.get('oneGuard') and market['mode']=='defend'):
            self.until=0;self.repair=False
        elif self.until:
            clear_now=all(q['recovered']for q in own.values())
            if i>=self.until or self.repair and clear_now:self.until=0
            self.repair=clear_now and bool(self.until)
        elif alert and not self.last:self.until=i+20
        self.last=alert
        return bool(self.until) or market['blocked']
    def discount(self,market,gross,own,btc,opt):
        warn=btc['warn'] and gross>=.75 and 2*sum(q['below'] for q in own.values())>=len(own)
        early=.9 if gross and (warn or (self.warning and not opt.get('noEcho'))) else 1.
        self.warning=warn
        if gross and market['mode']=='defend' and (not market['bull'] or opt.get('oneGuard') or opt.get('bothPressure')):
            stress=sorted(q['sigma'] for q in own.values())
            shock=max(btc['pressure'],stress[-2] if len(stress)>1 else 0.)
            self.keep=min(1.-min(1.,max(0.,(shock-1.25)/1.75)),self.keep+.5)
        else:self.keep=1.
        return min(early,self.keep)

def decision(dates,market,btc,series,opens,opt=None):
    """One causal pass. All component positions use the same rule, eligibility and cap."""
    opt=opt or {}
    n=len(series)
    if n!=len(opens):raise ValueError('每个成员都需要入篮时点')
    coins=[Request()for _ in series];guard=Safety()
    ref=np.zeros(n);rotate=0;waiting=False
    for i,d in enumerate(dates):
        r=market[d];mode=r['mode'];index=btc[d]
        own={j:f[d] for j,f in enumerate(series)if opens[j]<=d and d in f and f[d]['ready']}
        bid=np.zeros(n);pool=np.zeros(n);iv=np.zeros(n);loss=np.zeros(n)
        for j,q in own.items():
            bid[j],pool[j]=coins[j].next(i,q,mode,r['probe'],opt)
            iv[j]=1./max(1.e-6,q['vol'])
            loss[j]=.35*max(0.,-q['strength'])
        if guard.halt(i,r,any(bid),own,index,opt):bid.fill(0.);pool.fill(0.)
        limit={'trend':3.,'defend':1.5,'bear':.5}[mode]
        amount=fsum(sorted(bid)[-2:])
        budget=min(2,len(own))*np.mean(pool[list(own)]) if mode=='defend' and own else 0.
        single=mode=='defend' and opt.get('single')
        if single:amount=budget
        priority=bid*iv
        if opt.get('clip') and sum(priority)>0:
            aim=np.minimum(bid,amount*priority/sum(priority))
        else:aim=clear(amount,priority,bid)
        if not (mode=='defend'and opt.get('noWeakCut')):aim*=1-loss
        step=limit/16
        current=np.minimum(ref+np.clip(aim-ref,-step,step),bid)
        if fsum(current)>amount:current*=amount/fsum(current)
        current=np.maximum(current,0.)
        gross=fsum(current)
        if mode=='trend' and gross:
            edge=fsum(current[j]*v['edge']for j,v in own.items())/gross
            rank=fsum(current[j]*v['rank10']for j,v in own.items())/gross
            rotate=min(8,max(0,rotate+(1 if rank>=.90 and edge>0 else -1)))
        else:rotate=0
        fraction=rotate/8
        # The bear allocation cannot exceed 0.5 before BTC, so the reserve always fits.
        unit=.75 if r['reserve'] else .85*gross*fraction
        alt=current*(1.-fraction)
        gross=fsum(alt)+unit
        factor=guard.discount(r,gross,own,index,opt)
        ref=current*factor
        idle=r['bounce'] and gross==0
        unit=.5 if waiting and idle else unit*factor
        waiting=idle
        alt*=factor
        if mode=='defend' and own and not single:
            alt=clear(budget*factor,priority if opt.get('direct') else alt,bid*factor)
        assert not np.any(alt<0) and np.all(alt<=bid*factor+1.e-10)
        if r['blocked'] or guard.until:assert not alt.any()and unit==0
        assert fsum(alt)+unit<=(1.5 if mode=='bear'else limit)+1.e-10
        yield d,np.r_[unit,alt]
