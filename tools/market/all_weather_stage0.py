"""Frozen ERC100-M4375 diagnostics. No Stage 1 candidates are executed here."""

import argparse
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import runpy
from unittest.mock import patch

import numpy as np
import pandas as pd

from tools.market import all_weather_leg_protection as leg
from tools.market import all_weather_p0_dynamic_tuning as tuning
from tools.market import all_weather_relative_strength as rv
from tools.market import all_weather_spy_benchmark as spy
from tools.market import all_weather_technical_signals as archive
from tools.market.all_weather_v21 import engine, metrics, pipe_a

BASE='ERC100-M4375'
VERSION='stage0@1.0.0'
ASSETS=(*engine.SYMBOLS,'BIL')
START,END='2008-06-02','2026-11-30'
PARAMS=replace(tuning.Params(),momentum=.4375)
ROOT=Path(__file__).resolve().parents[2]
REPORT=ROOT/'reports/research/all-weather-next-generation'
WINDOWS={
    '全期':(START,END),'早段':(START,'2015-12-31'),'中段':('2016-01-01','2020-12-31'),
    '后段':('2021-01-01',END),'金融危机':('2008-09-15','2009-03-09'),
    '2013利率冲击':('2013-05-22','2013-09-05'),'商品弱势':('2015-01-01','2016-02-11'),
    '2018调整':('2018-09-20','2018-12-24'),'疫情急跌':('2020-02-19','2020-03-23'),
    '疫情反弹':('2020-03-24','2020-08-31'),'2022股债双跌':('2022-01-01','2022-12-31'),
    '近期股票强势':('2023-01-01',END),
}
IDS={BASE:'1.2.0','SPY':'stage0-compare@1.0.0','60/40':'stage0-compare@1.0.0',
     'B0':'1.0.0','B3':'2.0.0','ERC':'stage0-compare@1.0.0','SPY10':'stage0-compare@1.0.0',
     'NO-ERC':VERSION,'NO-MOM':VERSION,'NO-RV10':VERSION,'NO-GOLD':VERSION,
     'NO-DBC-SIZING':VERSION,'NO-DBC':VERSION,'NO-MOM-RV10':VERSION,'DELAY1':VERSION}
KINDS={'NO-ERC':'底仓改用经典权重','NO-MOM':'基础动量置零','NO-RV10':'战术额度置零',
       'NO-GOLD':'关闭固定长债换黄金','NO-DBC-SIZING':'移除DBC仓位保护，保留增配门槛',
       'NO-DBC':'移除DBC保护和增配限制','NO-MOM-RV10':'同时关闭两层动量',
       'DELAY1':'原信号目标推迟一个常规开盘，以推迟后的前收盘重算份额'}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cash_weight(w):
    return np.r_[w,1.-np.sum(w)]


def panel_frame(m):
    data={'date':m.dates}
    for i,s in enumerate(ASSETS):
        values=m.closes[:,i] if i<5 else m.bill_close
        opens=m.opens[:,i] if i<5 else m.bill_open
        data[f'{s}_open_index']=opens/values[0]
        data[f'{s}_close_index']=values/values[0]
    return pd.DataFrame(data)


def from_normalized(path):
    f=pd.read_csv(path,float_precision='round_trip')
    dates=f.date.tolist()
    o=f[[f'{s}_open_index' for s in ASSETS]].to_numpy()
    c=f[[f'{s}_close_index' for s in ASSETS]].to_numpy()
    r=np.r_[np.zeros((1,6)),c[1:]/c[:-1]-1.]
    start=dates.index(START)
    assert dates==sorted(set(dates)) and dates[-1]==END and (o>0.).all() and (c>0.).all()
    clocks=tuple(t for t in range(start-1,len(dates)-1) if dates[t][:7]!=dates[t+1][:7])+(len(dates)-1,)
    m=engine.Market(dates,engine.SYMBOLS,o[:,:5],c[:,:5],np.log(c[:,:5]),r[:,:5],{},start,clocks,{},{},
                    o[:,5],c[:,5],r[:,5],np.r_[0,np.diff(np.array(dates,dtype='datetime64[D]')).astype(int)],{})
    for t in clocks:
        cov=pipe_a.estimate(m.returns,t)
        sign=np.sign(m.log_index[t-21]-m.log_index[t-210])
        m.base_targets[t]=pipe_a.target(cov,sign)
    return m


