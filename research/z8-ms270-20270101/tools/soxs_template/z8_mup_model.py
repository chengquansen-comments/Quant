"""MS270–272 local permission math only. No IO, stock names, future selections or tape attribution."""
import numpy as np
def credit(flows):
    """Finite five-period FIFO. Report only surviving previous and last-period credit."""
    lots=[]
    for v,payment in flows:
        lots.append(max(0.,v))
        for j,balance in enumerate(lots):
            paid=min(balance,payment)
            lots[j]-=paid;payment-=paid
    return sum(lots[:-1]),lots[-1]
def transmission(flow,weak,sync,prior):
    old,new=credit(flow)
    usable=old*(1.-weak)+new
    result=usable-max(0.,usable-prior)*sync
    return min(old+new,max(0.,result))
def cycle(pnl,i):
    if i<22:return 0.,0.
    scale=np.maximum(1.e-12,np.mean(pnl[i-21:i]**2,axis=0)**.5)
    same=min(1.,max(0.,min(-pnl[i]/scale)))
    weak=min(1.,max(0.,-pnl[i-4:i+1,1].sum()/(scale[1]*5**.5)))
    return weak,same
def score(held,peak,pnl,diag,eff):
    loss=np.maximum(0.,peak-np.maximum(0.,pnl))
    q=np.maximum(1.e-12,peak+held*np.sqrt(np.maximum(0.,diag)))
    slow=.5*(np.maximum(0.,eff[:,1])+np.maximum(0.,eff[:,2]))
    fatigue=np.minimum(1.,2.*np.minimum(slow,np.maximum(0.,slow-eff[:,0])))
    return np.where((peak>1.e-10)&(held>1.e-10),np.minimum(1.,loss/q)*fatigue,0.)
def sell(want,held,floor,fast,mid,last,amp):
    pause=np.maximum(floor,np.minimum(held,want))
    vote=(mid<0.) if last is None else .5*((last<0.).astype(float)+(mid<0.).astype(float))
    sale=np.maximum(0.,pause-floor)*(fast<0.)*vote*(want<=held)
    sale*=min(1.,.025*amp/max(1.e-12,sum(sale)))
    return pause-sale,sale
def park(v,old,cr,semi,amp):
    """One-sided restriction on new third-sleeve applications only."""
    target=np.array(v,dtype=float,copy=True)
    ask=min(cr,semi)
    now=max(0.,sum(old)-sum(target))
    inc=np.maximum(0.,target-old)
    amount=min(sum(inc),.025*amp,max(0.,2.*ask-now)) if ask>1.e-10 else 0.
    target-=inc*(amount/max(1e-12,sum(inc)))
    return np.maximum(0.,target),np.array([float(ask>1.e-10),amount,0.])
