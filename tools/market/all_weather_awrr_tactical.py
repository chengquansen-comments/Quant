"""LOOP-005: paired seven-asset tactical ablations on the RR-2C funding schedule."""
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market import all_weather_awdr as dr, all_weather_leg_protection as protection
from tools.market import all_weather_awrr_skip_support as frozen
from tools.market.all_weather_rr2c import save
from tools.market.all_weather_stage1r import js, sha
from tools.market.all_weather_v21 import pipe_a


OUT = frozen.OUT.parent / '005'
PLAN = 'b6ddd05b2bc57e96bf10c8fda4762cfb7f1b06a9'
PLAN_HASH = '0e87c5825247ca52502c6c1c2b80c767b7d36b87ff01c4b0f17e6f62f738dfad'
BITS = {'M':8, 'G':4, 'R':2, 'D':1}
PRIMARY = (15, 7, 11, 13, 14)
COSTS = ((10,'regular'), (20,'regular'), (5,'regular'), (10,dr.MODES[1]), (10,dr.MODES[2]))
GROUP = np.array([0,1,1,2,3])
TOL = 2e-9
NAMES = {i:f'RR005-{i:04b}@1.0.0' for i in range(16)}
ASSETS = list(dr.ASSETS)


def inputs():
    assert sha(OUT.parent/'005_plan.md') == PLAN_HASH
    versions = pd.read_csv(OUT/'versions.csv')
    for i,row in enumerate(versions.itertuples()):
        assert row.version == NAMES[i] and bool(row.additional_diagnostics)==(i in PRIMARY)
        assert all(getattr(row,key)==bool(i & bit) for key,bit in BITS.items())
    assert len(versions)==16
    hashes = {}
    def read(name):
        path=frozen.verified(name)
        hashes[name]=sha(path)
        return pd.read_csv(path,float_precision='round_trip')
    paths={}
    for key,folder in [('B','fixed-scale/paths/S95-RB40'),('RB40','paths/RB40')]:
        paths[key] = (read(folder+'-targets.csv').set_index('date'),read(folder+'.csv.gz'),read(folder+'-orders.csv.gz'))
    scale=read('fixed-scale/scale_audit.csv').query('route=="S95-RB40" and tradable').set_index('date')
    reference=read('comparison.csv').query('window=="全期" and route in ["A0","SPY"]').set_index(['route','bps','mode'])
    m,_,guard=dr.x2.load_frozen()
    marks=tuple(t for t in m.month_ends if t+1<len(m.dates))
    assert len(marks)==222 and len(m.dates)-m.start==4654
    assert list(scale.index)==[m.dates[t] for t in marks]
    assert scale.disposition.value_counts().to_dict()=={'SCALED':188,'FALLBACK_ORIGINAL':34}
    np.testing.assert_allclose(scale.actual_pre_guard_capital,np.where(scale.disposition.eq('SCALED'),.95,1.),atol=1e-12,rtol=0)
    assert (m.dates[m.start],m.dates[-1])==('2008-06-02','2026-11-30')
    js(OUT/'inputs.json',dict(plan=PLAN,plan_sha256=PLAN_HASH,version_sha256=sha(OUT/'versions.csv'),
        source_commit=frozen.FROZEN,manifest_sha256=frozen.MANIFEST_SHA,files=hashes,
        scaled_months=188,original_months=34,assets=ASSETS,sessions=4654,market='AW-X load_frozen with archived source and data checksums'))
    return replace(m,month_ends=marks),guard,paths,scale,reference


def target(strategic,trend,rv,guarded,mask):
    """Original order of operations. Recompute financing after each upstream change."""
    coefficient=.4375 if mask & BITS['M'] else 0.
    w=dr.cap(strategic*(1.+coefficient*trend),GROUP)
    shift=min(.05,w[1],max(0.,.30-w[3])) if mask & BITS['G'] else 0.
    w[1]-=shift
    w[3]+=shift
    eligible=rv.copy()
    eligible[4] &= not guarded
    add=np.zeros(5)
    funding=w[~eligible].sum()
    if mask & BITS['R'] and eligible.any() and funding>0:
        add=eligible*min(.10,funding)/eligible.sum()
        for group in np.unique(GROUP[eligible]):
            use=GROUP==group
            add[use]*=min(1.,max(0.,dr.ROUTE_CAPS[group]-w[use].sum())/add[use].sum())
        w[~eligible]*=1.-add.sum()/funding
        w+=add
    return dr.x1.expand(w,[.5,.5]),shift,add.sum()


