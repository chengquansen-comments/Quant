"""DEST-1 accounting, equal-risk diagnostics and paired robustness."""
import numpy as np
import pandas as pd

from tools.market import all_weather_dest0 as archive
from tools.market.all_weather_dest1 import ASSETS,BLOCKS,DRAWS,MODES,SEED,ROUTE_IDS,EPS
from tools.market.all_weather_stage1r import csv,s,years
from tools.market.all_weather_v21 import engine,metrics,pipe_a

DURATION=np.array([0.,15.,7.,0.,0.,.14])
PERIODS=('早段','中段','后段')
STRESS=tuple(k for k in s.W if k not in ('全期',*PERIODS))


def slices(m):
    d=pd.Series(m.dates[m.start:])
    out={k:(d.between(*v).to_numpy(),'frozen') for k,v in s.W.items()}
    for y in d.str[:4].unique():
        out[y]=(d.str.startswith(y).to_numpy(),'calendar_year')
    return d,out


def cohort(m,runs):
    bank={}
    match={}
    risk=m.cash_returns[m.start:]
    rows=[]
    for (k,bps,tier,mode),(f,_) in runs.items():
        r=metrics.returns(f)
        bank[k,bps,tier,mode,'original']=r
    for bps,tier,mode in sorted({k[1:] for k in runs}):
        routes={k:bank[k,bps,tier,mode,'original'] for (k,c,t,e) in runs if (c,t,e)==(bps,tier,mode)}
        basis=min(routes,key=lambda k:routes[k].std(ddof=1))
        rmin=routes[basis]
        for k,line in routes.items():
            target,scalar,_=metrics.match_scales(line,rmin,risk)
            mix=risk+scalar*(line-risk)
            residual=float((mix.std(ddof=1)-target)*np.sqrt(252.))
            assert 0.<=scalar<=1. and abs(residual)<1e-10
            bank[k,bps,tier,mode,'BIL_equal']=mix
            match[k,bps,tier,mode,'BIL_equal']=scalar
            match[k,bps,tier,mode,'original']=1.
            rows.append(dict(route=k,bps=bps,tier=tier,mode=mode,least_risk_route=basis,
                             original_ann_vol=line.std(ddof=1)*np.sqrt(252.),common_target_ann_vol=target*np.sqrt(252.),
                             observed_equal_vol=mix.std(ddof=1)*np.sqrt(252.),BIL_reduction_factor=scalar,
                             residual_volatility_bp=residual*10000.,definition='full-period constant; synthetic return only'))
    return bank,match,pd.DataFrame(rows)


def captures(d,r,b):
    months=d.str[:7]
    a=pd.Series(1.+r,index=months).groupby(level=0).prod()-1.
    z=pd.Series(1.+b,index=months).groupby(level=0).prod()-1.
    return tuple(float(s.spy.capture(a,z,side)[0]) if ok else np.nan
                 for side,ok in [(lambda x:x>0,z.gt(0).any()),(lambda x:x<0,z.lt(0).any())])


