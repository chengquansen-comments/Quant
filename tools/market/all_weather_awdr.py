"""AW-DR DR-0/DR-1: fixed equity funding and a history-only annual selector."""
import argparse
from dataclasses import replace
import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market import all_weather_awx1 as x1, all_weather_awx2 as x2
from tools.market.all_weather_stage1r import csv,js,sha,years
from tools.market.all_weather_v21 import metrics,pipe_a
from tools.market.all_weather_v30.core import erc


ROOT=x2.ROOT
REPORT=ROOT/'reports/research/all-weather-drawdown-constrained-return/dr0-dr1'
X1=x2.X1
X2=x2.OUT
X2_PIN='441161e9c7c8375a2c3b620117e539532224a9cb'
X1_PIN=x2.PIN
RR_PIN='17e4cc2c795a2ba4b32fbf37da75d3cd4456408c'
RR2_PIN='7f9a47aaeff63dab9cd4a277afce4e7585884bd8'
MA_PIN='cdc8b727bfd2138369f0cd7a54fd7504e3acba8e'
VERSION='AW-DR@1.0.0'
BASELINE=x2.BASELINE
ASSETS=x1.ASSETS
EQ=x1.EQ
GROUPS=x1.GROUPS
COSTS=x1.COSTS
MODES=x1.MODES
DD=.157748
CALMAR=.7207
ROUTE_CAPS=np.array([.65,.65,.30,.30])
PRIMARY=('CAP55','RB55','CORE25')
CAPITALS=(50,55,60,65)
BUDGETS=(40,50,55,60)
CORE=(20,25,30)
FIXED=tuple([*(f'CAP{x}' for x in CAPITALS),*(f'RB{x}' for x in BUDGETS),*(f'CORE{x}' for x in CORE)])
WF='WF-PRIMARY'
MATCH=('CAPITAL','BETA','VOL','EULER')
NEIGHBORS={'CAP55':('CAP50','CAP60'),'RB55':('RB50','RB60'),'CORE25':('CORE20','CORE30')}
REUSED=('A0','A2','A4','A6','SPY','QQQ','SPY10','QQQ10','SPY40','BAL50')
SIMPLE=('SPY-C55','SPY-B55','EQ-C55','EQ-B55','TREND55','VOLA8')
X2_INPUTS=('manifest.sha256.json','feasibility_verdict.json','executable_frontier.csv','oracle_frontier.csv')
IDS={k:f'aw-dr-{k.lower()}@1.0.0' for k in (*FIXED,*SIMPLE,WF,
       *(f'M-{k}-{label}' for k in PRIMARY for label in MATCH))}


