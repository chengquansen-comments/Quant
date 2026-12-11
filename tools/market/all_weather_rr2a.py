"""RR-2A research replay. Replace only the input risk matrix of frozen ERC."""
from argparse import ArgumentParser
from dataclasses import replace
import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market import all_weather_dest0 as archive
from tools.market import all_weather_dest1 as execution
from tools.market.all_weather_stage1r import capture,csv,js,s,sha,years
from tools.market.all_weather_stage1r_recovery import risk_matched
from tools.market.all_weather_v21 import engine,metrics,pipe_a


ROOT=archive.ROOT
PARENT=ROOT/'reports/research/all-weather-return-risk-allocation'
OUT=PARENT/'rr-2a'
PIN='17e4cc2c795a2ba4b32fbf37da75d3cd4456408c'
PREREG='6fa5da1177184035cf98099311863a74129f1f42'
ASSETS=archive.ASSETS
FEES=(5,10,20)
MODES=execution.MODES
MAIN=('A0','A1','A2','A3','A4')
BUDGET=archive.RP.BUDGET
P=s.old.PARAMS
SIMPLE=('STATIC','ERC','TREND')


def read_json(path):
    return json.loads(path.read_text('utf8'))


def previous(out):
    manifest=read_json(PARENT/'manifest.sha256.json')['files']
    picked=('baseline_reproduction.json','prediction_verdict.json','walk_forward_predictions.csv',
            'prior_inventory_receipt.json','protocol.json','forecast_comparison.csv','marginal_efficiency_forecast.csv')
    for n in picked:
        assert sha(PARENT/n)==manifest[n],n
    p=read_json(PARENT/'protocol.json')
    assert 'hist252_sortino' in p['models']['I5'] and '12' in p['models']['E4']
    f=pd.read_csv(PARENT/'walk_forward_predictions.csv')
    z=f[f.mature&f.delay.eq(0)&f.horizon.eq(63)&f.asset.ne('Equity50')]
    e={k:float(((z[k]-z.realized_excess)**2).mean()) for k in ('E1','I3','I5')}
    ic=z.groupby('origin')[['I3','I5','realized_excess']].apply(lambda w:w.rank().corr().iloc[-1,:2]).mean()
    verdict=read_json(PARENT/'prediction_verdict.json')
    np.testing.assert_allclose([1-e['I5']/e['E1'],1-e['I5']/e['I3'],ic['I5'],ic['I5']-ic['I3']],
        [verdict[k] for k in ('I5_MSE_gain_vs_E1','I5_MSE_gain_vs_I3','I5_mean_rank_IC','I5_rank_IC_edge_vs_I3')],
        rtol=0.,atol=2e-13)
    assert z.origin.nunique()==128 and z[z.nonoverlap].origin.nunique()==39 and verdict['candidate'] is None
    csv(out/'overlap_audit.csv',[
        dict(source='AW-RR@1.1.0',records=len(z),overlap='成熟收益预测、资产评价及固定1pp，无正式动态净值',
            decision='独立核验I5/E4定义及I5主负面裁决',evidence=PIN),
        dict(source='v2.1管线A',records=8,overlap='既有EWMA、长短混合、Ledoit–Wolf；旧50%静态锚',
            decision='复用风险算法，冻结ERC100其余层后做独立配置比较',evidence='tools/market/all_weather_v21/pipe_a.py'),
        dict(source='DEST-1',records=4,overlap='同节点固定金债转移比较及统一费用',
            decision='复用D1金债、成交、现金及两种延迟',evidence='a04d29897a86bad67915e8706b3e608f88fd88d5')])
    return dict(status='PASS',source=PIN,source_files={n:manifest[n] for n in picked},independent_forecast_intervals=39,
                paired_monthly_origins=128,I5_vs_E1=1.-e['I5']/e['E1'],I5_vs_I3=1.-e['I5']/e['I3'],
                I5_IC=ic['I5'],I3_IC=ic['I3'],prior_I5_candidate=None)


def covariance(m,t,method,q):
    if method=='downside':
        n=int(q)
        loss=np.minimum(m.returns[t-n+1:t+1]-m.cash_returns[t-n+1:t+1,None],0.)
        result=pipe_a.diagonal_shrink((loss.T@loss)/len(loss))
    elif method=='ledoit_wolf':
        result=pipe_a.ledoit_wolf(m.returns[t-int(q)+1:t+1])
    else:
        result=pipe_a.estimate(m.returns,t,method,q)
    np.testing.assert_allclose(result,result.T,rtol=0.,atol=1e-16)
    assert np.linalg.eigvalsh(result)[0]>0.
    return result