def tables(out,m,runs,bank,scale,match,forecast,windows):
    dates=m.dates[m.start:]
    rf=m.cash_returns[m.start:]
    calendar=pd.Series(dates)
    data=np.c_[m.returns,m.cash_returns]
    cov=np.stack([pipe_a.diagonal_shrink(np.cov(data[t-209:t+1],rowvar=False,ddof=1))
                  for t in range(m.start,len(m.dates))])
    start=archive.S1/'all_daily_nav.csv.gz'
    sp=pd.read_csv(start)
    spy={b:metrics.returns(sp[['date']].assign(nav=sp[f'SPY_{b}_0'])) for b in s.FEES}
    stats,expo,riskrows=[],[],[]
    matched={}
    for (route,bps,tier,mode,comparison),r in bank.items():
        f=runs[route,bps,tier,mode][0]
        actual=f[['w_'+n for n in ASSETS]].to_numpy()
        k=scale[route,bps,tier,mode,comparison]
        indicative=actual*k+np.array([0.,0.,0.,0.,0.,1.-k])
        v=np.einsum('tij,tj->ti',cov,indicative)
        var=np.einsum('ti,ti->t',indicative,v)
        rc=indicative*v/var[:,None]
        assert np.isfinite(rc).all()
        np.testing.assert_allclose(rc.sum(axis=1),1.,atol=2e-12,rtol=0.)
        baseline=bank['D1',bps,tier,mode,comparison]
        actual_before=np.r_[engine.CAPITAL,f.nav.to_numpy()[:-1]]
        equity=(f.reserve_pnl.to_numpy()/actual_before)
        for label,(mask,kind) in windows.items():
            z=f.loc[mask]
            n=years(calendar[mask])
            h=metrics.risk_metrics(r[mask],rf[mask],n)
            ref=metrics.risk_metrics(baseline[mask],rf[mask],n)
            up,down=captures(calendar[mask],r[mask],spy[bps][mask])
            weights=actual[mask].mean(axis=0)
            equivalent=indicative[mask].mean(axis=0)
            variances=rc[mask].mean(axis=0)
            duration=float(equivalent@DURATION)
            result=dict(route=route,version=ROUTE_IDS[route],bps=bps,tier=tier,mode=mode,comparison=comparison,window=label,
              window_type=kind,start=z.date.iloc[0],end=z.date.iloc[-1],days=len(z),**h,
              delta_to_D1_cagr=h['cagr']-ref['cagr'],mdd_improvement=ref['max_drawdown']-h['max_drawdown'],
              ES95_relative_improvement=1.-h['daily_es95']/ref['daily_es95'],
              realized_vol_residual_bp=(h['volatility']-ref['volatility'])*10000.,
              upside_capture=up,downside_capture=down,source_replayed_annual_turnover=z.turnover.sum()/n,
              source_replayed_fees=z.cost.sum(),source_replayed_cash_income=z.reserve_pnl.sum(),
              original_ledger_cash_contribution_bp=equity[mask].mean()*10000.,
              actual_ledger_duration_proxy=float(weights@DURATION),risk_comparison_duration_proxy=duration,
              **{f'actual_ledger_{a}':x for a,x in zip(ASSETS,weights,strict=True)},
              **{f'BIL_mixed_weight_{a}':x for a,x in zip(ASSETS,equivalent,strict=True)},
              **{f'Euler_{a}':x for a,x in zip(ASSETS,variances,strict=True)})
            stats.append(result)
            matched[route,bps,tier,mode,comparison,label]=result
            if label=='全期':
                riskrows.append(dict(route=route,bps=bps,tier=tier,mode=mode,comparison=comparison,k=k,
                                     achieved_ann_vol=h['volatility'],residual_to_D1_bp=result['realized_vol_residual_bp'],
                                     exante_policy_target=.08 if tier=='ExAnte8' else None,
                                     mean_cash_actual=weights[-1],cash_BIL_equivalent=equivalent[-1],
                                     duration_actual=float(weights@DURATION),duration_equivalent=duration))
    for (route,bps,tier,mode,comp,label),row in matched.items():
        if route=='D1':
            continue
        other=matched['D1',bps,tier,mode,comp,label]
        for a in ASSETS:
            expo.append(dict(route=route,bps=bps,tier=tier,mode=mode,comparison=comp,window=label,asset=a,
                mean_actual_weight=row['actual_ledger_'+a],D1_mean_actual_weight=other['actual_ledger_'+a],
                actual_weight_residual=row['actual_ledger_'+a]-other['actual_ledger_'+a],
                BIL_mixed_weight=row['BIL_mixed_weight_'+a],D1_BIL_mixed_weight=other['BIL_mixed_weight_'+a],
                BIL_mixed_weight_residual=row['BIL_mixed_weight_'+a]-other['BIL_mixed_weight_'+a],
                variance_share=row['Euler_'+a],D1_variance_share=other['Euler_'+a],
                duration_proxy_residual=row['risk_comparison_duration_proxy']-other['risk_comparison_duration_proxy']))
    df=pd.DataFrame(stats)
    csv(out/'four_route_comparison.csv',df)
    csv(out/'risk_matching.csv',pd.DataFrame(riskrows).merge(match,on=['route','bps','tier','mode'],how='left'))
    csv(out/'exposure_matching.csv',expo)
    csv(out/'cost_and_delay_sensitivity.csv',df[df.window.eq('全期')])
    return df,matched


