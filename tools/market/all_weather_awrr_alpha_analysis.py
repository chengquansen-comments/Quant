"""016–021: paired account comparisons, active-risk attribution and finite family tests."""
from dataclasses import replace
import json

import numpy as np
import pandas as pd

from tools.market.all_weather_awrr_alpha import (
    OUT, PREV, ROOT, FULL, SYMBOLS, FACTORS, STOCK, GROUPS, IDX, SLOTS, SCENARIOS, MODES,
    base, build, replay, save, sha, js, engine, metrics,
)
from tools.market.all_weather_awrr_batch_analysis import decomposition
from tools.market.all_weather_dest1_analysis import STRESS, slices
from tools.market.all_weather_stage1r import years
from tools.market.all_weather_v21 import pipe_a


PRIMARY=[('FACTOR','B'),('ROT','FACTOR'),('CARRY','CASH'),('TREND','HOLD'),('RISK','FIX'),('RISK','B')]
EXTRA=[('FACTOR','HALF-SPY'),('CARRY','RATES'),('TREND','CASH'),('RISK','ROT'),
       ('RISK','NO-FACTOR'),('RISK','NO-CARRY'),('RISK','NO-TREND')]
SEGMENTS={'early':('2016','2019-12-31'),'middle':('2020','2022-12-31'),'late':('2023','2026-11-30')}


def verify_prior(original,g):
    _,base_targets,_=base.dr.x2.load_frozen()
    archive=base.PARENT
    checks=[]
    marks=[t for t in original.month_ends if t+1<len(original.dates)]
    b=pd.read_csv(PREV/'base_targets.csv',float_precision='round_trip').set_index('date')
    refs={'B':{t:b.loc[original.dates[t]].to_numpy() for t in marks},
          'A0':{t:np.r_[base_targets.targets[t],0.] for t in marks},
          'SPY':{marks[0]:np.array([1.,0.,0.,0.,0.,0.])}}
    for k,book in refs.items():
        raw=base.verified('fixed-scale/paths/S95-RB40.csv.gz' if k=='B' else f'paths/{k}.csv.gz')
        original_f=pd.read_csv(raw,float_precision='round_trip')
        packet=None
        for bps,mode in SCENARIOS:
            f,_,p,err=base.dr.x1.replay(original,k,book,g if k!='SPY' else np.zeros(len(g),bool),bps,mode,packets=packet)
            if (bps,mode)==(10,'regular'):packet=p
            prior=original_f[(original_f.bps==bps)&(original_f['mode']==mode)]
            assert prior.date.tolist()==f.date.tolist()
            fields=['nav','cost','cash',*['w_'+a for a in base.FULL]]
            diff=np.max(abs(f[fields].to_numpy()-prior[fields].to_numpy()))
            assert diff<2e-7 and err<1e-7,(k,bps,mode,diff)
            checks.append(dict(route=k,bps=bps,mode=mode,sessions=len(f),largest_error=diff,source=sha(raw)))
    save(OUT/'baseline_audit.csv',pd.DataFrame(checks))


def check_prefix(m,g,parent,a0,books):
    tests=[]
    for t in list(parent)[::12]+[max(parent)]:
        n=t+2
        partial=replace(m,dates=m.dates[:n],opens=m.opens[:n],closes=m.closes[:n],bill_close=m.bill_close[:n])
        plan=build(partial,g[:t+1],{j:w for j,w in parent.items() if j<=t},a0,False)
        for k,book in plan.items():
            for date,w in book.items():np.testing.assert_array_equal(w,books[k][date])
        tests.append(dict(through=m.dates[t],routes=len(plan),months=len(plan['B']),matched=True))
    save(OUT/'prefix_checks.csv',pd.DataFrame(tests))


