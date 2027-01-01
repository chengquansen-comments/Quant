"""MS249–252 portfolio policies. All exposures in units of the fixed account, no I/O."""
import numpy as np
from .z8_mua_model import envelope

def gap(plan,pos,pending):
    same=np.where(plan*pos>0.,np.minimum(abs(plan),abs(pos)),0.)
    return np.maximum(0.,abs(plan)-same-abs(pending))

def evidence(prev,now,prior,price):
    q=prev[0,:4];px=prev[1,:4]/75000.
    cut=np.minimum(np.maximum(0.,q*px-prior[:4]),np.maximum(0.,q-now[0,:4])*px)
    bought=np.maximum(now[0,:4]-q,0.)*px
    charge=lambda x:price(np.r_[x,np.zeros(3)],0.)
    raw=charge(abs(q*px))
    left=charge(abs(q*px)-cut)
    new=charge(abs(q*px)-cut+bought)
    return np.array([sum(cut),sum(bought),max(0.,raw-left),max(0.,new-left)])

def pool(releases,uses):
    # A lot is capacity, not a cash flow. Apply purchases once, oldest first.
    lots=[]
    for new,debit in zip(releases,uses):
        lots.append(max(0.,new))
        for j,v in enumerate(lots):
            paid=min(v,debit);lots[j]-=paid;debit-=paid
    return sum(lots)

def third(key,goal,old,cGap,vGap,prev,amp):
    target=np.array(goal,dtype=float,copy=True);old=np.asarray(old)
    trigger=key in ('250W','251J','251B','252L')and min(cGap,vGap)>1.e-10
    amount=0.;back=0.
    if trigger and amp>0.:
        available=2.*min(cGap,vGap)
        # Existing reductions, including switches, meet the recall first.
        already=max(0.,sum(old)-sum(target))
        step=.05 if prev>1.e-10 and key!='252L'else .025
        limit=min(step*amp,max(0.,available-already))
        inc=np.maximum(0.,target-old)
        amount=min(sum(inc),limit)
        target-=inc*(amount/max(1.e-12,sum(inc)))
        if key=='251B'and prev>1.e-10:
            back=min(sum(target),max(0.,limit-amount))
            target*=max(0.,1.-back/max(1.e-12,sum(target)))
    return np.maximum(target,0.),np.array([float(trigger),amount,back])

def offer(key,grant,trend,room,credit,previous,amp,args):
    common,carry,pos,pend,net,owed,reserve,_,price=args
    target=grant.copy()
    gross=sum(abs(common[4:]))*(1.-reserve)
    start=common*np.repeat(grant,[4,3])*(1.-reserve)
    base=envelope(pos,carry,pend,start,net)
    before=price(base,owed)
    # New risk competes with the unfilled crypto request. No sale credit is anticipated.
    enc=price(np.r_[base[:4],np.zeros(3)],0.)-price(np.r_[abs(pos[:4]),np.zeros(3)],0.)
    budget=max(0.,credit-max(0.,enc))
    strong=min(trend[0,1],trend[1,1])>0.
    permit=key in ('249R','251J','251B','252L')and strong and gross>1.e-10 and budget>1.e-10 and before<.85 and amp>0.
    top=min(1.25+.20*room,1.45)
    room0=max(0.,top-grant[1])
    increment=0.;fee=0.;after=before
    if permit and room0>1.e-10:
        pace=.025 if previous<=1.e-10 or key=='252L'else .05
        add=min(room0,(previous+pace*amp)/gross)
        cost0=price(abs(start),owed)
        def check(d):
            nxt=start.copy();nxt[4:]=common[4:]*(grant[1]+d)*(1.-reserve)
            # Both stand-alone addition and total worst-case obligations must fit.
            loss=max(0.,price(abs(nxt),owed)-cost0)
            stress=price(envelope(pos,carry,pend,nxt,net),owed)
            return loss,stress
        lo,hi=0.,add
        loss,peak=check(hi)
        if loss<=budget and peak<=.85:lo=hi
        else:
            for _ in range(15):
                mid=(lo+hi)/2;loss,peak=check(mid)
                if loss<=budget and peak<=.85:lo=mid
                else:hi=mid
        if lo>1.e-10:
            target[1]+=lo;increment=lo*gross;fee,after=check(lo)
            assert after<=.85+1.e-9 and fee<=budget+1.e-9 and target[1]<=top+1.e-9
    return target,np.array([gross,grant[1],target[1],float(strong),before,after,credit,max(0.,enc),budget,increment,fee,room,top])