def wealth_parts(out,m,runs,refs,windows):
    paths={(k,b):(f,o) for (k,b,tier,mode),(f,o) in runs.items() if tier=='Raw' and mode=='regular'}
    rows,daily=[],[]
    pairs=[(k,'D0') for k in refs if k!='D0']+[(k,'D1') for k in ('D2','D3') if k in refs]
    for bps in s.FEES:
        for route,baseline in pairs:
            renamed=dict(paths)
            renamed['D0',bps]=paths[baseline,bps]
            weights=refs|{'D0':refs[baseline]}
            comp,a,b=archive.parts(m,renamed,weights,route,bps)
            if bps==10:
                daily.append(pd.DataFrame(dict(date=m.dates[m.start:],route=route,reference=baseline,**comp)))
            for label,(mask,l) in windows.items():
                rr={key:vals[mask] for key,vals in comp.items()}
                r0,r1=a[3][mask],b[3][mask]
                signed=r1-r0
                bridge=np.r_[1.,np.cumprod(1.+r0[:-1])]*np.r_[np.cumprod(1.+r1[:0:-1])[::-1],1.]
                gross=float(np.expm1(np.log1p(r1).sum())-np.expm1(np.log1p(r0).sum()))
                linked={k:float(v@bridge) for k,v in rr.items()}
                pure={k:float(v.sum()) for k,v in rr.items()}
                assert abs(sum(linked.values())-gross)<1e-11
                sleeves=np.sum((b[0][mask]-a[0][mask])*bridge[:,None],axis=0)
                fees=np.dot(a[1][mask]-b[1][mask],bridge)
                np.testing.assert_allclose(sleeves.sum()+fees,gross,atol=1e-11,rtol=0.)
                # Split the shared reference term from the DBC node. D2/BIL reduce cash
                # through the exact monthly/past DBC rules, not from a synthetic NAV.
                rows.append(dict(route=route,reference=baseline,bps=bps,window=label,
                     raw_cumulative_difference=gross,**pure,compounding_bridge=gross-signed.sum(),
                     **{'linked_'+k:v for k,v in linked.items()},
                     **{'linked_actual_'+k:v for k,v in zip(ASSETS,sleeves,strict=True)},
                     linked_actual_net_fee=fees,linked_residual=gross-sum(linked.values())))
    csv(out/'attribution.csv',rows)
    if daily:
        csv(out/'daily_accounting_bridge_10bp.csv.gz',pd.concat(daily,ignore_index=True))
    return pd.DataFrame(rows)


def regimes(out,m,df,bank):
    z=df[df.window.isin(PERIODS+STRESS)].copy()
    z['diagnostic_scope']='contiguous original frozen window'
    p=pd.read_csv(archive.REPORT/'macro-risk/macro_regime_daily.csv',
                  usecols=['date','info_delay','nominal21','real21','D21'])
    p=p[p.info_delay.eq(0)].set_index('date').reindex(m.dates[m.start:])
    tags=[('名义利率21日上升',p.nominal21.gt(0)),('名义利率21日下降',p.nominal21.lt(0)),
          ('实际利率21日上升',p.real21.gt(0)),('实际利率21日下降',p.real21.lt(0)),('股债21日同步下跌',p.D21.eq(1))]
    rows=[]
    for (k,bps,tier,mode,cur),r in bank.items():
        if bps!=10 or mode!='regular':
            continue
        b=bank['D1',bps,tier,mode,cur]
        for name,s in tags:
            ok=s.to_numpy()
            rows.append(dict(route=k,bps=bps,tier=tier,mode=mode,comparison=cur,window=name,
                 diagnostic_scope='disjoint historical labels; average only; no tradable sequence',
                 days=int(ok.sum()),mean_daily_return_bp=r[ok].mean()*10000.,mean_daily_excess_to_D1_bp=(r[ok]-b[ok]).mean()*10000.))
    csv(out/'regime_comparison.csv',pd.concat([z,pd.DataFrame(rows)],ignore_index=True))


