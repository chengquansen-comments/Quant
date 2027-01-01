"""Only soft permissions, no time/data IO. Explicit prior obligation and maximum checks remain downstream."""
import numpy as np
def down(base,pre,tilted,limit,aggregate=False):
    # Original component and basket cuts are both reductions versus already authorized size.
    if aggregate:
        old=max(float(sum(base)-sum(pre)),0.)
        add=max(float(sum(pre)-sum(tilted)),0.)
        mass=min(old,add,limit)
        if mass<=1.e-12:return tilted.copy(),0.
        result=tilted+(pre-tilted)*(mass/add)
    else:
        both=np.minimum(np.maximum(0.,base-pre),np.maximum(0.,pre-tilted))
        mass=min(float(both.sum()),limit)
        if mass<=1.e-12:return tilted.copy(),0.
        result=tilted+both*(mass/both.sum())
    assert np.all(result>=tilted-1.e-12) and np.all(result<=np.maximum(pre,tilted)+1.e-12)
    assert np.array_equal(result>1.e-10,tilted>1.e-10)
    return result,mass
def growth(base,request,grant,remaining,limit,aggregate=False):
    # Do not touch native BTC rotations or the sector multiplier.
    if remaining<=0. or grant<=1.:return grant,0.
    total=float(sum(request))*remaining
    if total<=1.e-10:return grant,0.
    premium=max(0.,float(sum(request)-sum(base))) if aggregate else np.maximum(0.,request-base).sum()
    amount=min(limit,premium*remaining,(grant-1.)*total)
    if amount<=1.e-12:return grant,0.
    y=max(1.,grant-amount/total)
    assert 1.<=y<=grant
    return y,amount
def claim(wood,plan,limit):
    d=plan-wood
    gap=sum(abs(d))
    if gap<=limit:return plan.copy(),gap
    if limit<=0.:return wood.copy(),0.
    return wood+d*(limit/gap),limit
def step(prev,amp):
    return (.05 if prev>1.e-10 else .025)*amp