def post_guard(pre,active):
    weights=pre.copy()
    if active:
        weights[4]*=.5
    return frozen.full(weights)


def risk(w,cov):
    parts=w*(cov@w)
    return float(np.sqrt(parts.sum())),float(parts[dr.EQ].sum()/parts[:-1].sum())


def construct(m,guard,paths,scale):
    sleeve=dr.x1.sleeve_market(m,dr.x1.inner_mix(m)[0])
    obs=dr.x1.s.rv.observations(sleeve,126)
    underlying=dr.core_risk(sleeve,guard,.40)
    data=np.c_[m.returns,m.cash_returns]
    guards={i:np.zeros(len(m.dates),dtype=bool) for i in NAMES}
    books={i:{} for i in NAMES}
    records=[]
    for index,t in enumerate(m.month_ends):
        end=m.month_ends[index+1] if index+1<len(m.month_ends) else len(m.dates)
        day=m.dates[t]
        covariance=pipe_a.estimate(data,t)*252.
        strategic=dr.cap(dr.erc(pipe_a.estimate(sleeve.returns,t),[.40,.12,.08,.20,.20]),GROUP)
        trend=np.sign(sleeve.log_index[t-21]-sleeve.log_index[t-210])
        rv=dr.x1.s.rv.candidates(obs[t],'relative_high_vol')
        schedule=scale.loc[day]
        amount=float(schedule.actual_pre_guard_capital)
        raw=underlying[t]
        unscaled=post_guard(raw,guard[t])
        b_pre=raw*amount
        b=post_guard(b_pre,guard[t])
        limit=max(.55,risk(unscaled,covariance)[1])
        ceiling=risk(b,covariance)[0]
        requested=risk(post_guard(raw*.95,guard[t]),covariance)[1]
        assert bool(requested>limit+TOL)==(schedule.disposition=='FALLBACK_ORIGINAL')
        for code,weights in [('RB40',unscaled),('B',b)]:
            row=paths[code][0].loc[day]
            np.testing.assert_allclose(weights,[row.Equity/2,row.TLT,row.IEF,row.GLD,row.DBC,row.Equity/2,row.BIL],atol=2e-12,rtol=0)
            np.testing.assert_allclose(risk(weights,covariance),[row.risk,row.computed_equity_share],atol=2e-12,rtol=0)
        for mask in NAMES:
            active=bool(mask&1 and guard[t])
            proposal,gold,rv_used=target(strategic,trend,rv,active,mask)
            if mask==15:
                np.testing.assert_allclose(proposal,raw,atol=1e-12,rtol=0)
            proposal*=amount
            assert abs(proposal.sum()-amount)<1e-12
            wanted=post_guard(proposal,active)
            vol,stock=risk(wanted,covariance)
            cap=np.bincount(dr.GROUPS,weights=proposal)
            violations=[]
            if proposal.min() < -TOL or proposal.sum()>1+TOL or np.any(cap>dr.ROUTE_CAPS+TOL):
                violations.append('CAPITAL')
            if stock>limit+TOL:violations.append('EQUITY')
            if vol>ceiling+TOL:violations.append('VOL')
            fallback=bool(violations)
            assert mask!=15 or not fallback
            effective=15 if fallback else mask
            final=b if fallback else wanted
            chosen=b_pre if fallback else proposal
            assert chosen.min()>=0 and chosen.sum()<=1.+1e-10
            assert np.all(np.bincount(dr.GROUPS,weights=chosen)<=dr.ROUTE_CAPS+TOL)
            post_vol,post_stock=risk(final,covariance)
            assert post_vol<=ceiling+TOL and post_stock<=limit+TOL
            books[mask][t]=chosen.copy()
            if effective&1:guards[mask][t:end]=guard[t:end]
            records.append(dict(version=NAMES[mask],date=day,open_date=m.dates[t+1],mask=mask,effective_mask=effective,
                capital=amount,source_scale=schedule.disposition,original_guard=guard[t],active_D=bool(effective&1),
                fallback=fallback,reason='+'.join(violations) or 'OK',requested_stock=stock,requested_vol=vol,
                realized_target_stock=post_stock,realized_target_vol=post_vol,equity_cap=limit,vol_cap=ceiling,
                G_proposed=gold*amount,R_proposed=rv_used*amount,
                **{prefix+'_'+a:v for prefix,values in [('pre_guard',frozen.full(proposal)),('proposed',wanted),
                    ('effective_pre',frozen.full(chosen)),('final',final)] for a,v in zip(ASSETS,values,strict=True)}))
    return underlying,books,guards,pd.DataFrame(records)