def paired_blocks(a,b,block,duration,details=False):
    n=len(a)
    count=(n+block-1)//block
    rng=np.random.default_rng(SEED+block)
    logs=np.stack([np.log1p(a),np.log1p(b)])
    results={'cagr_delta':[],'total_return_delta':[]}
    if details:
        results.update(mdd_improvement=[],es95_relative_improvement=[])
    tail=max(1,int(np.ceil(.05*n)))
    for start in range(0,DRAWS,64):
        origins=rng.integers(0,n,size=(min(64,DRAWS-start),count))
        idx=((origins[:,:,None]+np.arange(block))%n).reshape(len(origins),-1)[:,:n]
        values=logs[:,idx]
        sums=values.sum(axis=2)
        growth=np.expm1(sums/duration)
        results['cagr_delta'].extend(growth[0]-growth[1])
        total=np.expm1(sums)
        results['total_return_delta'].extend(total[0]-total[1])
        if details:
            equity=np.concatenate([np.zeros_like(values[:,:,:1]),values.cumsum(axis=2)],axis=2)
            dd=(-np.expm1(equity-np.maximum.accumulate(equity,axis=2))).max(axis=2)
            es=-np.expm1(np.partition(values,tail-1,axis=2)[:,:,:tail]).mean(axis=2)
            results['mdd_improvement'].extend(dd[1]-dd[0])
            results['es95_relative_improvement'].extend(1.-es[0]/es[1])
    return results