def books(m):
    original,states,_=tuning.build(m,{BASE:PARAMS})[BASE]
    def constant(case,w):
        return engine.Spec(case,case,{t:np.array(w) for t in m.month_ends},{'version':IDS[case]})
    result={BASE:original,'B0':constant('B0',archive.frozen.LEGACY),
            '60/40':constant('60/40',[.60,0,.40,0,0]),
            'B3':engine.Spec('B3','B3',m.base_targets,{})}
    equity_mix={t:.9*w+np.array([.10,0,0,0,0]) for t,w in original.targets.items()}
    result['SPY10']=leg.build_protected(m,'SPY10',equity_mix,{'MA':states},{'DBC':('MA',.50)})
    pure={t:pipe_a.target(pipe_a.estimate(m.returns,t),np.zeros(5),anchor=0.) for t in m.month_ends}
    result['ERC']=engine.Spec('ERC','仅全动态风险平价',pure,{})
    p={
        'NO-MOM':replace(PARAMS,momentum=0.),
        'NO-RV10':replace(PARAMS,rv_budget=0.),
        'NO-GOLD':replace(PARAMS,gold_shift=0.),
        'NO-DBC-SIZING':replace(PARAMS,dbc_cut=0.),
        'NO-MOM-RV10':replace(PARAMS,momentum=0.,rv_budget=0.),
    }
    result.update({k:s for k,(s,_,_) in tuning.build(m,p).items()})
    ranked=rv.observations(m,126)
    without_guard=tuning.build(m,{'no-rv':replace(PARAMS,rv_budget=0.,dbc_cut=0.)})['no-rv'][0]
    # The no-RV book still has pure ERC, base momentum and the fixed gold shift.
    clear=np.zeros_like(states)
    no_guard_book=rv.new_book(without_guard.targets,ranked,'relative_high_vol',PARAMS.rv_budget,clear)
    result['NO-DBC']=engine.Spec('NO-DBC','关闭两类DBC保护',no_guard_book,{})
    input_classic={}
    for t in m.month_ends:
        trend=np.sign(m.log_index[t-21]-m.log_index[t-210])
        w=archive.frozen.cap_weights(archive.frozen.LEGACY*(1.+PARAMS.momentum*trend))
        input_classic[t]=leg.stress.transfer(w,'TLT',{'GLD':1.},PARAMS.gold_shift)
    shifted=rv.new_book(input_classic,ranked,'relative_high_vol',PARAMS.rv_budget,states)
    result['NO-ERC']=leg.build_protected(m,'NO-ERC',shifted,{'MA':states},{'DBC':('MA',.50)})

    def delayed():
        queue=None
        def policy(ctx):
            nonlocal queue
            before=queue
            queue=original.policy(ctx)
            return np.zeros(5) if ctx.t==m.start-1 else before
        return replace(original,case='DELAY1',policy=policy)

    return result,states,delayed