def freeze(out):
    spec=dict(version=VERSION,initial='DR-0 & DR-1',baseline=BASELINE,history=['2008-06-02','2026-11-30'],dates=4654,warmup=254,
      prior_data=X1_PIN,prior_x2=X2_PIN,asset_slots=ASSETS,decisions=IDS,main_cost=10,costs=COSTS,modes=MODES,
      official_gate=dict(min_CAGR='SPY own 10bp frozen net CAGR',max_MDD=DD,min_calmar=CALMAR),max_ES_deterioration_relative=.05,
      structure='Cash long-only. Test stock target caps to 65% as a separately identified change from X2 50%. Original bond cap 65%, GLD and DBC caps 30% for target construction. Actual drift is disclosed and new rules with inherited month-mid breach are marked.',
      capital='50/55/60/65% fixed stock capital. SPY/QQQ equal. Preserve contemporaneously known A0 proportions of the four defensive risky sleeves and allocate 5% BIL before the original 20/120 DBC guard.',
      risk='40/50/55/60% fixed stock variance budget in the A2-style shadow SPY/QQQ 50/50 group, other budgets proportional to A0. Inherited 210-day sample shrink 25%, 43.75% momentum, up to 5pp TLT→GLD, RV10 and DBC. Expanded 65% research cap explicit.',
      core_satellite='20/25/30% fixed equal-stock core, residual funded by the original A2 equal-equity all-weather target as satellite. Trade total net target once.',
      references='Retain X1 and X2 as read-only historic evidence. Same 55% SPY-only and split equity with BIL / IEF. TREND55 monthly SPY close above trailing200 or hold BIL. VOLA8 monthly min(55%, .08 / annual252 SPY risk), no leverage.',
      comparison='For each of CAP55/RB55/CORE25, hold fixed 50/50 stock split and fixed defensive composition from average actual positions. Separately match actual average capital, full-period SPY beta, realized volatility and average covariance-implied equity Euler risk. One frozen 1001-point exposure-only grid and one executed order path for each. Never fit returns. Report actual residual. Static historically matched controls are diagnostics outside candidate/WF selection.',
      walkforward='Use one predeclared selector over A0 and three primary books only. Require 1260 consecutive past date returns. At year-end, choose highest historical CAGR among paths with MDD <=15.7748%, exact feasible path history through decision close and stable ID tie. New choice applies to the scheduled next open. Freeze year choices from 10bp training simulations and replay one genuine portfolio at all costs/delays.',
      failure_tests='For a historical stage candidate require positive full and at20bp increment, at least two positive historical folds, both additional opening delay paths positive, positive influence after removing maximal year and frozen pressure episode, ES95 <= 105% of A0, compatible nearest neighbors, max MDD cap. The neighbor gate allows the other neighbor to be below A0 by no more than 0.15pp CAGR, at least one must preserve positive return. Paired family-adjusted lower bound positive for stage promotion. No optimization.',
      inference=dict(seed=20261211,bootstrap=[21,63,126],draws=2000,primary_family=[*PRIMARY,WF]),
      held_caps='Monthly target is constrained. Check all executed target packets and actual daily marks independently. Inherited month-mid DBC only events retain earlier stock holdings; a resulting 65% executed target breach disqualifies DR-1 admission. Daily drift vs target cap is reported separately.',
      future_stages=['DR-2','DR-3','DR-4','DR-5'],future_execution=False,no_production_change=True,no_leverage=True,
      history_status='所有历史均已见，Walk-forward只指决策时点验证。')
    p=out/'protocol.json'
    canon=json.loads(json.dumps(spec))
    if p.is_file():assert json.loads(p.read_text('utf8'))==canon,'frozen protocol changed'
    else:js(p,spec)
    return spec


def full(w):
    return np.r_[w,1.-w.sum()]


def cap(weights,groups):
    group=np.bincount(groups,weights=weights,minlength=4)
    taken=np.zeros(4)
    left=np.ones(4,dtype=bool)
    while left.any():
        possible=group[left]*(1.-taken.sum())/group[left].sum()
        clipped=np.flatnonzero(left)[possible>ROUTE_CAPS[left]]
        if not len(clipped):
            taken[left]=possible
            break
        taken[clipped]=ROUTE_CAPS[clipped]
        left[clipped]=False
    return weights*(taken/group)[groups]


def core_risk(m,guard,n):
    result={}
    d=x1.CORE.copy()
    d[1:]*=(1.-n)/.75
    d[0]=n
    grp=np.array([0,1,1,2,3])
    obs=x1.s.rv.observations(m,126)
    for t in m.month_ends:
        estimate=pipe_a.estimate(m.returns,t)
        w=cap(erc(estimate,d),grp)
        w=cap(w*(1.+.4375*np.sign(m.log_index[t-21]-m.log_index[t-210])),grp)
        delta=min(.05,w[1],max(0.,.30-w[3]))
        w[1]-=delta
        w[3]+=delta
        selected=x1.s.rv.candidates(obs[t],'relative_high_vol')
        selected[4]&=not guard[t]
        funding=w[~selected].sum()
        if selected.any() and funding>0.:
            add=selected*np.minimum(.10,funding)/selected.sum()
            for group in np.unique(grp[selected]):
                use=grp==group
                add[use]*=min(1.,max(0.,ROUTE_CAPS[group]-w[use].sum())/add[use].sum())
            w[~selected]*=1.-add.sum()/funding
            w+=add
        result[t]=x1.expand(w,np.array([.5,.5]))
    return result


