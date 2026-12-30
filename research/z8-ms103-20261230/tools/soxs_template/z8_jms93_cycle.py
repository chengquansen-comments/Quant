"""Corrected BTC decision layer used by the public research API (JMS93.1)."""
from statistics import fmean
from .z8_jms93_core import decision

def regimes(tape,floors,opt=None):
    """Keep bull/bear risk permissions while merging allocation modes.
    A low price by itself must never block entry into bull-market defense.
    """
    opt=opt or {}
    use_ema=not opt.get('sma')
    period=opt.get('period',140)
    close=[];high=0.;ema=None
    bull=limited=carry=reserve=False
    age=0
    out={}
    for day,_,price,*_ in tape:
        close.append(price);high=max(high,price)
        if use_ema:ema=price if ema is None else ema+(price-ema)*2/148
        if len(close)<350:continue
        avg=fmean(close[-period:])
        band=(ema if opt.get('ema') else max(avg,ema)) if use_ema else avg
        if price>band*1.02:bull=True
        elif price<band*(1-.025):bull=False
        dd=1-price/high
        limited=bull and (dd>.25 or (limited and dd>=.22))
        slope=price>close[-21];mean=fmean(close[-20:])
        recovery=price>mean and slope
        low=not bull and price<floors.get(day,0.)
        carry=not (bull or low or opt.get('lowOnly')) and (
            (dd>.60 and recovery) or (carry and not opt.get('instant') and dd>.57 and (price>=mean or slope)))
        state='defend' if (limited or low or carry) else 'trend' if bull else 'bear'
        # The trend branch and the low-price bear branch have different release clocks.
        blocked=age>=0 and ((low and age<2) or (state=='trend' and (age<2 or not slope)))
        if blocked:state='bear'
        age=min(2,max(0,age)+1) if state=='bear' else -1
        ratio=price/fmean(close[-90:])
        if ratio>1.03:reserve=True
        elif ratio<=.97:reserve=False
        free=state=='bear' and not blocked and not opt.get('oneBear')
        probe=free and recovery and price>=band*.94
        out[day]=dict(mode=state,bull=bull,blocked=blocked,probe=probe,
           reserve=(probe if opt.get('probeOnly') else free and reserve and not opt.get('noReserve')),
           bounce=free and recovery and price/band>=.9 and not opt.get('noIdle'))
    return out