def execution_audit(m, spec):
    orders, trades=[],[]
    original_fill=engine.fill

    def policy(ctx):
        w=spec.policy(ctx)
        if w is not None:
            orders.append((ctx.t,w.copy()))
        return w

    def fill(shares,cash,desired,opens,k,reserve_fee,short):
        result=original_fill(shares,cash,desired,opens,k,reserve_fee,short)
        trades.append((desired.copy(),result[0]-shares,opens.copy()))
        return result

    with patch.object(engine,'fill',fill):
        frame=engine.replay(m,replace(spec,policy=policy),10)
    executed=frame.loc[frame.signal_date.ne('')]
    assert len(executed)==len(trades)
    rows=[]
    for rec,(t,w),(target_shares,change,opens) in zip(executed.itertuples(),orders[:len(trades)],trades,strict=True):
        assert m.dates[t]==rec.signal_date and rec.t==t+1
        rows.append(dict(signal_date=rec.signal_date,execution_date=rec.date,
                 event='月末' if t in m.month_ends else 'DBC状态翻转',fee_total=rec.cost,
                 notional_total=rec.trade_notional,**{f'target_{s}':v for s,v in zip(ASSETS,cash_weight(w),strict=True)},
                 **{f'planned_shares_{s}':v for s,v in zip(ASSETS[:-1],target_shares,strict=True)},
                 **{f'filled_delta_shares_{s}':v for s,v in zip(ASSETS[:-1],change,strict=True)},
                 **{f'open_notional_{s}':v for s,v in zip(ASSETS[:-1],opens*change,strict=True)}))
    return frame,pd.DataFrame(rows)


def stats(m,runs):
    rows=[]
    for (k,b),frame in runs.items():
        for name,(start,end) in WINDOWS.items():
            mask=frame.date.between(start,end).to_numpy()
            r=metrics.returns(frame)[mask]
            full=frame.loc[mask]
            rf=m.cash_returns[full.t.to_numpy()]
            years=((pd.Timestamp(full.date.iloc[-1])-pd.Timestamp(full.date.iloc[0])).days+1)/365.2425
            p=metrics.risk_metrics(r,rf,years)
            eq=metrics.same_risk(r,metrics.returns(runs[BASE,b])[mask],rf,years)
            label=full.date.str[:7]
            month=pd.Series(1.+r,index=label).groupby(level=0).prod()-1.
            stock=pd.Series(1.+metrics.returns(runs['SPY',b])[mask],index=label).groupby(level=0).prod()-1.
            p.update(downside_deviation=float(np.sqrt(252*np.mean(np.minimum(r-rf,0.)**2))),
                     stock_weight=float(full.w_SPY.mean()),up_capture=spy.capture(month,stock,lambda x:x>0.)[0],
                     down_capture=spy.capture(month,stock,lambda x:x<0.)[0],turnover=float(full.turnover.sum()/years),
                     cost=float(full.cost.sum()),**eq)
            for n in (1,3,5):
                roll=np.expm1(pd.Series(np.log1p(r)).rolling(252*n).sum()/n).dropna()
                p.update({f'rolling_{n}y_worst':roll.min(),f'rolling_{n}y_median':roll.median()})
            rows.append(dict(case=k,version=IDS[k],bps=b,window=name,start=start,end=end,**p))
    return pd.DataFrame(rows)


def asset_attribution(frame,start_i,end_i):
    window=frame.iloc[start_i:end_i+1]
    prior=frame.nav.iloc[start_i-1] if start_i else engine.CAPITAL
    values=dict(zip(ASSETS,
                  np.r_[window[[f'pnl_{s}' for s in ASSETS[:-1]]].sum().to_numpy(),window.reserve_pnl.sum()]/prior,
                  strict=True))
    values['费用']=-window.cost.sum()/prior
    values['净收益']=frame.nav.iloc[end_i]/prior-1.
    assert abs(sum(v for k,v in values.items() if k!='净收益')-values['净收益'])<1e-10
    return values


def episodes(f):
    p=np.r_[engine.CAPITAL,f.nav]
    # Index zero is the capital mark before the first executable open.
    dates=['期初',*f.date.tolist()]
    peak,trough=0,0
    rows=[]
    for j in range(1,len(p)+1):
        recovered=j<len(p) and p[j]>=p[peak]
        if j==len(p) or recovered:
            if trough>peak:
                last=min(j,len(p)-1)
                rows.append(dict(peak=dates[peak],trough=dates[trough],recovered=dates[j] if recovered else '',
                            decline_sessions=trough-peak,underwater_sessions=last-peak,
                            recovery_sessions=j-trough if recovered else None,
                            drawdown=1.-p[trough]/p[peak],i0=peak,i1=trough-1))
            peak=trough=j
        elif p[j]<p[trough]:
            trough=j
    return pd.DataFrame(rows)


