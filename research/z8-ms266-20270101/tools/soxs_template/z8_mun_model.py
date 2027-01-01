"""Bounded capacity probes, with no order timing or asset selection."""
import numpy as np
def near(limit,opening,tick,pct):
    steps=max(0,(round(limit/tick)-int(np.floor(opening/tick+1.e-9))-1)*pct//100)
    return (round(limit/tick)-steps)*tick if steps else limit
def permission(k,layer,phase,drawdown,stress):
    return {'262M':phase==0,'263F':phase==1,'264E':drawdown>=.05,'265K':stress>=.85}.get(k,False)
def resize(k,native,room,args,cap,envelope):
    common,carry,pos,pend,net,owed,reserve,_,price=args
    actual=common*(1.-reserve)
    gross=np.array([sum(abs(actual[:4])),sum(abs(actual[4:]))])
    adding=k in ('262M','263F')
    top=np.array([1.25,1.25+.2*room])
    sign=1. if adding else -1.
    free=np.maximum(0.,top-native if adding else native-1.)
    need=free*gross
    shift=sign*min(1.,cap/max(need.sum(),1.e-12))*free*(gross>1.e-9)
    def burden(target):
        plan=actual*np.repeat(target,[4,3])
        return price(envelope(pos,carry,pend,plan,net),owed)
    before=burden(native)
    if adding and np.any(shift):
        if before>=.85:shift*=0.
        elif burden(native+shift)>.85:
            a=0.;b=1.
            for _ in range(14):
                f=(a+b)/2
                if burden(native+f*shift)>.85:b=f
                else:a=f
            shift*=a
    after=burden(native+shift)
    amount=float(shift@gross)
    assert abs(amount)<=cap+1.e-9 and np.min(native+shift)>=1.-1.e-9
    assert not adding or amount<=1.e-12 or after<=.850001
    return native+shift,[amount,shift[0]*gross[0],shift[1]*gross[1],before,after]