def configuration(p):
    defs=dict(p['variants'])
    for k,q in p['neighbor'].items():
        original=defs[k]
        defs[k+'-N']=dict(original,parameter=q,version='rr2a-'+k.lower()+'-neighbor@1.0.0',
                         label=original['label']+'（邻域）')
    return defs


def fixed(m,k,q):
    return engine.Spec(k,k,{t:np.asarray(q) for t in m.month_ends},{'version':f'rr2a-{k.lower()}@1.0.0'})


def targets(m,definitions,guard,a0=None):
    rv=s.rv.observations(m,126)
    erc=archive.RP
    base={}
    stage=[]
    specs={}
    cores={}
    for k,p in definitions.items():
        cores[k]={}
        for t in m.month_ends:
            cov=covariance(m,t,p['method'],p['parameter'])
            pure=erc.risk_parity(cov)
            clipped=erc.cap_weights(pure)
            cores[k][t]=clipped
            base[k,t]=pure,cov
    cores['TREND']={t:erc.LEGACY.copy() for t in m.month_ends}
    for k,core in cores.items():
        post={}
        for t,q in core.items():
            sign=np.sign(m.log_index[t-21]-m.log_index[t-210])
            tilted=erc.cap_weights(q*(1.+P.momentum*sign))
            post[t]=s.leg.stress.transfer(tilted,'TLT',{'GLD':1.},P.gold_shift)
        layer=s.rv.new_book(post,rv,'relative_high_vol',P.rv_budget,guard)
        if k=='A0' and a0 is not None:
            for t in m.month_ends:
                np.testing.assert_allclose(layer[t],a0.targets[t],rtol=0.,atol=2e-14)
        spec=s.leg.build_protected(m,k,layer,{'MA':guard},{'DBC':('MA',P.dbc_cut)})
        specs[k]=replace(spec,params={'version':definitions.get(k,{'version':'rr2a-trend@1.0.0'})['version']})
        if k not in definitions:
            continue
        for t,w in layer.items():
            a=w.copy()
            a[4]*=1.-P.dbc_cut*guard[t,4]
            assert (np.bincount(s.leg.GROUP,weights=w)<=s.leg.CAPS+1e-10).all()
            pure,cov=base[k,t]
            dot=a*(cov@a)
            clipped=core[t]*(cov@core[t])
            norm=dot/dot.sum()
            before_cap=pure*(cov@pure)
            np.testing.assert_allclose(before_cap/before_cap.sum(),BUDGET,atol=2e-9,rtol=0.)
            stage.extend(dict(route=k,signal_date=m.dates[t],asset=key,budget=BUDGET[j],
                unconstrained_ERC=pure[j],core_capital=core[t][j],affected_tactical_target=w[j],target_after_DBC=a[j],
                core_risk_share=clipped[j]/clipped.sum(),allocated_risk_share=norm[j],
                risk_measure='co-shortfall' if definitions[k]['method']=='downside' else 'volatility variance',
                cash_after_DBC=1.-a.sum()) for j,key in enumerate(ASSETS[:-1]))
    specs['STATIC']=fixed(m,'STATIC',erc.LEGACY)
    specs['ERC']=engine.Spec('ERC','冻结的纯风险配置',cores['A0'],{'version':'rr2a-erc-control@1.0.0'})
    return specs,cores,stage


def prefix_test(m,guard,config,specs):
    rows=[]
    for date in ('2009-03-12','2018-02-06','2022-06-14','2025-04-09'):
        end=m.dates.index(date)+1
        fields=('dates','opens','closes','log_index','returns','bill_open','bill_close','cash_returns','elapsed')
        cut=replace(m,**{k:getattr(m,k)[:end] for k in fields},month_ends=[t for t in m.month_ends if t<end])
        short_guard=s.tuning.protections(cut.log_index,P.dbc_ma)
        np.testing.assert_array_equal(guard[:end],short_guard)
        rerun,_,_=targets(cut,config,short_guard)
        for k in MAIN:
            for t in cut.month_ends:
                np.testing.assert_allclose(rerun[k].targets[t],specs[k].targets[t],atol=2e-14,rtol=0.)
            row,_=s.replay(cut,rerun[k],10)
            actual=s.replay(m,specs[k],10)[0].nav.to_numpy()[:len(row)]
            np.testing.assert_allclose(row.nav,actual,atol=2e-7,rtol=0.)
            rows.append(dict(route=k,cutoff=date,signals=len(cut.month_ends),nav_max_error=np.max(abs(row.nav-actual))))
    return rows


