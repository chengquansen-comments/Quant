"""Compact deterministic daily intervention. Caller supplies only completed, eligible data."""
from dataclasses import dataclass
from math import fsum
import numpy as np
from .z8_jms93_core import Bottom
from .z8_jmq_auction import clear
from .z8_jmt_core import breadth

@dataclass(slots=True)
class Trend:
    heat: int = 0       # 0 cool, 1 hot, 2 hot with divergence
    soft: bool = False
    until: int = 0
    unlock: float = 0.

    def bid(self, i, q):
        hot = q['breakout'] or (self.heat != 0 and q['above'])
        div = hot and q['divergence']
        if not hot or (i < self.until and q['price'] > self.unlock):
            self.until = 0
        elif div and self.heat != 2 and i >= self.until:
            self.until = i + 5
            self.unlock = q['price'] * (1 + q['vol'])
        self.heat = 2 if div else int(hot)
        warning = q['weak'] or q['broken']
        level = 0. if i < self.until else .25 if self.soft or warning else 1.5 if hot else .7
        self.soft = warning and i >= self.until
        return level

@dataclass(slots=True)
class Halt:
    last: bool = False
    end: int = 0        # negative after one qualifying recovery close
    warning: bool = False
    keep: float = 1.

    def pause(self, i, market, permit, own, btc):
        alert = breadth([btc['alarm']] + [q['alarm'] for q in own.values()])
        if not permit or not market['bull']:
            self.end = 0
        elif self.end:
            good = all(q['recovered'] for q in own.values())
            if i >= abs(self.end) or (good and self.end < 0):
                self.end = 0
            else:
                self.end = -abs(self.end) if good else abs(self.end)
        elif alert and not self.last:
            self.end = i + 20
        self.last = alert
        return bool(self.end) or market['blocked']

    def allowed(self, market, gross, own, btc):
        alert = btc['warn'] and gross >= .75 and 2*sum(q['below'] for q in own.values()) >= len(own)
        early = .9 if gross and (alert or self.warning) else 1.
        self.warning = alert
        if gross and market['mode']=='defend' and not market['bull']:
            stress = sorted(q['sigma'] for q in own.values())
            peak = max(btc['pressure'], stress[-2] if len(stress)>1 else 0.)
            self.keep = min(1.-min(1., max(0.,(peak-1.25)/1.75)), self.keep+.5)
        else:
            self.keep = 1.
        return min(early, self.keep)

def redistribution(w, own, ceiling, bias):
    active = np.flatnonzero(w > 1.e-12)
    bias[w <= 1.e-12] = 0.
    if len(active)<2:
        bias.fill(0.)
        return w
    risk = np.log([max(own[k]['up10'],1.e-8) for k in active])
    diff = np.clip(risk-np.average(risk,weights=w[active]),-.5,.5)
    old = bias[active]
    desired = np.zeros_like(w)
    desired[active] = w[active]*(old+np.clip(diff-old,-.125,.125))
    sell = np.minimum(w,np.maximum(-desired,0.))
    buy = np.minimum(np.maximum(ceiling-w,0.),np.maximum(desired,0.))
    move = min(sum(buy),sum(sell))*(buy/max(1.e-15,sum(buy))-sell/max(1.e-15,sum(sell)))
    bias[:] = np.divide(move,w,out=np.zeros_like(w),where=w>1.e-12)
    return np.maximum(w+move,0.)