def opportunity(f,bench):
    r=metrics.returns(bench)
    candidate=metrics.returns(f)
    def rolling(x):
        return np.expm1(pd.Series(np.log1p(x)).rolling(126).sum())
    b,a=rolling(r),rolling(candidate)
    choices=(b-a).where(b>=.10).dropna().sort_values(ascending=False)
    free=np.ones(len(f),bool)
    rows=[]
    for ix,delta in choices.items():
        first=ix-125
        if not free[first:ix+1].all():
            continue
        free[first:ix+1]=False
        ours=asset_attribution(f,first,ix)
        # SPY benchmark deducts its own opening cost and has no reserve after first entry.
        ref_pnl=float(b[ix])
        ref_fee=0. if first else -float(bench.cost.iloc[0]/engine.CAPITAL)
        stock_gap=ref_pnl-ref_fee-ours['SPY']
        component={k:(stock_gap if k=='SPY' else ref_fee-ours[k] if k=='费用' else -ours[k])
                   for k in (*ASSETS,'费用')}
        assert abs(sum(component.values())-delta)<1e-10
        rows.append(dict(start=f.date.iloc[first],end=f.date.iloc[ix],spy=ref_pnl,
                         candidate=ours['净收益'],gap=delta,average_stock=f.w_SPY.iloc[first:ix+1].mean(),**component))
        if len(rows)==5:
            break
    return pd.DataFrame(rows)


def regimes(m,run):
    r=np.c_[m.returns,m.cash_returns]
    roll=pd.DataFrame(np.log1p(r)).rolling(63).sum().shift(1)
    for t in range(m.start,len(m.dates)):
        eq,lt,mid,gold,com,bill=roll.iloc[t]
        state=('股债同跌' if eq<0. and .6*lt+.4*mid<0. else
               '股弱债强' if eq<0. else '股强债弱' if .6*lt+.4*mid<0. else '股债同强')
        yield dict(date=m.dates[t],state=state,**dict(zip(ASSETS,r[t],strict=True)))


def protection_episodes(f,off,states,m):
    state=states[m.start-1:-1,4]
    starts=np.flatnonzero(np.r_[True,state[1:]!=state[:-1]])
    rows=[]
    for i,j in zip(starts,np.r_[starts[1:]-1,len(f)-1],strict=True):
        x=asset_attribution(f,i,j)['净收益']
        y=asset_attribution(off,i,j)['净收益']
        rows.append(dict(state='保护' if state[i] else '恢复或正常',start=f.date.iloc[i],end=f.date.iloc[j],
                         sessions=j-i+1,with_protection=x,without_protection=y,increment=x-y))
    return pd.DataFrame(rows)