def run_paths(m,specs,anchor,archived):
    ledgers={}
    orders={}
    audits=[]
    exante=[]
    for k,spec in specs.items():
        for b in (FEES if k in (*MAIN,*SIMPLE) else (10,)):
            a,o=anchor[b] if k=='A0' else s.replay(m,spec,b,audit=True)
            bundles=[('Raw',a,o)]
            if k in (*MAIN,*SIMPLE):
                g,tx=risk_matched(m,spec,a,b,'regular')
                bundles.append(('ExAnte8',g,tx))
                vol=s.series_from_frame(a,m)*np.sqrt(252.)
                for t in m.month_ends:
                    exante.append(dict(route=k,bps=b,date=m.dates[t],visible_vol=vol[t],
                         capital_scale=min(1.,.08/vol[t]) if np.isfinite(vol[t]) and vol[t]>0. else 1.))
            for scope,f,pkt in bundles:
                extra=[('regular',f,pkt)]
                if k in (*MAIN,*SIMPLE):
                    signals=execution.timeline(m,f,pkt)
                    extra.extend((mode,*execution.delayed(m,signals,k,b,mode)) for mode in MODES[1:])
                for mode,g,ticket in extra:
                    tag=(k,b,scope,mode)
                    ledgers[tag]=g
                    orders[tag]=ticket
                    a0=execution.check_ledger(m,g,ticket,b,k,mode)
                    audits.append(dict(tier=scope,orders=len(ticket),**a0))
    for b in FEES:
        f=s.spy.buy_hold(m,b)
        np.testing.assert_allclose(f.nav,archived[f'SPY_{b}_0'],rtol=0.,atol=2e-7)
        f=s.old.with_benchmark_fields(m,f).assign(w_BIL=0.,reserve_pnl=0.,signal_date='')
        f.loc[0,'reserve_pnl']=engine.CAPITAL*(m.bill_open[m.start]/m.bill_close[m.start-1]-1.)
        prior=np.r_[engine.CAPITAL,f.nav.to_numpy()[:-1]]
        f['pnl_SPY']=f.nav-prior+f.cost-f.reserve_pnl
        for key in ASSETS[1:-1]:
            f['pnl_'+key]=0.
        f.loc[0,'signal_date']=m.dates[m.start-1]
        tag=('SPY',b,'Raw','regular')
        ledgers[tag]=f
        ord0=dict(case='SPY',bps=b,signal_date=m.dates[m.start-1],execution_date=m.dates[m.start],transaction=True,
                  cost=f.cost.iloc[0],notional=f.turnover.iloc[0]*engine.CAPITAL,
                  **{f'target_{name}':float(name=='SPY') for name in ASSETS},
                  **{f'shares_delta_{name}':f.nav.iloc[0]/m.closes[m.start,0] if name=='SPY' else 0. for name in ASSETS[:-1]})
        orders[tag]=[ord0]
        audits.append(dict(tier='Raw',orders=1,**execution.check_ledger(m,f,[ord0],b,'SPY','regular')))
    return ledgers,orders,audits,exante