def make_books(m,base,guard):
    archive,_,_=x1.construct(m,base.targets,guard)
    books={k:archive[k] for k in REUSED}
    labels={k:'ARCHIVE_REPLAY' for k in REUSED}
    for weight in CAPITALS:
        stock=weight/100.
        b={}
        for t,w in archive['A0'].items():
            defense=w[1:5]
            target=np.r_[stock*.5,defense/defense.sum()*(1.-.05-stock),stock*.5]
            assert (np.bincount(GROUPS,weights=target,minlength=4)<=ROUTE_CAPS+1e-10).all()
            b[t]=target
        books[f'CAP{weight}']=b
        labels[f'CAP{weight}']='CAPITAL'
    prop,_,_=x1.inner_mix(m)
    equity_sleeve=x1.sleeve_market(m,prop)
    for budget in BUDGETS:
        books[f'RB{budget}']=core_risk(equity_sleeve,guard,budget/100.)
        labels[f'RB{budget}']='RISK_BUDGET'
    equity=np.array([.5,0.,0.,0.,0.,.5])
    for core in CORE:
        f=core/100.
        books[f'CORE{core}']={t:w*(1.-f)+f*equity for t,w in archive['A2'].items()}
        labels[f'CORE{core}']='CORE_SATELLITE'
    p=pd.Series(m.closes[:,0])
    trend=p.gt(p.rolling(200).mean()).to_numpy()
    vol=pd.Series(m.returns[:,0]).rolling(252).std().to_numpy()*np.sqrt(252.)
    controls={k:{} for k in SIMPLE}
    for t in m.month_ends:
        size=min(.55,.08/vol[t]) if np.isfinite(vol[t]) and vol[t]>0. else .55
        controls['TREND55'][t]=np.array([.55*trend[t],0.,0.,0.,0.,0.])
        controls['VOLA8'][t]=np.array([size,0.,0.,0.,0.,0.])
        for label,f in [('SPY',np.r_[1.,0.,0.,0.,0.,0.]),('EQ',equity)]:
            controls[f'{label}-C55'][t]=.55*f
            controls[f'{label}-B55'][t]=.55*f+.45*np.array([0.,0.,1.,0.,0.,0.])
    books.update(controls)
    labels.update({k:'SIMPLE_BENCHMARK' for k in SIMPLE})
    g={k:guard if k in (*REUSED,*FIXED) else np.zeros_like(guard) for k in books}
    for k in FIXED:
        for t,w in books[k].items():
            assert np.all(w>=0.) and w.sum()<=1.+1e-10
            assert np.all(np.bincount(GROUPS,weights=w,minlength=4)<=ROUTE_CAPS+1e-10),(k,t)
    return books,g,labels


def yearbook(out,m,books,paths):
    series={k:metrics.returns(paths[k,10,'regular'][0]) for k in ('A0',*PRIMARY)}
    chosen={}
    yearly={}
    rr=m.cash_returns[m.start:]
    for t in m.month_ends:
        year=m.dates[min(t+1,len(m.dates)-1)][:4]
        known=min(t-m.start+1,len(rr))
        if year not in yearly:
            train={}
            if known>=1260:
                yy=years(pd.Series(m.dates[m.start:t+1]))
                train={k:metrics.risk_metrics(v[:known],rr[:known],yy) for k,v in series.items()}
            good=[k for k,s in train.items() if s['max_drawdown']<=DD]
            pick=max(good,key=lambda k:train[k]['cagr']) if good else 'A0'
            yearly[year]=dict(year=int(year),family='A0+'+'+'.join(PRIMARY),signal=m.dates[t],known_sessions=known,
                 training_end=m.dates[t] if known else '',selected=pick,eligible_candidates='|'.join(good),
                 selected_historical_CAGR=train[pick]['cagr'] if pick in train else np.nan,
                 selected_historical_MDD=train[pick]['max_drawdown'] if pick in train else np.nan)
        chosen[t]=books[yearly[year]['selected']][t]
    if out is not None:
        csv(out/'walk_forward_selection.csv',list(yearly.values()))
    return chosen


