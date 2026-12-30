"""Z8.285-287. Settlement-only per-sleeve observer, same order logic. Paper engine, V7 quoting unchanged. No change to the official module.
The overlay sees holdings marked at the last common close, before later fills.
Reserve is debited before orders. V7 stays on the official daily net-credit convention.
"""
from .z3_short_lots import SEED,TABLE,g,p,x,q,BASE,long_price
from . import z3_priorityflip as pricing
import numpy as np
from datetime import date

def replay(data,dates,weights,semi,fee,key,allocation=None,policy=None,tag='normal',risk=False,full=False,seed=SEED,vols=None,stressmode="normal",delayed=False):
    SEED=seed
    contributions=[];daily_t=[0.];carry=np.zeros(7);liquid0=seed
    limits=np.array([t[0][-1] for t in TABLE])
    capacity=[]
    def fraction(held,add,eq,day):
        if not np.any(add):return 1.
        for amount in (1.,.75,.5,.25):
            test=held+amount*add
            nominal=abs(test)*eq
            if np.any(nominal*np.maximum(1.,1+g.SEVERE)>limits):
                if amount==1:capacity.append([day,g.SYMS[int(np.argmax(nominal*np.maximum(1.,1+g.SEVERE)/limits))],float(eq)])
                continue
            if key==BASE or (nominal.sum()<eq*1.1 and np.all(test[:4]>=0)) or g.stress(test[None],g.SEVERE,eq,TABLE)[0]<=.85:return amount
        return 0.
    a,funding,terms,tick,lot,minimum,fidx,groups,origin=data
    lag,cap,lock=q.SCENARIOS[tag]
    hybrid=semi is not None
    price=a[0,:,0]
    qty=np.trunc(weights[0]*SEED/price/lot)*lot
    if hybrid:qty[4:]=0
    cash=SEED-qty@price
    nav=[SEED];gross=[float(abs(qty*price).sum()/SEED)]
    participation=.01 if fee==x.Z1.FEES['main'] else .005
    if stressmode=='thin':participation*=.5
    journal=[];orders=[];days=[];hold=[];events=[];snap=[(0,qty.copy(),cash)]
    legs=[];flow=np.zeros(7);initial_holding=qty*price
    last=0
    # Fill paths are determined by quote, depth and volume. Only matured fills enter state.
    def settle(at):
        nonlocal cash,last
        assert last<=at
        if risk:
            tmp=cash
            for j in fidx[np.searchsorted(fidx,last):np.searchsorted(fidx,at)]:
                tmp-=qty@funding[j]
                snap.append((int(j),qty.copy(),tmp))
        flow[:]-=qty*funding[last:at].sum(axis=0)
        cash-=qty@funding[last:at].sum(axis=0)
        last=at
    def advance(at,include=False):
        nonlocal cash
        for stamp in sorted(h for h in queue if h<at or (include and h==at)):
            settle(stamp)
            for j,amount,fill,oid in queue.pop(stamp):
                qty[j]=np.rint((qty[j]+amount)/lot[j])*lot[j]
                flow[j]-=amount*fill+abs(amount*fill)*fee
                cash-=amount*fill+abs(amount*fill)*fee
                journal.append([oid,j,stamp,float(fill),float(amount)])
                outstanding[j]-=amount
            if risk:snap.append((stamp,qty.copy(),cash))
    def value(at):
        mark=a[at-1,:,3] if at else price
        bal=cash-qty@funding[last:at].sum(axis=0)
        return bal+qty@mark,bal,mark
    for i,(t,m,o,e,depth) in enumerate(terms):
        total=nav[-1]
        common=weights[max(0,i-lag+1)].copy()
        if not i:carry=common*total
        reserve,credit3,holding3=(0.,0.,0.) if allocation is None else allocation(i,total,carry,liquid0,common)
        initial=total-reserve
        assert initial>0
        cash-=reserve
        v7=common[4:]*initial
        hold.append(v7)
        queue={};outstanding=np.zeros(7)
        for day,at,submit,offset,kind in groups[i]:
            on=kind=='common'
            if not on:
                advance(at)
                equity,bal,anchor=value(at)
                days.append((day,at,equity+reserve,bal+reserve,qty.copy(),0.))
                if policy is None:continue
                result=policy(i,day,kind,equity,initial,common,qty.copy(),anchor,lag)
                if result is None:continue
                target=result
            else:
                anchor=a[t-1,:,3] if t else price
                equity=initial
                target=common*initial/anchor
            advance(submit,True)
            settle(submit)
            px=a[submit,:,0]
            eq=cash+qty@px
            assert eq>0
            held=qty*px/eq
            planned=target*px/eq
            if hybrid:held[4:]=planned[4:]=v7/eq
            elif not on:
                # No credit for V7 exits until filled. Reserve all pending same-side additions.
                inc=np.where(outstanding[4:]*qty[4:]>=0,outstanding[4:],0.)
                planned[4:]=(qty[4:]+inc)*px[4:]/eq
            planned[(planned*held<0)&(abs(qty)>=lot*.5)]=0.
            keep=p.overlap(held,planned)
            f=fraction(held,planned-keep,eq,day)
            request=np.trunc(((keep+f*(planned-keep)-held)*eq/px)/lot)*lot
            # For a flat target the whole inventory is tradable in lots. No mark-to-lot conversion.
            flat=(planned==0.)
            request[flat]=-np.rint(qty[flat]/lot[flat])*lot[flat]
            if not on:request[4:]=0.
            request[(abs(request*px)<minimum)&(request*qty>=0)]=0.
            reduce=(request*qty<0)&(abs(qty)>=lot*.5)
            rotate=reduce.any() and np.any((~reduce)&(request!=0))
            events.append((day,kind,float(f),float(eq),float(abs(request*anchor).sum())))
            for j,r in enumerate(request):
                if not r:continue
                buy=r>0
                stop=min(len(a),submit+1440) if j<4 else e
                stages=[(submit,o,offset[j]),(o,stop,.005)] if j<4 and submit<o<stop else [(submit,stop,offset[j])]
                name=allocation.last['quote']
                prior=weights[max(0,i-1),j]
                lower=weights[i,j]<prior-1e-12
                category='sell' if not buy else ('first' if abs(qty[j])<lot[j]*.5 else ('raise' if weights[i,j]>prior+1.e-12 else 'drift'))
                if delayed and i>0:
                    lower=prior<weights[max(0,i-2),j]-1e-12
                    if buy and category!='first':category='raise' if prior>weights[max(0,i-2),j]+1e-12 else 'drift'
                if delayed and not i:name=pricing.REF
                remain=abs(r)
                if reduce[j]:
                    if lock and i%10<lock:remain=0.
                    elif cap<1 and (cap>0 or rotate):remain=np.floor(remain*cap/lot[j])*lot[j]
                oid=len(orders)
                quotes=[];filled=notional=0.
                outstanding[j]=r
                for begin,end,dep in stages:
                    if remain<lot[j]*.5:break
                    if j>=4 or name==pricing.REF:
                        limit=long_price(anchor[j],a[begin,j,0],buy,dep,tick[j])
                    else:
                        sigma=vols[max(0,i-int(delayed)),1,j]if t>=4320 else 0.
                        limit=pricing.choose(name,j,reduce[j],begin==submit,flat[j],lower,anchor[j],a[begin,j,0],buy,dep,tick[j],category,0.,sigma,0.)
                    assert limit>0 and (limit<a[begin,j,0] if buy else limit>a[begin,j,0])
                    quotes.append([int(begin),int(end),limit])
                    bars=a[begin+1:end-1,j]
                    hurdle=.0005 if stressmode=='cross5' else 0.
                    vol=np.where(bars[:,1]<limit*(1-hurdle),bars[:,4]-bars[:,5],0.) if buy else np.where(bars[:,2]>limit*(1+hurdle),bars[:,5],0.)
                    for h in np.flatnonzero(vol*participation>=lot[j]):
                        amount=min(remain,np.floor(vol[h]*participation/lot[j])*lot[j])
                        queue.setdefault(begin+2+int(h),[]).append((j,amount if buy else -amount,limit,oid))
                        remain-=amount
                        filled+=amount;notional+=amount*limit
                        if remain<lot[j]*.5:break
                orders.append([day,kind,int(j),bool(reduce[j]),float(r),float(anchor[j]),float(filled),float(notional),
                               float(max(0.,abs(r)-filled)),quotes])
        row=allocation.last
        release=0.
        advance(e)
        settle(e)
        credit=float(semi[i]*initial)*row['vratio'] if hybrid else 0.
        cash+=credit
        mark=a[e-1,:,3]
        carry=qty*mark
        if hybrid:carry[4:]=v7
        liquid0=cash+qty@mark+release
        cash+=reserve+credit3
        contributions.append([credit,credit3,initial,reserve,holding3])
        closing=cash+qty@mark
        assert closing>0
        pieces=qty*mark-initial_holding+flow
        part=np.array([sum(pieces[:4]),sum(pieces[4:])+credit,credit3])
        assert abs(part.sum()-(closing-total))<1.e-5,(i,part.sum(),closing-total)
        legs.append(part)
        if hasattr(allocation,'observe'):allocation.observe(i,total,closing,part.copy())
        nav.append(float(closing))
        gross.append(float((abs(qty*mark).sum()+(abs(v7).sum() if hybrid else 0)+holding3)/closing))
        days.append((dates[i+1],e,closing,cash,qty.copy(),credit+credit3))
        if risk:snap.append((e,qty.copy(),cash))
        # Pending orders can fill between this mark and the next submission. Carry their cash flows forward.
        initial_holding=qty*mark;flow[:]=0.
        advance(len(a),True)
        assert not queue and (i+1==len(terms) or last<=terms[i+1][1])
    # Reconstruct equity independently from price P&L, actual quantities, funding and fees.
    pos=np.trunc(weights[0]*SEED/price/lot)*lot
    if hybrid:pos[4:]=0
    index=cursor=0
    start=SEED
    error=0.
    ledger=[];daily=[SEED]
    for day,at,closing,bal,saved,v in days:
        mark=a[at-1,:,3]
        pnl=pos*(mark-(a[cursor-1,:,3] if cursor else price))
        charge=paid=turn=0.
        while index<len(journal) and journal[index][2]<at:
            _,j,h,fill,amount=journal[index]
            assert cursor<=h
            paid+=pos@funding[cursor:h].sum(axis=0)
            cursor=h
            pos[j]=np.rint((pos[j]+amount)/lot[j])*lot[j]
            pnl[j]+=amount*(mark[j]-fill)
            charge+=abs(amount*fill)*fee
            turn+=abs(amount*fill)
            index+=1
        paid+=pos@funding[cursor:at].sum(axis=0)
        cursor=at
        error=max(error,abs(start+pnl.sum()+v-paid-charge-closing),abs(bal+pos@mark-closing))
        assert np.max(abs(pos-saved))<1e-8
        daily.append(float(closing));daily_t.append(turn/start)
        if full:ledger.append([day,int(at),float(start),float(bal),float(closing),pos.tolist(),mark.tolist(),pnl.tolist(),v,float(-paid),float(-charge),float(turn)])
        start=closing
    assert error<1e-6 and index==len(journal)
    assert (date.fromisoformat(dates[-1])-date.fromisoformat(dates[0])).days==len(days)
    nav=np.array(nav);daily=np.array(daily)
    return dict(legs=np.stack(legs),nav=nav,calendar=daily,gross=np.asarray(gross),turn=np.asarray(daily_t[1:]),flows=np.array(contributions),error=error,
                ledger=ledger,orders=orders,fills=journal,events=events)