def signal_support(m, frame):
    # Counts use visible observations only. Every uninterrupted qualifying run is one event.
    ret=m.returns
    gold_bond=m.log_index[:,3]-m.log_index[:,1]
    rel=np.expm1(gold_bond[np.array(m.month_ends)]-gold_bond[np.array(m.month_ends)-63])
    realized=pd.DataFrame(metrics.returns(frame))
    ratio=realized.rolling(20).std()[0]/realized.rolling(252).std()[0]
    sync=pd.DataFrame(np.log1p(ret)).rolling(5).sum().iloc[m.start:]
    dates_live=frame.date.tolist()
    q=frame.nav.to_numpy()
    dd=1.-q/np.maximum.accumulate(np.r_[engine.CAPITAL,q])[1:]
    daily=pd.DataFrame(ret)
    correlations=pd.concat([daily[0].rolling(63).corr(daily[i]) for i in range(1,5)],axis=1).mean(axis=1)
    cutoff=correlations.rolling(252,min_periods=126).quantile(.75).shift(1)
    eligible_corr=correlations.iloc[m.start:].ge(cutoff.iloc[m.start:]).to_numpy()
    down_days=np.array([(ret[t-62:t+1,0]<0).sum() for t in m.month_ends])
    masks=[(f'金债63日相对>{threshold:g}',rel>threshold,[m.dates[t] for t in m.month_ends])
           for threshold in (0.,.02,.04)]
    masks += [(f'金债63日相对<-{threshold:g}',rel<-threshold,[m.dates[t] for t in m.month_ends])
              for threshold in (0.,.02,.04)]
    for threshold in (1.15,1.25,1.35):
        flags=ratio.ge(threshold).to_numpy()&(sync.lt(0.).sum(axis=1).to_numpy()>=4)
        masks.append((f'波动比≥{threshold:g}且五日四腿下跌',flags,dates_live))
        masks.append((f'波动比≥{threshold:g}',ratio.ge(threshold).to_numpy(),dates_live))
    masks += [
        ('组合回撤≥8%',dd>=.08,dates_live),('股票与其余腿平均相关性≥历史75分位',eligible_corr,dates_live),
        ('波动比<1.05且下跌腿少于三条',ratio.lt(1.05).to_numpy()&(sync.lt(0.).sum(axis=1).to_numpy()<3),dates_live),
        ('63日股票下跌样本至少15日',down_days>=15,[m.dates[t] for t in m.month_ends]),
    ]
    rows=[]
    index={d:t for t,d in enumerate(m.dates)}
    for name,flag,dates in masks:
        for side,active in [('条件成立',flag),('条件未成立',~flag)]:
            cut=np.flatnonzero(active&~np.r_[False,active[:-1]])
            stop=np.flatnonzero(active&~np.r_[active[1:],False])
            merged=sum(i==0 or index[dates[t]]-index[dates[stop[i-1]]]>10 for i,t in enumerate(cut))
            counts=pd.Series([dates[i][:4] for i in cut],dtype=str).value_counts().sort_index()
            rows.append(dict(signal=name,side=side,observations=int(active.sum()),events=len(cut),gap10_groups=merged,
                             years=len(counts),events_per_year=json.dumps(counts.to_dict())))
    return pd.DataFrame(rows)


def diagnostics(m,runs,states,targets,orders):
    base=runs[BASE,10]
    dd=episodes(base)
    selected=pd.concat([dd.nlargest(5,'drawdown'),dd.nlargest(3,'underwater_sessions')]).drop_duplicates('peak')
    bursts=[]
    for row in selected.itertuples():
        bursts.append(dict(peak=row.peak,trough=row.trough,recovered=row.recovered,
                           depth=row.drawdown,underwater_sessions=row.underwater_sessions,
                           **asset_attribution(base,row.i0,row.i1)))
    daily=pd.DataFrame(regimes(m,base))
    observed=[]
    for name,g in daily.groupby('state',sort=True):
        loc=g.index.to_numpy()
        for a in ASSETS:
            mask=g.SPY<0.
            now=g.loc[mask,a]
            vals=base.loc[loc,'pnl_'+a if a!='BIL' else 'reserve_pnl'].to_numpy()
            prior=np.r_[engine.CAPITAL,base.nav.to_numpy()[:-1]][loc]
            observed.append(dict(state=name,asset=a,n=len(g),independent_runs=int((daily.state.eq(name)&
                       daily.state.shift().ne(name)).sum()),stock_down_days=int(mask.sum()),
                       stock_down_avg=now.mean(),stock_down_win=(now>0.).mean(),average_pnl_bp=float(np.mean(vals/prior)*10000)))
    # Parameter support is measured on observed month-end inputs before proposing Stage 1 thresholds.
    rv_obs=rv.observations(m,126)
    tdata=[]
    for t in m.month_ends:
        excess,vol,rank,vrank,_=rv_obs[t]
        chosen=rv.candidates(rv_obs[t],'relative_high_vol')
        chosen[4]&=not states[t,4]
        for i,a in enumerate(ASSETS[:-1]):
            tdata.append(dict(date=m.dates[t],asset=a,trend=np.sign(m.log_index[t-21,i]-m.log_index[t-210,i]),
                               score_126=excess[i],vol_63=vol[i],return_rank=rank[i],vol_rank=vrank[i],
                               qualify_rv=chosen[i],guard=bool(i==4 and states[t,4])))
    returns=pd.DataFrame({k:metrics.returns(runs[k,10]) for k in (BASE,'NO-MOM','NO-RV10','NO-MOM-RV10')})
    returns['interaction']=returns[BASE]-returns['NO-MOM']-returns['NO-RV10']+returns['NO-MOM-RV10']
    returns['date']=base.date
    return {'drawdown_episodes':dd,'drawdown_attribution':pd.DataFrame(bursts),
            'opportunity':opportunity(base,runs['SPY',10]),'regime_protection':pd.DataFrame(observed),
            'regimes_daily':daily,'trigger_panel':pd.DataFrame(tdata),'momentum_rv_interaction':returns,
            'guard_episodes':protection_episodes(base,runs['NO-DBC-SIZING',10],states,m),
            'signal_support':signal_support(m,base)}