def support(m):
    signals=pd.read_csv(OUT/'signals.csv')
    groups=[]
    summaries=[]
    for slot in SLOTS+FACTORS:
        is_trend=slot in SLOTS
        index=IDX[slot]
        for horizon in ((231,252,273) if is_trend else (105,126,147)):
            times=np.array(m.month_ends)
            if times.min()<horizon:continue
            c=m.closes[:,index]
            ref=m.bill_close if is_trend else m.closes[:,0]
            gap=np.log(c[times]/c[times-horizon])-np.log(ref[times]/ref[times-horizon])
            if is_trend:
                side=gap>0.
            else:
                matrix=np.log(m.closes[times,6:11]/m.closes[times-horizon,6:11])
                side=np.array([sorted(FACTORS,key=lambda k:(-r[FACTORS.index(k)],k))[0]==slot for r in matrix])
            change=np.flatnonzero(np.r_[True,side[1:]!=side[:-1]])
            for start,end in zip(change,np.r_[change[1:],len(side)],strict=True):
                groups.append(dict(slot=slot,signal='trend' if is_trend else 'top_rank',window=horizon,
                      primary=horizon==(252 if is_trend else 126),positive=side[start],start=signals.date.iloc[start],
                      first_trade=signals.trade.iloc[start],last_signal=signals.date.iloc[end-1],
                      end=m.dates[times[end]] if end<len(times) else m.dates[-1],months=end-start,
                      year=signals.trade.iloc[start][:4],segment=next(k for k,(a,b) in SEGMENTS.items() if a<=signals.trade.iloc[start]<=b)))
            for value in (True,False):
                selection=[r for r in groups if r['slot']==slot and r['window']==horizon and r['positive']==value]
                summaries.append(dict(slot=slot,horizon=horizon,positive=value,events=len(selection),
                    months=int((side==value).sum()),years=len({e['year'] for e in selection}),
                    segments=len({e['segment'] for e in selection}),
                    **{k:sum(e['segment']==k for e in selection) for k in SEGMENTS},
                    supported=len(selection)>=8 and len({e['segment'] for e in selection})>=2))
    save(OUT/'support.csv',pd.DataFrame(summaries))
    save(OUT/'event_calendar.csv',pd.DataFrame(groups))
    return groups


def short_check():
    receipts=json.loads((PREV/'manifest.sha256.json').read_text('utf8'))['outputs']
    rows=[]
    for k in ('MF','SHORT-B','SHORT-CASH'):
        file=PREV/'daily'/(k+'.csv.gz')
        assert sha(file)==receipts[file.relative_to(ROOT).as_posix()]
        old=pd.read_csv(file,float_precision='round_trip')
        for bps,f in old.groupby('bps'):
            assert len(f)==1212 and f.date.iloc[0]=='2022-02-01' and f.date.iloc[-1]=='2026-11-30'
            r=metrics.returns(f)
            np.testing.assert_allclose(decomposition(f).sum(axis=1),np.log1p(r),rtol=0,atol=3e-12)
            for period,take in [('full',np.ones(len(f),bool)),('2022',f.date.lt('2023').to_numpy()),('2023+',f.date.ge('2023').to_numpy())]:
                nav=np.r_[1.,np.cumprod(1.+r[take])]
                rows.append(dict(route=k,bps=bps,period=period,start=f.date[take].iloc[0],end=f.date[take].iloc[-1],
                          source_sha=sha(file),total_return=nav[-1]-1,log_gain=np.log(nav[-1]),
                          cagr=metrics.cagr(r[take],years(f.date[take])),dd=(1.-nav/np.maximum.accumulate(nav)).max(),
                          fees=f.cost[take].sum()))
    table=pd.DataFrame(rows)
    for (_,b),q in table.groupby(['route','bps']):
        assert abs(q.log_gain.iloc[0]-q.log_gain.iloc[1:].sum())<1e-11
    table['relative_to_cash_log']=table.log_gain-table.set_index(['period','bps']).index.map(
        table[table.route=='SHORT-CASH'].set_index(['period','bps']).log_gain)
    save(OUT/'019_managed_futures.csv',table)


def simulate(m,g,books):
    navs={}
    checks=[]
    market=np.c_[m.closes,m.bill_close]
    asset_returns=market[1:]/market[:-1]-1.
    cov=np.stack([pipe_a.estimate(asset_returns,j-1) for j in range(m.start,len(m.dates))])
    for k,book in books.items():
        packets=None
        for b,mode in SCENARIOS:
            f,o,p,err=replay(m,g,book,k,b,mode,packets)
            if (b,mode)==(10,'regular'):packets=p
            w=f[['w_'+s for s in FULL]].to_numpy()
            components=w*np.einsum('tij,tj->ti',cov,w)
            variance=components.sum(axis=1)
            assert variance.min()>0
            f['stock_euler']=components[:,STOCK].sum(axis=1)/variance
            f['equity']=w[:,STOCK].sum(axis=1)
            f['ann_vol_estimate']=np.sqrt(variance*252)
            f['max_style_weight']=w[:,6:11].max(axis=1)
            f['fund_hhi']=np.square(w).sum(axis=1)
            f['close_breach']=np.column_stack([w[:,ix].sum(axis=1)>limit+1e-10 for ix,limit in GROUPS]).any(axis=1)
            np.testing.assert_allclose(w.sum(axis=1),1.,rtol=0,atol=1e-12)
            checks.append(dict(route=k,bps=b,mode=mode,sessions=len(f),orders=len(o),max_funding_error=err,
                      fee_error=f.cost.sum()-o.fee.sum(),minimum_cash=f.cash.min(),
                      monthly_breaches=int((o.scheduled&o.target_breach).sum()),
                      inherited_breaches=int((~o.scheduled&o.target_breach).sum()),
                      post_open_breaches=o.after_breach.sum(),close_breaches=f.close_breach.sum()))
            navs[k,b,mode]=f
            save(OUT/'orders'/f'{k}_{b}_{mode}.csv.gz',o)
        save(OUT/'daily'/f'{k}.csv.gz',pd.concat([navs[k,b,mode].assign(bps=b,mode=mode) for b,mode in SCENARIOS],ignore_index=True))
    save(OUT/'ledger_checks.csv',pd.DataFrame(checks))
    return navs