def vectors_for_matches(m,paths,covs):
    risky=m.returns[m.start:]
    rr=m.cash_returns[m.start:]
    assets=np.c_[risky,rr]
    market=assets[:,0]-rr
    output={}
    specs=[]
    g=np.r_[GROUPS,4]
    for name in PRIMARY:
        f=paths[name,10,'regular'][0]
        w=f[['w_'+k for k in ASSETS]].to_numpy()
        quote=w.mean(axis=0)
        dist=quote.copy()
        dist[EQ]=0.
        dist/=dist.sum()
        low=max(0.,max(1.-ROUTE_CAPS[k]/dist[g==k].sum() for k in (1,2,3)))
        grid=np.linspace(low,.65,1001)
        eq=np.zeros(7)
        eq[EQ]=.5
        params=dist[None,:]+grid[:,None]*(eq-dist)
        covariance=np.cov(assets,rowvar=False)
        series=metrics.returns(f)
        actual_rc=(w*np.einsum('nij,nj->ni',covs,w))
        n=actual_rc.sum(axis=1)
        variance=np.einsum('ki,ij,kj->k',params,covariance,params)
        capital=w[:,EQ].sum(axis=1).mean()
        beta=np.cov(series-rr,market,ddof=1)[0,1]/np.var(market,ddof=1)
        beta_model=np.cov(np.c_[assets-rr[:,None],market],rowvar=False,ddof=1)[-1,:7]@params.T/np.var(market,ddof=1)
        vol=series.std(ddof=1)*np.sqrt(252.)
        model_rc=[]
        for a in np.array_split(params,12):
            p=np.einsum('nij,kj->nki',covs,a)*a[None,:,:]
            model_rc.extend(np.mean(p[:,:,EQ].sum(axis=2)/p.sum(axis=2),axis=0))
        for mode,goal,measure in [('CAPITAL',capital,grid),('BETA',beta,beta_model),('VOL',vol,np.sqrt(variance)*np.sqrt(252.)),
                                  ('EULER',float(np.mean(actual_rc[:,EQ].sum(axis=1)/n)),np.array(model_rc))]:
            idx=int(np.argmin(np.abs(measure-goal)))
            k=f'M-{name}-{mode}'
            output[k]={t:params[idx,:6].copy() for t in m.month_ends}
            specs.append(dict(route=k,matched_to=name,metric=mode,goal=goal,static_stock=grid[idx],
                 design_mark=measure[idx],design_residual=measure[idx]-goal))
    return output,specs


def ledger_one(name,book,guard,m,b,bank):
    f,o,packets,e=x1.replay(m,name,book,guard,b)
    bank[name,b,'regular']=(f,o,e)
    for mode in MODES[1:]:
        f,o,_,e=x1.replay(m,name,book,guard,b,mode,packets=packets)
        bank[name,b,mode]=(f,o,e)


