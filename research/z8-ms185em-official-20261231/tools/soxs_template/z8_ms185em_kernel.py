"""MS185EM day-close authorization. No account calls or orders."""
from dataclasses import replace
import numpy as np
from .z8_mts_model import family,room,permit
from .z8_mtq_model import Budget,full

MODEL=family['185EM']

def signals(marks):
    x=np.asarray(marks,dtype=float)
    if x.shape!=(253,2) or not np.isfinite(x).all() or x.min()<=0:
        raise ValueError('缺少连续253个共同收盘的调拨前净值')
    ret=x[1:]/x[:-1]-1.
    v=np.stack([np.maximum(np.std(ret[-n:],0,ddof=1),1.e-6) for n in (63,126,252)])
    r=v[:,1]/v.sum(1)
    logs=np.diff(np.log(x),axis=0)
    def trend(n):
        y=logs[-n:]
        return y.sum(0)/np.maximum(np.sqrt((y*y).sum(0)),1.e-12)
    return r,np.stack([trend(n)for n in (21,63,252)])

def grant(r,trend,common,carry,held,pend,net,owed,prior,deploy,reserve,prev,nominal,eq,stress,free):
    from .z3_short_lots import TABLE,g
    if not 0<=reserve<1 or eq<=0:raise ValueError('权益或本金占用无效')
    req=np.array([sum(abs(common[:4])),sum(abs(common[4:]))])
    bid=full(replace(MODEL,cap=.25),r,req)
    baseline=1.+bid if free else np.ones(2)
    budget=Budget(stress)
    budget.joint=False
    if reserve>1.e-10:
        add,info=budget.offer(MODEL,common,carry,held,pend,net,owed,prior,deploy,reserve,bid)
        if info[0]:baseline=1.+add
    left,pressure=room(common,carry,held,pend,net,owed,reserve,baseline,stress)
    desired,feature=permit(MODEL,r,trend,baseline,left)
    mass=abs(common)*(1.-reserve)
    gross=np.array([sum(mass[:4]),sum(mass[4:])])
    trial=np.maximum(0.,prev+np.clip(desired-1.-prev,-.10,.05))
    trial[gross<1.e-10]=0.
    nxt=gross*trial
    rise=np.maximum(0.,nxt-nominal)
    if sum(rise)>.05:
        nxt=np.minimum(nxt,nominal)+rise*(.05/sum(rise))
        trial=np.divide(nxt,gross,out=np.zeros(2),where=gross>1.e-10)
    proposal=np.minimum(1.+trial,1.25+.20*left)
    available=eq*(1.-reserve)
    for share in (1.,.75,.5,.25,0.):
        actual=1.+share*(proposal-1.)
        if share==0:break
        env=np.maximum(abs(carry)/(1.-reserve),abs(common)*np.repeat(actual,[4,3]))
        try:sev=g.stress((env*np.sign(-g.SEVERE))[None],1.1*g.SEVERE,available,TABLE)[0]
        except ValueError:continue
        if sev<=.85 and budget.admit(env,reserve):break
    next_grant=np.where(gross>1.e-10,actual-1.,0.)
    return dict(boost=actual.tolist(),desired=desired.tolist(),base=baseline.tolist(),pressure=float(pressure),
                spare=float(left),decay=float(feature[2])if feature[0]else None,
                granted=next_grant.tolist(),nominal=(next_grant*gross).tolist())