def account_metrics(m,bank,rf,span):
    stats=[]
    versions=pd.read_csv(OUT/'versions.csv').set_index('route').version
    raw={key:metrics.returns(f) for key,f in bank.items()}
    market=m.closes[m.start:]/m.closes[m.start-1:-1]-1.
    for (k,b,mode),r in raw.items():
        f=bank[k,b,mode]
        info=metrics.risk_metrics(r,rf,span)
        base_ret=raw['B',b,mode]
        es=metrics.risk_metrics(raw['A0',b,mode],rf,span)['daily_es95']*1.05
        target=metrics.cagr(raw['SPY',b,mode],span)
        valid=info['max_drawdown']<=.157748 and info['daily_es95']<=es
        beta=lambda i:np.cov(r,market[:,i],ddof=1)[0,1]/market[:,i].var(ddof=1)
        stats.append(dict(route=k,version=versions[k],bps=b,mode=mode,**info,spy_cagr=target,spy_gap=target-info['cagr'],
            dd_ok=info['max_drawdown']<=.157748,es_limit=es,es_ok=info['daily_es95']<=es,calmar_ok=info['calmar']>=.7207,
            return_ok=info['cagr']>target,numeric_terminal=valid and info['calmar']>=.7207 and info['cagr']>target,
            **{f'return_{v}':info['cagr']>=h for v,h in [('9',.09),('10',.10),('11_3693',.113693)]},
            **{f'milestone_{v}':valid and info['cagr']>=h for v,h in [('9',.09),('10',.10),('11_3693',.113693)]},
            beta_spy=beta(0),beta_ief=beta(2),correlation_B=np.corrcoef(r,base_ret)[0,1],worst_day=r.min(),
            annual_turnover=f.turnover.iloc[1:].sum()/span,fees=f.cost.sum(),stock=f.equity.mean(),euler=f.stock_euler.mean(),
            bill=f.w_BIL.mean(),fund_hhi=f.fund_hhi.mean(),max_style_weight=f.max_style_weight.max(),
            **{'average_'+a:f['w_'+a].mean() for a in FULL}))
    frame=pd.DataFrame(stats)
    save(OUT/'comparison.csv',frame)
    front=[]
    for b,group in frame.query('mode=="regular"').groupby('bps'):
        for _,row in group.iterrows():
            other=group[(group.max_drawdown<=row.max_drawdown)&(group.cagr>=row.cagr)]
            dom=other[(other.cagr>row.cagr)|(other.max_drawdown<row.max_drawdown)]
            front.append(dict(bps=b,route=row.route,net_cagr=row.cagr,max_drawdown=row.max_drawdown,ES=row.daily_es95,
                              non_dominated=dom.empty,dominated_by='|'.join(dom.route)))
    save(OUT/'021_frontier.csv',pd.DataFrame(front))
    # Standalone product total returns, without simulated trade fees.
    items=[]
    for k in ['SPY',*FACTORS,'HYG','LQD','IEF','TLT']:
        r=market[:,IDX[k]]
        items.append(dict(asset=k,**metrics.risk_metrics(r,rf,span),beta_spy=np.cov(r,market[:,0])[0,1]/market[:,0].var(ddof=1),
                beta_ief=np.cov(r,market[:,2])[0,1]/market[:,2].var(ddof=1),cagr_gap_vs_spy=metrics.cagr(r,span)-metrics.cagr(market[:,0],span)))
    save(OUT/'016_asset_returns.csv',pd.DataFrame(items))
    return frame.set_index(['route','bps','mode']),raw


