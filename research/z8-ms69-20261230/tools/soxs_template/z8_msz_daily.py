"""Pure signal entry. The caller supplies only completed data and point-in-time admissions."""
from statistics import fmean
import numpy as np
from .z8_jms100_daily import bitcoin,indications
from .z8_msz_crypto import decisions

def regimes(tape,floors):
    # Positive: bull, negative: bear. 2 marks a limited bull and -2 a carried deep recovery.
    # A direct low-price defense is never recorded as a carried deep recovery.
    prices=[];high=0.;phase=-1;age=0;reserve=False;out={}
    for day,_,price,*_ in tape:
        prices.append(price);high=max(price,high)
        if len(prices)<350:continue
        line=fmean(prices[-140:])
        bull=phase>0
        if price>line*1.02:bull=True
        elif price<line*(1-.025):bull=False
        dd=1-price/high
        rising=price>prices[-21];ma=fmean(prices[-20:]);recovery=rising and price>ma
        low=not bull and price<floors.get(day,0.)
        if bull:
            phase=2 if dd>.25 or (phase==2 and dd>=.22)else 1
        else:
            deep=not low and ((dd>.60 and recovery)or(phase==-2 and dd>.57 and (price>=ma or rising)))
            phase=-2 if deep else -1
        blocked=age>=0 and ((low and age<2)or(phase==1 and (age<2 or not rising)))
        mode='bear' if blocked or (phase==-1 and not low)else 'trend' if phase==1 else 'defend'
        age=min(2,max(0,age)+1) if mode=='bear'else -1
        ratio=price/fmean(prices[-90:])
        if ratio>1.03:reserve=True
        elif ratio<=.97:reserve=False
        free=mode=='bear' and not blocked
        out[day]=dict(mode=mode,bull=bull,blocked=blocked,probe=free and recovery and price>=line*.94,
                      reserve=free and reserve,bounce=free and recovery and price/line>=.9)
    return out

def inputs(tape,floors,bars):
    index={t:price for t,_,price,*_ in tape}
    members=[]
    for asset in bars:
        scores=indications(asset,index)
        logret=np.diff(np.log([x[1]for x in asset]))
        for i,(day,*_) in enumerate(asset):
            if day in scores:
                q=scores[day]
                q.pop('strength',None)
                q['up10']=float(np.mean(np.maximum(logret[i-10:i],0.)**2)**.5)
        members.append(scores)
    return regimes(tape,floors),bitcoin(tape),members

def targets(tape,floors,bars,opens,dates,*,pool='half',rank=False):
    market,base,members=inputs(tape,floors,bars)
    return decisions(dates,market,base,members,opens,tilt=True,pool=pool,rank=rank)