def book_paths(out,m,base,guard):
    books,flags,labels=make_books(m,base,guard)
    bank={}
    for k,book in books.items():
        for b in COSTS:
            ledger_one(k,book,flags[k],m,b,bank)
    fields=('cagr','max_drawdown','volatility','calmar','sharpe','daily_es95','sortino')
    source=pd.read_csv(X1/'full_comparison.csv').query('tier=="Raw" and scope=="original" and window=="全期"').set_index(['route','bps','mode'])
    copied=pd.read_csv(X1/'daily_ledger_10bp.csv.gz').query('tier=="Raw" and mode=="regular" and route in @REUSED')
    audits=[]
    for k in REUSED:
        for b in COSTS:
            for mode in MODES:
                f=bank[k,b,mode][0]
                r=metrics.returns(f)
                q=metrics.risk_metrics(r,m.cash_returns[m.start:],years(f.date))
                np.testing.assert_allclose([q[n] for n in fields],source.loc[(k,b,mode),list(fields)].astype(float),rtol=0.,atol=3e-11)
                err=None
                if b==10 and mode=='regular':
                    ar=copied[copied.route.eq(k)].reset_index(drop=True)
                    assert f.date.equals(ar.date)
                    np.testing.assert_allclose(f.nav,ar.nav,rtol=0.,atol=2e-7)
                    err=float(np.max(np.abs(f.nav-ar.nav)))
                audits.append(dict(route=k,bps=b,mode=mode,daily_nav_max_usd=err,validated=True))
    js(out/'baseline_reproduction.json',dict(status='PASS',source=X1_PIN,baseline=BASELINE,sessions=4654,ticks=223,
                                             cases_checked=len(audits),archive_reference_checks=audits))
    print('DR-0 fixed X1 comparisons reproduced',len(audits),flush=True)
    books[WF]=yearbook(out,m,books,bank)
    flags[WF]=guard
    labels[WF]='WALK_FORWARD'
    for b in COSTS:
        ledger_one(WF,books[WF],guard,m,b,bank)
    cov=np.stack([pipe_a.estimate(np.c_[m.returns,m.cash_returns],t) for t in range(m.start,len(m.dates))])
    shadow,recipes=vectors_for_matches(m,bank,cov)
    for k,bk in shadow.items():
        books[k]=bk
        flags[k]=np.zeros_like(guard)
        labels[k]='HISTORICALLY_MATCHED_STATIC'
        for b in COSTS:
            ledger_one(k,bk,flags[k],m,b,bank)
    return bank,books,flags,labels,recipes,cov


def check_prefix(out,m,base,guard,bank):
    rows=[]
    for day in ('2009-03-12','2018-02-06','2022-06-14','2025-04-09'):
        end=m.dates.index(day)+1
        fs=('dates','opens','closes','log_index','returns','bill_open','bill_close','cash_returns','elapsed')
        sub=replace(m,**{k:getattr(m,k)[:end] for k in fs},month_ends=tuple(i for i in m.month_ends if i<end))
        b,g,_=make_books(sub,base,guard[:end])
        local={}
        for k in ('A0',*PRIMARY):
            a,e,pack,r=x1.replay(sub,k,b[k],g[k],10)
            local[k,10,'regular']=(a,e,r)
        concat=yearbook(None,sub,b,local)
        b[WF]=concat
        g[WF]=guard[:end]
        for k in PRIMARY+(WF,):
            a,_,_,_=x1.replay(sub,k,b[k],g[k],10)
            ref=bank[k,10,'regular'][0]
            err=float(np.max(abs(a.nav.to_numpy()-ref.nav.iloc[:len(a)].to_numpy())))
            assert err<2e-7,(k,day,err)
            rows.append(dict(route=k,through=day,sessions=len(a),maximum_nav_error_usd=err))
    csv(out/'prefix_checks.csv',rows)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out',type=Path,default=REPORT)
    ap.add_argument('--freeze-only',action='store_true')
    args=ap.parse_args()
    out=args.out.resolve()
    out.mkdir(exist_ok=True,parents=True)
    spec=freeze(out)
    if args.freeze_only:return
    frozen=json.loads((X2/'manifest.sha256.json').read_text('utf8'))
    for n in X2_INPUTS[1:]:assert sha(X2/n)==frozen['files'][n],n
    m,base,guard=x2.load_frozen()
    paths,books,flags,labels,recipes,cov=book_paths(out,m,base,guard)
    check_prefix(out,m,base,guard,paths)
    from tools.market import all_weather_awdr_analysis as analysis
    analysis.run(out,m,paths,labels,recipes,cov,spec)

if __name__=='__main__':main()