def with_benchmark_fields(m,f):
    # Adapt the reference buy-and-hold ledger to the shared metric inputs.
    if 'w_SPY' in f:
        return f
    return f.assign(w_SPY=1.,w_TLT=0.,w_IEF=0.,w_GLD=0.,w_DBC=0.,cash=0.)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--panel',type=Path)
    parser.add_argument('--out',type=Path,default=REPORT/'stage0')
    args=parser.parse_args()
    out=args.out
    out.mkdir(parents=True,exist_ok=True)
    local=not args.panel
    archived=archive.OUT.parent/'p0_rv10_dynamic_neighbours_v1_2_0'
    if local:
        reference,_=engine.load_market()
        m,source=runpy.run_path(str(archive.COURSE))['market'](reference)
        panel=out/'normalized_total_return_panel.csv.gz'
        panel_frame(m).to_csv(panel,index=False,float_format='%.17g',
                              compression={'method':'gzip','mtime':0})
        files={k:source['files'][k+'.json']['sha256'] for k in ASSETS}
        cmp=pd.read_csv(archived/'comparison.csv').query("case==@BASE and window=='full'")
        cols=['bps','cagr','max_drawdown','volatility','sharpe','calmar']
        expected=cmp[cols].to_dict(orient='records')
        frozen=pd.read_csv(archived/'monthly_targets.csv').query('case==@BASE').set_index('date')
        frozen.to_csv(out/'frozen_monthly_target_reference.csv')
        refs={'archived_comparison_sha256':digest(archived/'comparison.csv'),
              'archived_protocol_sha256':digest(archived/'protocol.json'),
              'vendor_sha256':files,'expected':expected}
    else:
        panel=args.panel
        m=from_normalized(panel)
        refs=json.loads((panel.parent/'protocol.json').read_bytes())['frozen']
        frozen=pd.read_csv(panel.parent/'frozen_monthly_target_reference.csv').set_index('date')
    receipts={k:digest(ROOT/k) for k in ('tools/market/all_weather_stage0.py',
                'tools/market/all_weather_v21/engine.py','tools/market/all_weather_p0_dynamic_tuning.py',
                'tools/market/all_weather_leg_protection.py','tools/market/all_weather_relative_strength.py')}
    protocol=dict(research_version=VERSION,ids=IDS,ablation=KINDS,start=START,end=END,fees_bp=engine.COSTS,
                  params=asdict(PARAMS),equity=engine.CAPITAL,tickers=ASSETS,windows=WINDOWS,code_sha256=receipts,
                  data_sha256=digest(panel),frozen=refs,monthly_sessions=len(m.month_ends),
                  clock='美东常规收盘观察，下一常规开盘，延迟组另延一个交易日',holdout='所有历史均已见')
    archive.write_json(out/'protocol.json',protocol)
    candidates,states,delay=books(m)
    baseline,orders=execution_audit(m,candidates[BASE])
    target=pd.DataFrame([dict(date=m.dates[t],**dict(zip(ASSETS,cash_weight(w*(1.-.5*states[t]*[0,0,0,0,1])),strict=True)))
                         for t,w in candidates[BASE].targets.items()]).set_index('date')
    np.testing.assert_allclose(target,frozen[list(ASSETS)],atol=2e-11,rtol=0.)
    runs={(BASE,10):baseline}
    for b in engine.COSTS:
        runs['SPY',b]=with_benchmark_fields(m,spy.buy_hold(m,b))
        for k,s in candidates.items():
            if (k,b) not in runs:
                runs[k,b]=engine.replay(m,s,b)
        runs['DELAY1',b]=engine.replay(m,delay(),b)
    scores=stats(m,runs)
    check=scores.query("case==@BASE and window=='全期'").set_index('bps')
    for row in refs['expected']:
        for field in ('cagr','max_drawdown','volatility','sharpe','calmar'):
            np.testing.assert_allclose(check.loc[row['bps'],field],row[field],atol=2e-11,rtol=0.)
    expected_spy=[.11369306968428856,.5069909683389425]
    expected_mix=[.08238920206913966,.30664979351421573]
    for k,expected_vals in [('SPY',expected_spy),('60/40',expected_mix)]:
        actual=scores.query("case==@k and window=='全期' and bps==10")
        np.testing.assert_allclose(actual[['cagr','max_drawdown']].iloc[0],expected_vals,atol=2e-11,rtol=0.)
    baseline['w_BIL']=baseline.cash/baseline.nav
    actual=baseline[[f'w_{k}' for k in ASSETS]].to_numpy()
    risk=[]
    for t,w in zip(baseline.t,actual,strict=True):
        cov=np.cov(np.c_[m.returns,m.cash_returns][t-209:t+1],rowvar=False)
        x=cov@w
        risk.append(w*x/(w@x))
    for i,s in enumerate(ASSETS):
        baseline[f'rc_{s}']=np.array(risk)[:,i]
    end_dates=np.array(m.month_ends)
    post=[]
    for t in baseline.t:
        month=end_dates[np.searchsorted(end_dates,t,side='right')-1]
        w=candidates[BASE].targets[month].copy()
        if states[t,4]:
            w[4]*=.5
        post.append(cash_weight(w))
    for i,s in enumerate(ASSETS):
        baseline[f'close_policy_target_{s}']=np.asarray(post)[:,i]
    np.testing.assert_allclose(np.sum(risk,axis=1),1.,atol=1e-11)
    c=scores.query("window=='全期' and bps==10").copy()
    c['pareto_cagr_dd']=[not ((c.cagr>u.cagr+1e-12)&(c.max_drawdown<=u.max_drawdown+1e-12) |
                             (c.cagr>=u.cagr-1e-12)&(c.max_drawdown<u.max_drawdown-1e-12)).any()
                          for u in c.itertuples()]
    confidence=[]
    for k in (*KINDS,'SPY10'):
        for b in (10,20):
            test=metrics.bootstrap(runs[k,b],runs[BASE,b],m,START,END,b,63)
            confidence.append(dict(case=k,**test))
    tables={'comparison':scores,'strategy_frontier':c,'bootstrap':pd.DataFrame(confidence),
            'monthly_targets':target.reset_index(),'orders_fills':orders,
            **diagnostics(m,runs,states,target,orders)}
    for name,table in tables.items():
        table.to_csv(out/f'{name}.csv',index=False,encoding='utf-8-sig',float_format='%.14g')
    baseline.to_csv(out/'baseline_daily_ledger.csv.gz',index=False,float_format='%.17g',
                    compression={'method':'gzip','mtime':0})
    paths=pd.DataFrame({'date':baseline.date,**{f'{k}_{b}bp':f.nav for (k,b),f in runs.items()}})
    paths.to_csv(out/'all_variants_daily_nav.csv.gz',index=False,float_format='%.17g',
                 compression={'method':'gzip','mtime':0})
    print(f'{len(baseline)} sessions, {len(orders)} audited orders, {len(scores)} comparison rows: {out}')


if __name__=='__main__':
    main()
