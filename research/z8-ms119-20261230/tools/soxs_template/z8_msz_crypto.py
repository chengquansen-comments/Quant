"""MS69 research. One daily decision, no account or market I/O.

The BTC state comes from z8_jms93_cycle.regimes. Only an unblocked bear
session can request a bounce. Member clocks advance on eligible dates only.
"""
from dataclasses import dataclass
from math import fsum

import numpy as np

from .z8_ms_kernel import Bottom, Halt, clear, redistribution


@dataclass(slots=True)
class Trend:
    heat: int = 0
    soft: bool = False


@dataclass(slots=True)
class Pause:
    heat: int
    until: int
    unlock: float


def _trend(i, q, prior):
    """An active pause excludes a carried weak bid, including on its last day."""
    if not isinstance(prior, (Trend, Pause)):
        prior = Trend()
    hot = q['breakout'] or (prior.heat != 0 and q['above'])
    div = hot and q['divergence']
    heat = 2 if div else int(hot)
    if hot and isinstance(prior, Pause) and i < prior.until:
        if not q['price'] > prior.unlock:
            prior.heat = heat
            return prior, 0.
        # Price release has precedence even if divergence just appeared.
    elif div and prior.heat != 2:
        return Pause(heat, i + 5, q['price'] * (1 + q['vol'])), 0.
    soft = q['weak'] or q['broken']
    low = soft or (isinstance(prior, Trend) and prior.soft)
    return Trend(heat, soft), .25 if low else 1.5 if hot else .7


def decisions(dates, market, btc, series, opens, *, tilt=True, pool='half', rank=False):
    """Emit BTC and each member in original input order. Defaults are MS02.

    Excluding type tags, each eligible member carries at most three request
    fields plus ref and optionally bias. The four Halt fields are shared.
    The remaining shared value belongs to one mode at a time: rotation count,
    unspent recovery, or the immediately preceding idle bounce flag.
    """
    n = len(series)
    if len(opens) != n or pool not in ('half', 'none', 'step'):
        raise ValueError('准入列表或恢复规则不符')
    state = [None] * n
    ref = np.zeros(n)
    bias = np.zeros(n) if tilt else None
    guard = Halt()
    last_mode, carry = None, 0
    for i, d in enumerate(dates):
        r = market[d]
        mode = r['mode']
        if r['bounce'] and (mode != 'bear' or r['blocked']):
            raise ValueError('反弹许可只适用于未阻断的熊市')
        if mode != last_mode:
            carry = 0
            last_mode = mode
        own = {k: f[d] for k, f in enumerate(series)
               if opens[k] <= d and d in f and f[d]['ready']}
        bid = np.zeros(n)
        iv = np.zeros(n)
        loss = np.zeros(n)
        requests = []
        for k, q in own.items():
            if mode == 'defend':
                if not isinstance(state[k], Bottom):
                    state[k] = Bottom()
                keep = state[k].update(q, {})
                bid[k] = keep * (.25 + .5*q['rel'])
                requests.append(bid[k] if rank else keep*q['gear'])
            elif mode == 'trend':
                state[k], bid[k] = _trend(i, q, state[k])
            else:
                state[k] = None
                bid[k] = .25 if r['probe'] else 0.
            iv[k] = 1./max(1.e-6, q['vol'])
            loss[k] = .35*max(0., 1.-2*q['rel'])
        if guard.pause(i, r, any(bid), own, btc[d]):
            bid.fill(0.)
            requests.clear()
        step = {'trend': 3., 'defend': 1.5, 'bear': .5}[mode]/16
        if mode == 'defend':
            # Include zero requests from admitted, ready members in the mean.
            count = len(requests)
            budget = min(2, count)*np.mean(requests) if count else 0.
            if count > 2 and budget > 0 and pool != 'none':
                head = max(0., fsum(sorted(requests)[-2:])-budget)
                carry = min(.5*head, step+(carry if pool == 'half' else 0.))
                budget += carry
            else:
                carry = 0.
        amount = fsum(sorted(bid)[-2:])
        pr = bid*iv
        total = sum(pr)
        aim = np.minimum(bid, amount*pr/total) if total > 0 else np.zeros(n)
        aim *= 1-loss
        current = np.minimum(ref+np.clip(aim-ref, -step, step), bid)
        mass = fsum(current)
        if mass > amount:
            current *= amount/mass
        current = np.maximum(current, 0.)
        gross = fsum(current)
        share = 0.
        if mode == 'trend':
            if gross:
                edge = fsum(current[k]*q['edge'] for k,q in own.items())/gross
                strength = fsum(current[k]*q['rank10'] for k,q in own.items())/gross
                carry = min(8, max(0, carry+(1 if strength >= .90 and edge > 0 else -1)))
            else:
                carry = 0
            share = carry/8
        unit = .75 if r['reserve'] else .85*gross*share
        alt = current*(1.-share)
        gross = fsum(alt)+unit
        factor = guard.allowed(r, gross, own, btc[d])
        ref = current*factor
        idle = r['bounce'] and gross == 0
        unit = .5 if mode == 'bear' and carry and idle else unit*factor
        if mode == 'bear':
            carry = idle
        alt *= factor
        ceiling = bid*factor
        if mode == 'defend' and own:
            alt = clear(budget*factor, alt, ceiling)
        if bias is not None:
            alt = redistribution(alt, own, ceiling, bias)
        assert np.all(alt >= 0.) and np.all(alt <= ceiling+1.e-10)
        if r['blocked'] or guard.end:
            assert not alt.any() and unit == 0.
        yield d, np.r_[unit, alt]