def comparisons(m,bank,raw,table,rf,d,span):
    pairs=list(dict.fromkeys([*PRIMARY,*EXTRA,*[(k,'B') for k in dict.fromkeys(q[0] for q in bank) if k!='B']]))
    out,periods,remove,attribution=[],[],[],[]
    _,old=slices(m)
    windows={k:d.between(*limits).to_numpy() for k,limits in SEGMENTS.items()}
    windows.update({k:old[k][0] for k in STRESS if old[k][0].any()})
    windows.update({y:d.str.startswith(y).to_numpy() for y in d.str[:4].unique()})
    matched={}
    decomp={k:decomposition(f) for k,f in bank.items()}
    for k,ref in pairs:
        for b,mode in SCENARIOS:
            x,y=raw[k,b,mode],raw[ref,b,mode]
            a,c=table.loc[k,b,mode],table.loc[ref,b,mode]
            equal=metrics.same_risk(x,y,rf,span)
            delta=np.log1p(x)-np.log1p(y)
            parts=decomp[k,b,mode]-decomp[ref,b,mode]
            np.testing.assert_allclose(parts.sum(axis=1),delta,atol=6e-12,rtol=0)
            out.append(dict(route=k,reference=ref,bps=b,mode=mode,cagr_delta=a.cagr-c.cagr,
                     drawdown_improvement=c.max_drawdown-a.max_drawdown,es_improvement=c.daily_es95-a.daily_es95,
                     delta_fee_usd=a.fees-c.fees,net_annual_log=delta.sum()/span,**equal,
                     **dict(zip(('stock_log','other_log','bill_log','fees_log'),parts.sum(axis=0)/span))))
            if mode!='regular':continue
            if (k,ref) in PRIMARY and b==10:
                matched[k,ref]=rf+equal['equal_risk_scale']*(x-rf),rf+equal['equal_risk_reference_scale']*(y-rf)
            sets={'year':{},'stress':{}}
            for name,mask in windows.items():
                kind='period' if name in SEGMENTS else 'stress' if name in STRESS else 'year'
                edge=delta[mask].sum()
                if kind in sets:sets[kind][name]=edge
                periods.append(dict(route=k,reference=ref,bps=b,window=name,kind=kind,days=mask.sum(),
                        log_delta=edge,net_return=np.prod(1.+x[mask])-1,ref_return=np.prod(1.+y[mask])-1))
            for kind,values in sets.items():
                peak=max(values,key=values.get)
                removed=max(0.,values[peak])
                remove.append(dict(route=k,reference=ref,bps=b,kind=kind,peak=peak if removed else '',
                                   removed=removed,remaining=delta.sum()-removed))
            if k in ('NO-TLT','NO-IEF','NO-GLD','NO-DBC') and ref=='B':
                down=np.zeros(len(y),bool)
                down[np.argsort(y)[:int(np.ceil(len(y)*.05))]]=True
                for name,take in {'full':np.ones(len(y),bool),'B_positive':y>0,'B_tail':down,
                                  **{q:v for q,v in windows.items() if q in STRESS}}.items():
                    change=-delta[take]
                    leg=k[3:]
                    f=bank[ref,b,mode]
                    risk_return=-parts[take,:2].sum(axis=1)
                    attribution.append(dict(leg=leg,bps=b,window=name,sessions=take.sum(),B_minus_drop_log=change.sum(),
                        less_loss=change[y[take]<0].sum(),upside_when_B_gains=change[y[take]>0].sum(),
                        positive_risk_effect=np.maximum(0.,risk_return).sum(),negative_risk_effect=np.minimum(0.,risk_return).sum(),
                        cash=-parts[take,2].sum(),fees=-parts[take,3].sum(),standalone_weight=f['w_'+leg][take].mean(),
                        cagr_gain_full=-out[-1]['cagr_delta'],equal_vol_gain_full=-equal['equal_risk_delta_cagr'],
                        drawdown_improvement_full=a.max_drawdown-c.max_drawdown,es_improvement_full=a.daily_es95-c.daily_es95))
    for name,rows in [('paired',out),('periods',periods),('leaveouts',remove),('018_defense',attribution)]:
        save(OUT/(name+'.csv'),pd.DataFrame(rows))
    te=pd.DataFrame({'date':d})
    for k,ref in [('ROT','FACTOR'),('FACTOR','B'),('ROT','B'),('RISK','FIX')]:
        te[k+'_vs_'+ref]=pd.Series(raw[k,10,'regular']-raw[ref,10,'regular']).rolling(252).std()*np.sqrt(252.)
    save(OUT/'017_tracking_error.csv',te)
    return pd.DataFrame(out),pd.DataFrame(periods),pd.DataFrame(remove),matched