def check_prefix(m,guard,paths,scale,books,guards):
    checks=[]
    for day in ('2009-03-12','2015-08-25','2020-03-23','2022-10-20','2025-04-09'):
        n=m.dates.index(day)+1
        sliced={k:getattr(m,k)[:n] for k in ('dates','opens','closes','log_index','returns','cash_returns','bill_open','bill_close')}
        sub=replace(m,month_ends=tuple(t for t in m.month_ends if t<n-1),**sliced)
        state=protection.indicator_states(sub.log_index)['MA'][:,4]
        np.testing.assert_array_equal(state,guard[:n])
        _,trial,signals,_=construct(sub,state,paths,scale.loc[:day])
        for i in NAMES:
            for t,w in trial[i].items():
                np.testing.assert_allclose(w,books[i][t],atol=1e-12,rtol=0)
            np.testing.assert_array_equal(signals[i][m.start-1:n-1],guards[i][m.start-1:n-1])
        checks.append(dict(through=day,months=len(sub.month_ends),versions=16,matched=True))
    save(OUT/'prefix_checks.csv',pd.DataFrame(checks))


def reconcile(name,fee,mode,frame,orders,paths):
    _,ledger,archive=paths[name]
    ref=ledger[(ledger.bps==fee)&(ledger['mode']==mode)]
    old=archive[(archive.bps==fee)&(archive['mode']==mode)]
    assert list(frame.date)==list(ref.date)
    assert list(orders.signal_date)==list(old.signal_date) and list(orders.execution_date)==list(old.execution_date)
    diff={}
    for label,actual,expected,cols,tolerance in [
        ('nav_cash_fees',frame,ref,['nav','cash','cost'],2e-7),
        ('holdings',frame,ref,['w_'+a for a in ASSETS],1e-11),
        ('amounts',orders,old,['fee','notional'],1e-6),
        ('orders',orders,old,[c for c in orders if c.startswith(('target_','planned_shares_','shares_delta_'))],1e-8)]:
        error=float(np.max(abs(actual[cols].to_numpy()-expected[cols].to_numpy())))
        assert error<tolerance,(name,fee,mode,label,error)
        diff[label]=error
    return dict(route=name,bps=fee,mode=mode,orders_count=len(orders),**diff)


def execute(m,guard,paths,original,books,signals):
    bank={}
    audit=[]
    checks=[]
    for code in ['RB40',15,*range(15)]:
        key='RB40' if code=='RB40' else NAMES[code]
        book=original if code=='RB40' else books[code]
        flags=guard if code=='RB40' else signals[code]
        packets=None
        for fee,mode in COSTS:
            if code!='RB40' and code not in PRIMARY and (fee,mode) not in COSTS[:2]:
                continue
            f,o,p,error=dr.x1.replay(m,key,book,flags,fee,mode,packets=packets)
            if fee==10 and mode=='regular':
                packets=p
            if code in ('RB40',15):
                checks.append(reconcile('RB40' if code=='RB40' else 'B',fee,mode,f,o,paths))
            if code=='RB40':
                continue
            assert error<1e-7 and f.cash.min()>=0.
            np.testing.assert_allclose(o.notional*fee/10000.,o.fee,rtol=0,atol=1e-8)
            audit.append(dict(version=key,bps=fee,mode=mode,sessions=len(f),trades=len(o),max_error=error,
                              min_cash=f.cash.min(),fee_diff=f.cost.sum()-o.fee.sum()))
            bank[code,fee,mode]=f,o
    assert len(bank)==47 and len(checks)==10
    save(OUT/'baseline_checks.csv',pd.DataFrame(checks))
    save(OUT/'ledger_checks.csv',pd.DataFrame(audit))
    save(OUT/'daily.csv.gz',pd.concat([f.assign(version=NAMES[i],bps=b,mode=mode)
         for (i,b,mode),(f,_) in bank.items()],ignore_index=True))
    save(OUT/'orders.csv.gz',pd.concat([o.assign(version=NAMES[i],bps=b,mode=mode)
         for (i,b,mode),(_,o) in bank.items()],ignore_index=True))
    return bank


def main():
    m,guard,paths,scale,reference=inputs()
    original,books,signals,monthly=construct(m,guard,paths,scale)
    check_prefix(m,guard,paths,scale,books,signals)
    save(OUT/'monthly.csv',monthly)
    bank=execute(m,guard,paths,original,books,signals)
    from tools.market.all_weather_awrr_tactical_results import analyze
    analyze(m,guard,bank,monthly,reference)


if __name__=='__main__':
    main()
