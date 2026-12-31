"""MS95-102 decisions. Extend only the isolated MS69 research inputs."""
import numpy as np
from . import z8_msz_semi as semi,z8_msz_capital as cap,z8_msz_crypto as coins

def slope_brake(nav,positive,once):
    moves=np.diff(np.log(nav));up=np.maximum(moves,0.)**2
    out=np.zeros(len(nav));memory=0.
    for i in range(20,len(nav)):
        slow=max(0.,semi._efficiency(moves[i-20:i]))
        recent=semi._efficiency(moves[i-3:i])
        # V7 already has its own direction and loss defence.
        use=not positive or recent>0.
        target=.25*slow*min(1.,max(0.,slow-recent))*(1.-abs(recent)) if use else 0.
        if once:memory=min(.0625,target)
        else:memory+=float(np.clip(target-memory,-.125,.0625))
        if i>=252 and memory:
            ratio=(up[i-10:i].mean()/max(1.e-14,up[i-252:i].mean()))**.5
            out[i]=max(0.,1.-1/max(1.,ratio))*memory
    return out

def one(w,own,ceiling,unused):
    if len(w)<=1:return w
    return coins.redistribution(w,own,ceiling,np.zeros_like(w))

def claim(state,plan,held,pending,days=3):
    if days==3:return cap.demand(state,plan,held,pending,3)
    weight={2:.5,4:1/3,5:2/3}[days]
    sign=np.sign(plan);zero=np.zeros_like(plan)
    if state is None:return cap.Window(plan.copy(),zero,None),0.
    gap=abs(plan)-cap.same(plan,held)
    new=np.maximum(0.,np.minimum(abs(plan)-cap.same(plan,state.plan),gap)-pending)
    room=sign*np.maximum(0.,gap-pending)
    # Clip AFTER decay: a partial fill retires its own claim only once.
    need=np.maximum(new,cap.same(room,state.last*weight))
    return cap.Window(plan.copy(),sign*need,None),float(sum(need[:4])+sum(need[4:]))
