"""SV31 research-only capital and settlement layer. No I/O, private context or new indicators."""
from math import fsum, isclose, isfinite

def gear(cut, reversal, bull, risk, long_ok, short_ok, gross):
    if cut:
        return .75
    if not bull or risk:
        return 1.
    if reversal:
        return 2.
    return 1.25 if long_ok and short_ok and gross>=.90 else 1.

def targets(bundle, market, short, long, shorts, longs, overlays):
    cut,low=overlays
    result={}
    for d in bundle['sample']:
        states=[short['native_status'][g][d] for g in shorts]
        danger=any(s['weather'] or s['trend'] or s['ml'] or
                   (s['pending'] and s['pending']['quantity']<0) for s in states)
        active=all(long['new_long'][g]['ledger'][d]['state'] in ('NORMAL','ATTACK') for g in longs)
        result[d]=gear(d in cut,d in low,bundle['signals'][d]['SOXX']['bull'],danger,
                       active,all(s['close_new_allowed'] for s in states),market[d]['gross_close']/market[d]['nav'])
    return result

def settle(days, sleeves, positions, shorts, status, orders, fees, fixed, marks, rule):
    """One live balance per distinct path. The policy supplies the allocator, band and quote packer."""
    ns=len(shorts)
    nl=len(sleeves)-ns
    assert ns in (1,2) and nl in (1,2)
    weights=(.60/ns,)*ns+(.40/nl,)*nl
    assert isclose(fsum(weights),1.)
    units=list(weights)
    reserves=[0.]*len(weights)
    pending=None
    book=[];transfers=[];trace={}
    pre={o['date']for o in orders if any(q['phase']=='pre'for q in o['fills'])}
    opened={(o['date'],o['gauge']) for o in orders if o['leg']=='short'and o['at_open']and o['filled_quantity']<0}
    for d in days:
        rows=[s[d]for s in sleeves]
        prior=tuple(units)
        opening=[row['before_open'] for row in rows]
        def amount(prices):
            return fsum(u*p+c for u,p,c in zip(units,prices,reserves,strict=True))
        before=amount(opening)
        if pending:
            signal,proposed,cash,deploy,prev_pos=pending
            req=rule.package(units,proposed,prev_pos,fixed,signal,d)
            fills=not deploy or all(not needed or (d,g) in opened for g,needed in zip(shorts,deploy,strict=True))
            fills=d not in pre and fills and all(item[-1] for item in req)
            cost=0.
            if fills:
                cost=sum(abs(q)*px*max(fees)for _,q,_,px,_ in req)
                improvement=sum(q*(marks[a][d]['open']-px) for a,q,_,px,_ in req)-cost
                residue=before+improvement-fsum(u*p+c for u,p,c in zip(proposed,opening,cash,strict=True))
                fills=residue>=-1.e-12
                if fills:
                    units=proposed
                    reserves=[c+max(0.,residue)*w for c,w in zip(cash,weights,strict=True)]
                    assert isclose(amount(opening),before+improvement,rel_tol=1.e-10,abs_tol=1.e-12)
            transfers.append(dict(date=d,signal_date=signal,filled=fills,fee=cost if fills else 0.,
                       requests=req,kind='reserve_deploy' if deploy else 'rebalance'))
        trace[d]=dict(before_open=before,prior_units=prior,after_group=amount(opening),units=tuple(units),reserves=tuple(reserves))
        values=[u*r['nav']+c for u,r,c in zip(units,rows,reserves,strict=True)]
        nav=fsum(values)
        floor=min(nav,before,amount([r['low_nav'] for r in rows]))
        assert isfinite(nav) and floor>0. and min(reserves)>=-1e-12
        book.append(dict(date=d,nav=nav,intraday_lower_bound=floor,sleeve_nav=values,reserve=fsum(reserves)))
        pending=None
        if d==days[-1]:break
        end=[r['nav'] for r in rows]
        prev=[p[d]for p in positions]
        nominal=[abs(q)*p for _,q,p in prev]
        flags=[status[g][d]for g in shorts]
        # Rebalancing takes precedence. Deploying unused reserves is considered only in-band.
        if abs(fsum(values[:ns])/nav-.60)>rule.champion.PARAMETERS['rebalance_band']+1.e-12:
            blocked=[not r['close_new_allowed']for r in flags]+[False]*nl
            target,cash,_=rule.champion.v2.engine.allocate(units,reserves,end,nominal,weights,blocked,fees)
            pending=(d,target,cash,None,prev)
        else:
            target,cash=units[:],reserves[:]
            for i,r in enumerate(flags):
                if r['pending'] and r['pending']['quantity']>0 and cash[i]>0:
                    target[i]+=cash[i]/(1+fees[i]*nominal[i]/end[i])/end[i]
                    cash[i]=0.
            if target!=units:
                pending=(d,target,cash,[target[i]>units[i] for i in range(ns)],prev)
    return dict(ledger=book,transfers=transfers),trace

