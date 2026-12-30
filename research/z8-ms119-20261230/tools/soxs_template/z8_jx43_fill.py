"""JX26 execution stresses. Isolated AX adapter, custom decision callback. Prior notional remains fully reserved."""
from .z8_break_math import goals as original_goals
from .z7_inventory_math import allocate
from .z3_short_lots import TABLE,g
from types import SimpleNamespace
from datetime import date
import numpy as np
def live_room(held,prev_core,w,shadow):
    x=np.maximum(abs(held)/prev_core,abs(w))
    # Reuse the formal 100k stress scale; the engine additionally checks actual order tiers.
    over=np.sum(x)
    if over>=.90:return 0.
    return max(0.,min(shadow,.9-over,.85-g.stress((x*np.sign(-g.SEVERE))[None,:],1.1*g.SEVERE,100000.,TABLE)[0]))

def goals(old,cap,B,feature):
    # Position 3 is an unused slot of the frozen legacy array layout, never a price or signal.
    assert feature[1][3]==0. and feature[3][6]==0.
    vec=original_goals(old[:3]+[0.]+old[3:],cap,B,feature)
    assert vec[3]==0.
    return vec[:3]+vec[4:]

def bind(d,plan,book,riskbook,late=False,switch=None,trace=False,venue=None):
    q={};last=0.;pending={};debit=0.;history=[];ramp=0.
    delayed_sale=False
    basis={};bank=0.
    active=np.ones(2)
    granted=np.zeros(2);prevnom=np.zeros(2);prevlegs=np.zeros(7);locked=np.zeros(2)
    last_leader=-1;last_move=-1
    rows=[];out=SimpleNamespace(rows=rows)
    def step(i,eq,carry,prev_core,common):
        nonlocal bank,delayed_sale,q,last,pending,debit,plan,ramp,active,granted,prevnom,prevlegs,locked,last_leader,last_move
        if switch and i in switch:plan=switch[i]
        symbols,series,ceiling,kind,limits,pre,B=book[plan]
        par=riskbook[plan]
        universe=list(symbols)
        cl={s:d.cl[s][i] for s in universe}
        prior=sum(abs(q[s])*cl[s] for s in q)/eq
        old=[q.get(s,0.)*cl[s]/eq for s in symbols]
        ceiling_room=live_room(carry,prev_core,common,d.room[i])
        cap=min(B*ceiling[i],ceiling_room)
        ramp=min(cap,ramp+(.025 if ramp<=1.e-10 else .05)) if pre else cap
        cap=ramp
        history.append(cap)
        stable=min(history[-par['life']:]) if len(history)>=par['life'] else 0.
        lead=-1;bound=1.;riskLoss=0.;clipped=0.;budget=cap
        key,recipe=series[i]
        anchor=(key=='J01' or key.startswith('LIQ'))
        ceiling_trade=cap
        if key=='JX':
            mult=recipe.leverage
            if mult>1. and cap>0.:
                # No credit for unfilled sales or for correlation in the safety envelope.
                floor=max(cap,prior)
                envelope=np.maximum(abs(carry)/eq,abs(common)*(1.-floor))
                try:stress=g.stress((envelope*np.sign(-g.SEVERE))[None],1.1*g.SEVERE,eq,TABLE)[0]
                except ValueError:stress=1.
                # 100% loss of the incremental notional is charged to the stress budget.
                ceiling_trade=max(cap,min(B,mult*cap,.9-sum(envelope),.85-stress))
            pnl=sum(q.get(s,0.)*(cl[s]-basis.get(s,cl[s]))for s in symbols)
            # Match signed earlier holdings against today's core requests at decision time.
            coreheld=carry/prev_core
            matched=np.where(coreheld*common>0,np.minimum(abs(coreheld),abs(common)),0.)
            need=max(0.,float(sum(abs(common))-sum(abs(coreheld))))
            gross_need=float(sum(abs(common)-matched))
            profits=[q.get(s,0.)*(cl[s]-basis.get(s,cl[s]))/eq for s in symbols]
            raw=recipe.decide(i,old,cap,ceiling_trade,bank/eq,pnl/eq,need,gross_need,profits)
        elif anchor:
            raw=goals([max(0.,z) for z in old[:6]],cap,B,recipe)+[0.]*(len(old)-6)
        else:
            w=np.asarray(recipe,float)
            raw=list(cap*w/max(1.,np.abs(w).sum()))
        goal=np.asarray(raw,float)
        before_limit=sum(abs(goal))
        keep=np.where(goal*np.array(old)>0.,np.sign(goal)*np.minimum(abs(goal),np.abs(old)),0.)
        pace=.025 if last<=1.e-10 else .05
        share=min(1.,pace/max(sum(abs(goal-keep)),1e-15))
        target=keep+share*(goal-keep);last=sum(abs(target))
        want={s:eq*z/cl[s]for s,z in zip(symbols,target)}
        if late:
            assert not switch
            want,pending=pending,want
            amount=sum(abs(v)*cl[s] for s,v in want.items())
            if amount>ceiling_trade*eq:want={s:v*ceiling_trade*eq/amount for s,v in want.items()}
        wanted={s:want.get(s,0.)for s in universe}
        deploy=sum(abs(wanted[s])*cl[s] for s in universe)
        assert deploy/eq<=ceiling_trade+1.e-10
        op={s:d.op[s][i+1]for s in universe}
        fixed={s:(np.sign(wanted[s])*min(abs(wanted[s]),abs(q.get(s,0.))) if wanted[s]*q.get(s,0.)>0 else 0.)for s in universe}
        sold=sum(abs(q.get(s,0.)-fixed[s])*op[s]for s in universe)
        buys=sum(abs(wanted[s]-fixed[s])*op[s]for s in universe)
        left=max(0.,sum(abs(wanted[s])*cl[s]-abs(fixed[s])*op[s]for s in universe)-sold*d.fee)
        scale=min(1.,left/max(buys*(1+d.fee),1.e-15))
        units={s:fixed[s]+scale*(wanted[s]-fixed[s])for s in universe}
        mode=execution_case
        conflict=sold>1.e-9 and buys>1.e-9
        block=(mode=='blocked' and sold>1.e-9 and not delayed_sale)
        delayed_sale=block
        if block:units={s:q.get(s,0.) for s in universe}
        if mode=='half':
            # Reduce half. No redeployment of the required proceeds until the old order fills.
            for s in universe:
                oldqty=q.get(s,0.)
                if units[s]<oldqty:units[s]=.5*(oldqty+units[s])
                elif units[s]>oldqty:units[s]=oldqty if sold>1.e-9 else .5*(oldqty+units[s])
                if units[s]*op[s]<.01:units[s]=0.
        assert sum(abs(v)>1e-10 for v in units.values())<=3
        reserve=max(prior,min(cap,deploy/eq))
        passive=max(0.,cap-reserve)
        if key=='JX'and recipe.info['returning']:
            passive=max(min(.025,passive),passive-recipe.info['refund'])
        reserve+=passive
        # Crypto turnover / lots / impact come from the re-sized Z3 engine, no second crypto transfer fee.
        # Scale the remaining core once. Third sleeve cannot recycle the new cut.
        t0=i-int(late)
        desired=par['scale'][t0].copy() if t0>=0 else np.ones(2)
        if par['type']=='reserve':
            # Nominal overlay, no duplicate ownership of collateral.
            free=par['limit']*max(0.,reserve-passive)
            desired[:]=min(1.30,1.+free/max(1e-9,1.-reserve))
        if plan in par['off']:active[:]=1.
        spec=par.get('pace')
        W=abs(common)*(1.-reserve)
        gross=np.array([sum(W[:4]),sum(W[4:])])
        before_cap=np.zeros(2);stored=np.zeros(2);used=np.zeros(2)
        if spec is None:
            active+=np.clip(desired-active,-.10,.05)
            proposed=active.copy()
        else:
            # The user limit is on the sleeve multiplier. A separate test caps
            # additions in account units across both sleeves (no cross-netting).
            aim=desired-1.;cap0=spec['cap'];step0=spec['rise'];old=active-1.
            if spec['reset']:old=granted.copy()
            leader=int(np.argmax(aim)) if max(aim)>1.e-10 else -1
            previous=last_leader;last_leader=leader
            if spec['hold'] or spec['move']:
                # Keep old entitlement until excess inventory has cleared. Never
                # release a weight merely because reduction was requested.
                legs=[slice(0,4),slice(4,7)]
                for j,sl0 in enumerate(legs):
                    same=carry[sl0]*common[sl0]>0.
                    marked=abs(carry[sl0])/eq
                    old_side=(carry[sl0]*prevlegs[sl0]>0.)
                    base=W[sl0]
                    eligible=np.where(same&old_side,np.minimum(marked,base),0.)
                    stored[j]=min(granted[j],prevnom[j]/max(gross[j],1.e-12),
                        granted[j]*sum(eligible)/max(gross[j],1.e-12))
                    # Rate still tied up in outstanding old holdings. Against
                    # zero or opposite exposure count the whole remaining leg.
                    residue=sum(np.maximum(0.,marked-np.where(same,base,0.)))
                    used[j]=min(locked[j],residue/max(gross[j],1.e-12))
            if spec['hold'] and leader>=0:
                loser=1-leader
                aim[loser]=stored[loser]
                aim[leader]=min(aim[leader],max(0.,cap0-max(used[loser],aim[loser])))
                old[loser]=stored[loser]
            if spec['move'] and leader>=0:
                loser=1-leader
                # One ordinary migration lot per decision. A reversal of a
                # transfer must persist for a second close to undo that move.
                if last_move>=0 and leader!=last_move and leader!=previous and old[loser]>1.e-10:
                    aim=old.copy()
                else:
                    aim[loser]=max(0.,old[loser]-step0)
                    aim[leader]=max(0.,cap0-max(used[loser],aim[loser]))
                    if old[loser]>1.e-10:last_move=leader
            if leader<0:last_move=-1
            trial=np.maximum(0.,old+np.clip(aim-old,-.10,step0))
            if spec['move'] or spec['hold']:
                if leader>=0:
                    trial[leader]=min(trial[leader],max(0.,cap0-max(used[1-leader],trial[1-leader])))
                assert sum(trial)<=cap0+1.e-8
            if spec['reset'] or spec['move'] or spec['hold']:trial[gross<1.e-10]=0.
            if spec.get('bounded'):
                # No compounding the embedded base leverage in the overlay.
                gross_cap=spec['cap']*(1.-reserve)*par['shares'][i]
                trial=np.minimum(trial,np.divide(gross_cap,gross,out=np.zeros(2),where=gross>1.e-10))
            before_cap=trial.copy()
            if spec['nominal']>0.:
                nxt=gross*trial
                plus=np.maximum(nxt-prevnom,0.)
                if sum(plus)>spec['nominal']:
                    nxt=np.minimum(nxt,prevnom)+plus*(spec['nominal']/sum(plus))
                    trial=np.divide(nxt,gross,out=np.zeros(2),where=gross>1.e-10)
            active=1.+trial
            proposed=active.copy()
        allowed=np.minimum(1.,proposed)
        bump=np.maximum(0.,proposed-1.)
        before=common.copy()
        capacity=1.
        if np.any(bump>0):
            # Existing exits consume risk until filled. Stress uses the remaining core equity,
            # enlarged shocks, and actual size tiers. No credit for offsetting exposures.
            capacity=0.
            available=eq*(1.-reserve)
            mass=abs(carry)/available
            for v in (1.,.75,.5,.25):
                f=allowed+v*bump
                envelope=np.maximum(mass,abs(common)*np.repeat(f,[4,3]))
                try:pressure=g.stress((envelope*np.sign(-g.SEVERE))[None],1.1*g.SEVERE,available,TABLE)[0]
                except ValueError:continue
                if pressure>.85:continue
                if reserve>1.e-9 and (envelope.sum()*(1.-reserve)+reserve>.90+1.e-9):continue
                capacity=v;break
        actual=allowed+bump*capacity
        fc,fv=actual
        adj=np.maximum(0.,actual-1.)
        if spec is not None:
            if spec['reset']:assert max(adj-granted)<=spec['rise']+1.e-8
            if spec['nominal']>0.:assert sum(np.maximum(0.,adj*gross-prevnom))<=spec['nominal']+1.e-8
        granted=np.where(gross>1.e-10,adj,0.)
        prevnom=granted*gross
        prevlegs=common.copy()
        locked=np.maximum(used,granted)
        # No change to the original daily clocks or direction.
        common[:4]*=fc;common[4:]*=fv
        vdebit=reserve if fv==1. else 1.-(1.-reserve)*fv
        resize=abs(vdebit-debit)*sum(abs(before[4:])) if venue is None else 0.;debit=vdebit
        amount=sum(abs(units[s]-q.get(s,0.))*op[s]for s in universe)
        exposure=sum(abs(units[s])*d.cl[s][i+1]for s in universe)
        pl={s:q.get(s,0.)*(op[s]-cl[s])+units[s]*(d.cl[s][i+1]-op[s])-abs(units[s]-q.get(s,0.))*op[s]*d.fee for s in universe}
        if venue is not None:
            units,pl,amount,exposure,extra=venue(i,eq,universe,cl,op,q,wanted,deploy)
        else:
            extra=dict(confirmed=max(0.,sold*(1-d.fee)-buys*(1+d.fee)))
        # Never use the sale of a rotated asset twice. At the cut reserve even unfilled buys.
        eligible=par['rate']*min(max(0.,prior*eq-deploy),extra['confirmed'])
        if late:eligible=0. # extra daily delay carries release to the ordinary next rebalance
        extra.update(quote=par['quote'],vratio=fv,cratio=fc,preC=active[0],preV=active[1],margin_fraction=capacity,idle=passive,prior=prior,eligible=eligible,requested=0.,settled=0.,stable=stable)

        assert reserve+1.e-10>=max(prior,min(cap,deploy/eq)) and 0<=reserve<1. and sum(abs(v)>1.e-10 for v in units.values())<=3
        duration=(date.fromisoformat(d.ds[i+1])-date.fromisoformat(d.ds[i])).days
        rate=par['fin']
        carry_cost=rate/365.25*((duration-.25)*prior*eq+.25*sum(abs(units[s])*op[s]for s in universe))
        net=sum(pl.values())-eq*resize*d.fee-carry_cost
        extra.update(carry_cost=carry_cost,short_exposure=sum(max(0.,-units[s])*d.cl[s][i+1]for s in universe))
        row=dict(signal=d.ds[i],day=d.ds[i+1],equity=eq,room=ceiling_room,reserve=reserve,actual_usd=exposure,
            turn=amount/eq,resize=resize,third=net,fee=amount*d.fee,pre=before_limit,goal=deploy/eq,champ=symbols[lead]if lead>=0 else '',bound=bound,loss=riskLoss,clipped=clipped,budget=budget,**extra)
        if trace:
            for s in universe:
                row.update({s+'_'+tag:v for tag,v in [('qty',units[s]),('pnl',pl[s]),('w',units[s]*d.cl[s][i+1]/eq),('target',wanted[s]*cl[s]/eq)]})
        assert len(universe)>=6 and 'BRK-B' not in universe
        row.update(ceiling_trade=ceiling_trade,conflict=int(conflict),blocked_sale=int(block))
        if key=='JX':row.update(recipe.info)
        row.update(heldC=stored[0],heldV=stored[1],blockedC=used[0],blockedV=used[1],prelimitC=before_cap[0],prelimitV=before_cap[1])
        row['slots']=sum(abs(u)>1.e-10 for u in units.values())
        step.last=row;rows.append(row)
        # Realized third-sleeve profit only, deductions charged when incurred.
        bank-=amount*d.fee+carry_cost+eq*resize*d.fee
        for s in symbols:
            a0=q.get(s,0.);b0=units[s];px=op[s];priorcost=basis.get(s,px)
            if b0<a0:bank+=(a0-b0)*(px-priorcost)
            if b0>a0:basis[s]=(a0*priorcost+(b0-a0)*px)/b0
            if b0<=0.:basis.pop(s,None)
        q={s:units[s]for s in symbols}
        return eq*reserve,net,exposure
    return step,out




