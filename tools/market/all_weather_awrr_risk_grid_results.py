"""LOOP-007: paired tests, concentration and economic gates."""
import numpy as np
import pandas as pd

from tools.market.all_weather_awrr_risk_grid import OUT, RULES, VERSIONS
from tools.market.all_weather_awrr_tactical import COSTS, ASSETS
from tools.market.all_weather_dest1_analysis import PERIODS, STRESS, slices
from tools.market.all_weather_rr2c import save
from tools.market.all_weather_stage1r import js, years
from tools.market.all_weather_v21 import metrics


def constraints(monthly,dates,windows,raw):
    episodes,summary,concentration=[],[],[]
    for k in VERSIONS:
        rows=monthly[monthly.route==k].reset_index(drop=True)
        for label,take in [('full',np.ones(len(rows),bool)),*[(name,rows.execute.isin(dates[windows[name][0]])) for name in PERIODS]]:
            sample=rows[take]
            concentration.append(dict(route=k,segment=label,months=len(sample),excluded_grid_total=sample.excluded.sum(),
                excluded_grid_mean=sample.excluded.mean(),excluded_SR_months=sample.sr_rejected.sum(),
                only_B_months=sample.only_B.sum(),selected_B_months=sample.grid_id.eq(-1).sum(),
                mean_CVaR_largest_episode_share=sample.CVAR_max_same_episode.mean()/11,
                mean_CDaR_largest_episode_share=sample.CDAR_max_same_episode.mean()/11,
                CVaR_one_episode_months=sample.CVAR_max_same_episode.eq(11).sum(),
                CDaR_one_episode_months=sample.CDAR_max_same_episode.eq(11).sum()))
        if k not in RULES[1:]:continue
        delta=np.log1p(raw[k,10,'regular'])-np.log1p(raw['SR',10,'regular'])
        changed=rows.changed_vs_sr.to_numpy()
        state=np.r_[False,changed,False]
        begins=np.flatnonzero(~state[:-1]&state[1:])
        ends=np.flatnonzero(state[:-1]&~state[1:])
        starts=np.searchsorted(dates.to_numpy(),rows.execute.to_numpy())
        ranges=[]
        for i,j in zip(begins,ends,strict=True):
            left=starts[i]
            right=starts[j] if j<len(rows) else len(delta)
            record=dict(route=k,start=dates.iloc[left],end=dates.iloc[right-1],months=j-i,
                        left_boundary=i==0,right_boundary=j==len(rows),log_delta=delta[left:right].sum())
            ranges.append((left,right))
            episodes.append(record)
        for label,days in [('full',np.ones(len(delta),bool)),*((name,windows[name][0]) for name in PERIODS)]:
            # An event spanning a segment boundary keeps one start; report within-segment contribution.
            pieces=[(delta[left:right][days[left:right]].sum(),dates.iloc[left])
                    for left,right in ranges if days[left:right].any()]
            largest=max(pieces,default=(0.,''))
            positives=sum(max(0.,p[0]) for p in pieces)
            summary.append(dict(route=k,segment=label,changed_months=changed[days[starts]].sum(),
                events_started=sum(bool(days[i]) for i,j in ranges),events_overlap=len(pieces),
                largest_start=largest[1] if largest[0]>0 else '',largest_positive=max(0.,largest[0]),
                largest_share_of_positive=largest[0]/positives if positives>0 else np.nan,
                changed_log_edge=sum(v for v,_ in pieces),full_log_edge=delta[days].sum(),
                remaining_after_max=delta[days].sum()-max(0.,largest[0])))
    save(OUT/'constraint_concentration.csv',pd.DataFrame(concentration))
    save(OUT/'events.csv',pd.DataFrame(episodes))
    save(OUT/'event_support.csv',pd.DataFrame(summary))


def paired_bootstrap(raw,span):
    n=len(raw['SR',10,'regular'])
    length=np.minimum(63,n-np.arange(0,n,63))
    starts=np.random.default_rng(7007).integers(0,n,(10000,len(length)))
    def draw(route):
        log=np.log1p(raw[route,10,'regular'])
        cumulative=np.r_[0.,np.cumsum(np.tile(log,2))]
        return np.expm1((cumulative[starts+length]-cumulative[starts]).sum(axis=1)/span)
    sr=draw('SR')
    result=[]
    for k in RULES[1:]:
        differences=draw(k)-sr
        lo,hi,lower,upper=np.quantile(differences,[.025,.975,.025/3,1-.025/3])
        result.append(dict(route=k,block=63,draws=10000,seed=7007,nominal_low=lo,nominal_high=hi,
                           family_low=lower,family_high=upper,positive_share=(differences>0).mean()))
    table=pd.DataFrame(result)
    save(OUT/'bootstrap.csv',table)
    return table.set_index('route')