def uncertainty(matched,span):
    n=len(matched[PRIMARY[0]][0])
    output=[]
    for block in (63,21,126):
        length=np.minimum(block,n-np.arange(0,n,block))
        starts=np.random.default_rng(1621).integers(0,n,(10000,len(length)))
        def draws(x):
            v=np.r_[0.,np.cumsum(np.tile(np.log1p(x),2))]
            return np.expm1((v[starts+length]-v[starts]).sum(axis=1)/span)
        for (k,ref),(a,b) in matched.items():
            assert abs(a.std()-b.std())<1e-10
            sample=draws(a)-draws(b)
            lo,hi,adjlo,adjhi=np.quantile(sample,[.025,.975,.025/6,1.-.025/6])
            output.append(dict(route=k,reference=ref,block=block,draws=10000,seed=1621,
                aligned_delta=metrics.cagr(a,span)-metrics.cagr(b,span),low=lo,high=hi,
                adjusted_low=adjlo,adjusted_high=adjhi,positive_share=(sample>0).mean()))
    result=pd.DataFrame(output)
    save(OUT/'bootstrap.csv',result)
    return result[result.block==63].set_index(['route','reference'])


def event_checks(events,d,raw):
    result=[]
    for event in events:
        if not event['primary']:continue
        k,ref=('TREND','HOLD') if event['slot'] in SLOTS else ('ROT','FACTOR')
        take=d.between(event['first_trade'],event['end']).to_numpy()
        x=np.log1p(raw[k,10,'regular'])-np.log1p(raw[ref,10,'regular'])
        result.append(dict(**event,route=k,reference=ref,event_log=x[take].sum(),
                  after_exclusion=x[~take].sum(),full_log=x.sum()))
    frame=pd.DataFrame(result)
    frame['largest_positive']=frame.event_log.eq(frame.groupby(['slot','positive']).event_log.transform('max')) & frame.event_log.gt(0)
    save(OUT/'event_influence.csv',frame)


def verdict(pairs,periods,leaves,stats,table):
    results={}
    for k,ref in PRIMARY:
        pair=pairs.query('route==@k and reference==@ref').set_index(['bps','mode'])
        parts=periods.query('route==@k and reference==@ref and bps==10 and kind=="period"')
        omissions=leaves.query('route==@k and reference==@ref and bps==10')
        assert len(parts)==3 and len(omissions)==2
        central=pair.loc[10,'regular']
        gates=dict(positive_net=central.cagr_delta>0,positive_equal=central.equal_risk_delta_cagr>0,
                   positive_20bp=pair.loc[20,'regular'].cagr_delta>0,
                   delays=all(pair.loc[10,x].cagr_delta>0 for x in MODES[1:]),
                   two_segments=(parts.log_delta>0).sum()>=2,leaveouts=(omissions.remaining>0).all())
        lower=stats.loc[(k,ref),'adjusted_low']
        status='FAIL'
        if all(gates.values()):status='DIRECTION_SUPPORTED' if lower>0 else 'INSUFFICIENT'
        results[k+'_vs_'+ref]=dict(status=status,criteria=gates,lower_positive=lower>0)
    risk={str(b):{name:bool(table.loc[('RISK',b,'regular'),name]) for name in
          ('return_ok','dd_ok','es_ok','calmar_ok','numeric_terminal','milestone_9','milestone_10','milestone_11_3693')}
          for b in (10,20)}
    js(OUT/'result.json',dict(work_items='016-021',primary=results,terminal_version='RR020-RISK@1.0.0',
        terminal=risk,incremental_gate=all(results['RISK_vs_'+k]['status']=='DIRECTION_SUPPORTED' for k in ('B','FIX')),
        stock='BLOCKED',stock_price_diagnostic='CONDITIONAL_ONLY',managed_futures='SHORT_WINDOW_ONLY',
        independent='PENDING_NO_SEALED_SAMPLE',matured_new_months=0,main_candidate=None,promotion='NO_PROMOTION',next_task=None))


def run(m,g,parent,a0,original,books):
    verify_prior(original,g)
    short_check()
    check_prefix(m,g,parent,a0,books)
    events=support(m)
    bank=simulate(m,g,books)
    dates=pd.Series(m.dates[m.start:])
    rf=m.cash_returns[m.start:]
    span=years(dates)
    table,raw=account_metrics(m,bank,rf,span)
    pairs,periods,leaves,aligned=comparisons(m,bank,raw,table,rf,dates,span)
    stats=uncertainty(aligned,span)
    event_checks(events,dates,raw)
    verdict(pairs,periods,leaves,stats,table)