def decisions(dates, market, btc, series, opens, *, tilt=False, pool='half', rank=False):
    """No component-name branches. Bottom and Trend are mutually exclusive per member."""
    n = len(series)
    if len(opens)!=n or pool not in ('half','none','step'):
        raise ValueError('准入列表或恢复规则不符')
    state = [None]*n
    ref = np.zeros(n)
    bias = np.zeros(n) if tilt else None
    guard = Halt()
    slack = 0.
    rotate = 0
    waiting = False
    for i,d in enumerate(dates):
        r = market[d]
        mode = r['mode']
        own = {k:f[d] for k,f in enumerate(series) if opens[k]<=d and d in f and f[d]['ready']}
        bid = np.zeros(n)
        iv = np.zeros(n)
        loss = np.zeros(n)
        requests = []
        for k,q in own.items():
            if mode=='defend':
                if not isinstance(state[k],Bottom):
                    state[k] = Bottom()
                keep = state[k].update(q,{})
                bid[k] = keep*(.25+.5*q['rel'])
                requests.append(bid[k] if rank else keep*q['gear'])
            elif mode=='trend':
                if not isinstance(state[k],Trend):
                    state[k] = Trend()
                bid[k] = state[k].bid(i,q)
            else:
                state[k] = None
                bid[k] = .25 if r['probe'] else 0.
            iv[k] = 1./max(1.e-6,q['vol'])
            loss[k] = .35*max(0.,1.-2*q['rel'])
        if guard.pause(i,r,any(bid),own,btc[d]):
            bid.fill(0.)
            requests.clear()
        step = {'trend':3.,'defend':1.5,'bear':.5}[mode]/16
        budget = min(2,len(requests))*np.mean(requests) if requests else 0.
        if budget>0 and pool!='none':
            head = max(0.,fsum(sorted(requests)[-2:])-budget)
            slack = min(.5*head,step+(slack if pool=='half' else 0.))
            budget += slack
        else:
            slack = 0.
        amount = fsum(sorted(bid)[-2:])
        pr = bid*iv
        aim = np.minimum(bid,amount*pr/sum(pr)) if sum(pr)>0 else np.zeros(n)
        aim *= 1-loss
        current = np.minimum(ref+np.clip(aim-ref,-step,step),bid)
        if fsum(current)>amount:
            current *= amount/fsum(current)
        current = np.maximum(current,0.)
        gross = fsum(current)
        if mode=='trend' and gross:
            edge = fsum(current[k]*q['edge'] for k,q in own.items())/gross
            strength = fsum(current[k]*q['rank10'] for k,q in own.items())/gross
            rotate = min(8,max(0,rotate+(1 if strength>=.90 and edge>0 else -1)))
        else:
            rotate = 0
        share = rotate/8
        unit = .75 if r['reserve'] else .85*gross*share
        alt = current*(1.-share)
        gross = fsum(alt)+unit
        factor = guard.allowed(r,gross,own,btc[d])
        ref = current*factor
        idle = r['bounce'] and gross==0
        unit = .5 if waiting and idle else unit*factor
        waiting = idle
        alt *= factor
        if mode=='defend' and own:
            alt = clear(budget*factor,alt,bid*factor)
        if bias is not None:
            alt = redistribution(alt,own,bid*factor,bias)
        assert np.all(alt>=0.) and np.all(alt<=bid*factor+1.e-10)
        if r['blocked'] or guard.end:
            assert not alt.any() and unit==0.
        yield d,np.r_[unit,alt]

def brake(nav, mode='original'):
    """Same negative loading is applied once, before the separate hard admission."""
    if mode=='off':
        return np.zeros(len(nav))
    r = np.diff(np.log(nav))
    up = np.maximum(r,0.)**2
    out = np.zeros(len(nav))
    memory = 0.
    def efficiency(v):
        return float(sum(v)/max(1.e-12,sum(abs(v))))
    for i in range(20,len(nav)):
        slow = max(0.,efficiency(r[i-(10 if mode=='ten' else 20):i]))
        recent = efficiency(r[i-3:i])
        weakness = min(1.,max(0.,slow-recent))*(1.-abs(recent))
        target = .25*slow*weakness
        memory = min(.0625,target) if mode=='step' else memory+float(np.clip(target-memory,-.125,.0625))
        if i>=252:
            ratio = (up[i-10:i].mean()/max(1.e-14,up[i-252:i].mean()))**.5
            out[i] = max(0.,1-1/max(1.,ratio))*memory
    return out