def robustness(out,d,windows,bank,known):
    boots,influence,recession=[],[],[]
    full_years=years(d)
    all_dates=np.ones(len(d),dtype=bool)
    recession_windows=[k for k in STRESS if '金融危机' in k or '疫情急跌' in k]
    assert len(recession_windows)==2,recession_windows
    def collect(route,bps,tier,mode,comp,label,block,mask,details):
        a=bank[route,bps,tier,mode,comp][mask]
        b=bank['D1',bps,tier,mode,comp][mask]
        results=paired_blocks(a,b,block,years(d[mask]),details)
        save={}
        for key,x in results.items():
            lo,hi=np.quantile(x,[.025,.975])
            row=dict(route=route,reference='D1',bps=bps,tier=tier,mode=mode,comparison=comp,
              window=label,metric=key,block=block,draws=len(x),seed=SEED+block,
              effective_blocks=len(a)//block,ci_low=lo,ci_high=hi,positive_fraction=np.mean(np.array(x)>0.))
            boots.append(row)
            save[key]=row
        return save
    for route in sorted(known-{'D1'}):
        for bps,tier,mode in [(5,'Raw','regular'),(10,'Raw','regular'),(20,'Raw','regular'),
                              (10,'Raw',MODES[1]),(10,'Raw',MODES[2]),(10,'ExAnte8','regular')]:
            for comp in ('original','BIL_equal'):
                for block in BLOCKS:
                    collect(route,bps,tier,mode,comp,'全期',block,all_dates,
                            bps==10 and tier=='Raw' and mode=='regular' and comp=='BIL_equal')
        for label in recession_windows:
            mask,_=windows[label]
            row=collect(route,10,'Raw','regular','BIL_equal',label,21,mask,False)['total_return_delta']
            info=row['effective_blocks']>=3
            recession.append(dict(route=route,window=label,effective_blocks=row['effective_blocks'],
                evidence_strength='usable' if info else 'limited',ci_low=row['ci_low'],ci_high=row['ci_high'],
                significant_harm=bool(info and row['ci_high']<0.)))
        for bps in (10,20):
            for comp in ('original','BIL_equal'):
                a=bank[route,bps,'Raw','regular',comp]
                b=bank['D1',bps,'Raw','regular',comp]
                diff=np.log1p(a)-np.log1p(b)
                groups=([k for k,v in windows.items() if v[1]=='calendar_year'],list(STRESS))
                for kind,labels in zip(('year','event'),groups,strict=True):
                    largest=max(labels,key=lambda key:diff[windows[key][0]].sum())
                    for label in labels:
                        cut,_=windows[label]
                        active=~cut
                        duration=full_years*active.mean()
                        ac=metrics.cagr(a[active],duration)
                        bc=metrics.cagr(b[active],duration)
                        influence.append(dict(route=route,reference='D1',bps=bps,comparison=comp,kind=kind,
                           removed_window=label,start=d[cut].iloc[0],end=d[cut].iloc[-1],days=int(cut.sum()),
                           largest_positive_contribution=label==largest,removed_log_contribution=diff[cut].sum(),
                           remaining_log_contribution=diff[active].sum(),remaining_cagr_delta=ac-bc,
                           method='original matched path contribution removal; no reconstructed risk or trades'))
    csv(out/'bootstrap_uncertainty.csv',boots)
    csv(out/'period_influence.csv',influence)
    csv(out/'recession_diagnostic.csv',recession)
    return pd.DataFrame(boots),pd.DataFrame(influence),pd.DataFrame(recession)


def verdicts(matched,boots,influence,recession,failed):
    results={}
    for route in ROUTE_IDS:
        if route in failed:
            results[route]=dict(status='BLOCKED',reasons=['接收资产在原资本约束下无法承接共同剂量'],constraint_failures=failed[route])
            continue
        if route=='D1':
            results[route]=dict(status='PASS',reasons=['冻结基准及共同剂量锚点复现通过'])
            continue
        def row(bps=10,tier='Raw',mode='regular',window='全期'):
            return matched[route,bps,tier,mode,'BIL_equal',window]
        primary=row()
        growth=primary['delta_to_D1_cagr']>=.003
        defense=(primary['delta_to_D1_cagr']>=0. and primary['mdd_improvement']>=.01
                 and primary['ES95_relative_improvement']>=.05)
        def direction(p):
            if growth or not defense:
                return p['delta_to_D1_cagr']>0.
            return (p['delta_to_D1_cagr']>=0. and p['mdd_improvement']>0. and p['ES95_relative_improvement']>0.)
        drop=influence[(influence.route==route)&(influence.bps==10)&(influence.comparison=='BIL_equal')&
                       influence.largest_positive_contribution]
        ci=boots[(boots.route==route)&(boots.bps==10)&(boots.tier=='Raw')&(boots['mode']=='regular')&
                 (boots.comparison=='BIL_equal')&(boots.window=='全期')&(boots.block==63)].set_index('metric')
        endpoints=['cagr_delta','mdd_improvement','es95_relative_improvement'] if defense and not growth else ['cagr_delta']
        failed_recession=recession[(recession.route==route)&recession.significant_harm].window.to_list()
        criteria=dict(primary=bool(growth or defense),cost20=bool(direction(row(bps=20))),
             two_segments=sum(direction(row(window=w)) for w in PERIODS)>=2,
             leaveout=len(drop)==2 and bool((drop.remaining_cagr_delta>0.).all()),
             both_delays=all(direction(row(mode=mode)) for mode in MODES[1:]),
             exante8=bool(direction(row(tier='ExAnte8'))),no_supported_recession_harm=not failed_recession)
        sign_confident=bool((ci.loc[endpoints,'ci_low']>0.).all())
        status=('PASS' if sign_confident else 'PROVISIONAL') if all(criteria.values()) else 'FAIL'
        names=dict(primary='10bp等波动收益及防御主门槛',cost20='20bp主要方向',two_segments='两段历史同向',
                   leaveout='最大贡献年份和事件剔除',both_delays='两类固定指令延迟',exante8='事前8%风险上限方向',
                   no_supported_recession_harm='冻结衰退窗口防御')
        reasons=[names[k]+'未通过' for k,x in criteria.items() if not x]
        if not sign_confident:
            reasons.append('主检验63日配对区块区间无法确认优势')
        results[route]=dict(status=status,objective='收益' if growth else '防御' if defense else '主目标均未达标',
                            stability_diagnostic='防御三项方向' if defense and not growth else '等波动年化收益方向',
                            criteria=criteria,reasons=reasons,recession_harm=failed_recession,
                            matched_cagr_delta=primary['delta_to_D1_cagr'],
                            matched_mdd_improvement=primary['mdd_improvement'],
                            matched_ES95_relative_improvement=primary['ES95_relative_improvement'])
    return results