def analyze(m,bank,monthly,anchors):
    dates,windows=slices(m)
    span=years(dates)
    rf=m.cash_returns[m.start:]
    raw={key:metrics.returns(f) for key,(f,_) in bank.items()}
    rows=[]
    for (k,b,mode),(f,o) in bank.items():
        r=raw[k,b,mode]
        stats=metrics.risk_metrics(r,rf,span)
        cap=1.05*anchors.loc[('A0',b,mode),'daily_es95']
        spy=anchors.loc[('SPY',b,mode),'cagr']
        rows.append(dict(route=k,version=VERSIONS[k],bps=b,mode=mode,**stats,es_limit=cap,
            drawdown_ok=stats['max_drawdown']<=.157748,es_ok=stats['daily_es95']<=cap,
            downside_ann=np.sqrt(252*np.mean(np.minimum(r-rf,0.)**2)),
            spy_cagr=spy,spy_gap=spy-stats['cagr'],fees=f.cost.sum(),turnover=f.turnover.iloc[1:].sum()/span,
            equity=(f.w_SPY+f.w_QQQ).mean(),equity_high=(f.w_SPY+f.w_QQQ).max(),
            **{a:f['w_'+a].mean() for a in ASSETS}))
    table=pd.DataFrame(rows)
    save(OUT/'comparison.csv',table)
    table=table.set_index(['route','bps','mode'])
    constraints(monthly,dates,windows,raw)
    boot=paired_bootstrap(raw,span)
    contrasts,history,leave=[],[],[]
    for k in RULES:
        for ref in ('B','SR'):
            if k==ref:continue
            for b,mode in COSTS:
                a=table.loc[k,b,mode]
                c=table.loc[ref,b,mode]
                r=raw[k,b,mode]
                z=raw[ref,b,mode]
                diff=np.log1p(r)-np.log1p(z)
                contrasts.append(dict(route=k,reference=ref,bps=b,mode=mode,net_cagr_delta=a.cagr-c.cagr,
                    total_log_delta=diff.sum(),turnover_delta=a.turnover-c.turnover,fee_delta_usd=a.fees-c.fees,
                    lower_downside=c.downside_ann-a.downside_ann,drawdown_improvement=c.max_drawdown-a.max_drawdown,
                    es_improvement=c.daily_es95-a.daily_es95,equity_delta=a.equity-c.equity,
                    **metrics.same_risk(r,z,rf,span)))
                if mode!='regular' or b==5:continue
                parts={'year':{},'stress':{}}
                for label,(mask,_) in windows.items():
                    if label=='全期':continue
                    group='segment' if label in PERIODS else 'stress' if label in STRESS else 'year'
                    value=diff[mask].sum()
                    if group!='segment':parts[group][label]=value
                    history.append(dict(route=k,reference=ref,bps=b,window=label,kind=group,sessions=mask.sum(),
                        log_delta=value,cagr_delta=metrics.cagr(r[mask],years(dates[mask]))-metrics.cagr(z[mask],years(dates[mask]))))
                for group,values in parts.items():
                    winner=max(values,key=values.get)
                    removed=max(0.,values[winner])
                    leave.append(dict(route=k,reference=ref,bps=b,kind=group,removed=winner if removed else '',
                                      removed_log=removed,remaining_log=diff.sum()-removed))
    pairs=pd.DataFrame(contrasts)
    periods=pd.DataFrame(history)
    excluded=pd.DataFrame(leave)
    for name,frame in [('contrasts',pairs),('periods',periods),('leaveouts',excluded)]:
        save(OUT/(name+'.csv'),frame)
    outcomes={}
    for k in RULES[1:]:
        primary=pairs.query('route==@k and mode=="regular" and bps==10').set_index('reference')
        segments=periods.query('route==@k and bps==10 and kind=="segment"')
        omit=excluded.query('route==@k and bps==10')
        changed=monthly.loc[monthly.route==k,'changed_vs_sr'].sum()
        assert len(primary)==2 and len(segments)==6 and len(omit)==4
        direct='SUPPORTED' if boot.loc[k,'family_low']>0 else 'INSUFFICIENT'
        if primary.loc['SR','net_cagr_delta']<=0:direct='FAIL'
        if changed==0:direct='NOT_IDENTIFIED'
        checks=dict(gains_10bp=(primary.net_cagr_delta>=.003).all(),
            equal_positive=(primary.equal_risk_delta_cagr>0.).all(),
            positive_20bp=(pairs.query('route==@k and mode=="regular" and bps==20').net_cagr_delta>0.).all(),
            periods=all((g.log_delta>0).sum()>=2 for _,g in segments.groupby('reference')),
            leaveouts=(omit.remaining_log>0).all(),
            dd_ok=all(table.loc[k,b,'regular'].drawdown_ok for b in (10,20)),
            es_ok=all(table.loc[k,b,'regular'].es_ok for b in (10,20)))
        outcomes[k]=dict(direct=direct,changed_months=int(changed),gates=checks,
            allocation='SUPPORTED' if all(checks.values()) else 'FAIL',
            status='CHECK_CONCENTRATION' if direct=='SUPPORTED' and all(checks.values()) else 'NOT_SUPPORTED')
    js(OUT/'result.json',dict(work_item='AW-RR-LOOP-007',results=outcomes,sample='seen',promoted=False))