def matched(m,ledgers,orders):
    rows=[]
    for k in MAIN:
        f=ledgers[k,10,'Raw','regular']
        for scope in ('hindsight','prior_2015'):
            sample=f if scope=='hindsight' else f[f.date.le('2015-12-31')]
            w=sample[['w_'+j for j in ASSETS]].mean().to_numpy()
            risky=w[:-1]/(1.-w[-1])
            cap=scope=='hindsight'
            name=('STATIC-MATCH-' if cap else 'STATIC-WF-')+k
            q=w[:-1]
            k_low,k_high=0.,min(1.,float(np.min(s.leg.CAPS/np.bincount(s.leg.GROUP,weights=risky))))
            assert q.sum()<=k_high+1e-10
            if cap:
                for _ in range(16):
                    mid=(k_low+k_high)*.5
                    track,_=s.replay(m,fixed(m,name,risky*mid),10)
                    if (track.cash/track.nav).mean()>w[-1]:
                        k_low=mid
                    else:
                        k_high=mid
                q=risky*(k_low+k_high)*.5
            targets={t:(q if cap or m.dates[t]>='2015-12-31' else archive.RP.LEGACY) for t in m.month_ends}
            spec=engine.Spec(name,name,targets,{'version':'rr2a-static-exposure-control@1.0.0'})
            a,o=s.replay(m,spec,10,audit=True)
            tag=(name,10,'Raw','regular')
            ledgers[tag],orders[tag]=a,o
            execution.check_ledger(m,a,o,10,name,'regular')
            window=np.ones(len(f),bool) if cap else f.date.gt('2015-12-31').to_numpy()
            for v in ASSETS:
                expected=f.loc[window,'w_'+v].mean()
                observed=a.loc[window,'w_'+v].mean()
                rows.append(dict(route=k,control=name,scope=scope,asset=v,fit_weight=w[ASSETS.index(v)],
                      candidate_actual=expected,control_actual=observed,actual_residual=observed-expected,
                      candidate_ann_vol=metrics.returns(f)[window].std(ddof=1)*np.sqrt(252.),
                      control_ann_vol=metrics.returns(a)[window].std(ddof=1)*np.sqrt(252.)))
    return rows


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=OUT)
    parser.add_argument('--phase',choices=('audit','research','report'),default='research')
    args=parser.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    if args.phase=='report':
        from tools.market import all_weather_rr2a_report as report
        report.render(out)
        return
    p=read_json(OUT/'protocol.json')
    prior=previous(out)
    m,base,guard,current,shade=s.frozen()
    orig,stage,receipt,_=archive.inputs()
    proofs,checks=archive.replay_existing(m,{'D1':base},orig,stage,receipt)
    anchor={b:(f,t.to_dict('records')) for (_,b),(f,t) in proofs.items()}
    ref=anchor[10][0]
    spy=s.spy.buy_hold(m,10)
    metrics0=metrics.risk_metrics(metrics.returns(ref),m.cash_returns[m.start:],years(ref.date))
    benchmark=metrics.cagr(metrics.returns(spy),years(ref.date))
    assert len(ref)==p['sessions'] and len(m.month_ends)==223
    np.testing.assert_allclose([metrics0['cagr'],metrics0['max_drawdown'],benchmark], [.074406337849,.157747603496,.113693069684],atol=1e-12,rtol=0.)
    js(out/'baseline_reproduction.json',dict(status='PASS',baseline=p['baseline'],period=p['history'],
           sessions=len(ref),targets=len(m.month_ends),legacy=prior,checks=checks,primary=metrics0|capture(ref,spy),
           same_scope_SPY_CAGR=benchmark,level_2_CAGR=metrics0['cagr']+.01))
    inputs=s.FROZEN/'normalized_total_return_panel.csv.gz'
    assert s.old.digest(inputs)==current['data_sha256']
    js(out/'data_manifest.json',dict(source_sha256=sha(inputs),source_repo_commit=PIN,calendar='XNYS',assets=ASSETS,
        warmup_sessions=m.start,training_history_span=[m.dates[0],m.dates[-1]],window=p['history'],
        source_file=inputs.relative_to(ROOT).as_posix(),cash='原BIL开收盘计息、费用、份额与持仓漂移',
        visibility='已归档归一化总回报。全部区间曾用于历史研究，推断阶段不构成真正前瞻或未见留出。'))
    print('RR0/RR1 frozen evidence and A0 5/10/20bp verified',flush=True)
    if args.phase=='audit':
        return
    config=configuration(p)
    specs,cores,stages=targets(m,config,guard,base)
    csv(out/'experiment_matrix.csv',[dict(route=k,**v) for k,v in config.items()]+[
        dict(route=k,label=v.description,version=v.params.get('version')) for k,v in specs.items() if k not in config])
    csv(out/'monthly_budget_and_targets.csv',stages)
    csv(out/'prefix_checks.csv',prefix_test(m,guard,config,specs))
    ledgers,orders,audits,forecast=run_paths(m,specs,anchor,stage)
    csv(out/'ledger_checks.csv',audits)
    csv(out/'exante_risk_schedule.csv',forecast)
    csv(out/'static_exposure_matching.csv',matched(m,ledgers,orders))
    print('RR-2A real positions, fees, controls and prefix tests finished',len(ledgers),flush=True)
    from tools.market import all_weather_rr2a_analysis as analysis
    analysis.evaluate(out,m,ledgers,orders,config,cores)
    print('RR-2A risk calibration, attribution, robustness and verdict finished',flush=True)


if __name__=='__main__':
    main()
