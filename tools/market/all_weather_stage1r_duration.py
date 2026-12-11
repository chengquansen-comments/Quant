"""Fixed annual walk-forward tests for DGS10 and DFII10. No portfolio allocation."""
import numpy as np
import pandas as pd

from tools.market import all_weather_macro_inputs as inputs
from tools.market.all_weather_macro_risk import logit
from tools.market.all_weather_stage1_evidence import events
from tools.market.all_weather_stage1r import DUR, PIN, PRIOR_MAC, csv, js, load_audited, md, s, sha

VERSION = 'R8-DURATION-DIAG@1.0.0'
PRICE = ['TLT21', 'TLT_IEF21', 'TLT_BIL21', 'TLT_VOL63']
RATE = ['DGS10_BP21', 'DFII10_BP21']
MODELS = {'N': [], 'P': PRICE, 'P-NOM': PRICE + RATE[:1],
          'P-REAL': PRICE + RATE[1:], 'P-BOTH': PRICE + RATE}
ASSETS = ['SPY', 'TLT', 'IEF', 'GLD', 'DBC', 'BIL']
SECTIONS = {k:v for k,v in s.W.items() if k in ('早段', '中段', '后段')}


def panel(m, h):
    closes = np.c_[m.closes, m.bill_close]
    opens = np.c_[m.opens, m.bill_open]
    values = pd.DataFrame(closes, columns=ASSETS)
    lag = values / values.shift(21)
    n = len(values) - h
    f = pd.DataFrame(index=values.index)
    f['date'] = m.dates
    f['TLT21'] = lag.TLT - 1.
    f['TLT_IEF21'] = lag.TLT - lag.IEF
    f['TLT_BIL21'] = lag.TLT - lag.BIL
    f['TLT_VOL63'] = values.TLT.pct_change().rolling(63).std() * np.sqrt(252.)
    f['first_market'] = f.date.shift(-1)
    f['label_matures'] = f.date.shift(-h)
    f.loc[:n-1, ASSETS] = closes[h:] / opens[1:n+1] - 1.
    f['Y1'] = f.TLT - f.IEF
    f['Y2'] = f.TLT - f.BIL
    f['Y3'] = f.Y1.lt(0).where(f.Y1.notna()).astype(float)
    path = np.lib.stride_tricks.sliding_window_view(closes[1:, 1], h)
    path = np.c_[opens[1:n+1, 1], path]
    f.loc[:n-1, 'TLT_drawdown'] = (1. - path / np.maximum.accumulate(path, axis=1)).max(axis=1)
    moves = path[:, 1:] / path[:, :-1] - 1.
    tail_days = max(1, int(np.ceil(.05*h)))
    f.loc[:n-1, 'TLT_es95'] = -np.sort(moves, axis=1)[:, :tail_days].mean(axis=1)
    return f


def ridge(a, y, b):
    mu = a.mean(axis=0)
    sd = a.std(axis=0)
    keep = sd > 1e-12
    a, b = ((z[:, keep] - mu[keep])/sd[keep] for z in (a, b))
    cent = y.mean()
    coef = np.linalg.solve(a.T@a + np.eye(a.shape[1]), a.T@(y-cent))
    return b@coef + cent, a@coef + cent


def predictive(f, h, extra, remove=False):
    valid = f[PRICE + RATE + ['Y1']].notna().all(axis=1) & f.date.ge(s.old.START)
    indices = np.flatnonzero(valid)
    years = f.date.str[:4].to_numpy()
    date = f.date.to_numpy()
    matures = f.label_matures.to_numpy()
    frames, coverage = [], []
    y = f[['Y1', 'Y2', 'Y3']].to_numpy()
    for year in sorted(set(years[indices])):
        a = np.flatnonzero(years == year)[0]
        train = indices[indices + h < a]
        if remove:
            overlaps = (date[train] <= '2022-12-31') & (matures[train] >= '2022-01-01')
            train = train[~overlaps]
        test = indices[years[indices] == year]
        enough = bool(len(train) >= 1200 and pd.Timestamp(date[a]) >=
                      pd.Timestamp(date[train[0]]) + pd.DateOffset(years=5))
        coverage.append(dict(horizon=h, info_delay=extra, omit_2022_training=remove, fold=year,
                             n_train=len(train), n_test=len(test), usable=enough,
                             last_label=matures[train[-1]] if len(train) else ''))
        if not enough:
            continue
        assert max(train) + h < a
        for name, cols in MODELS.items():
            buffer = f.loc[test, ['date', 'first_market', 'label_matures', 'Y1', 'Y2', 'Y3',
                                  'TLT_drawdown', 'TLT_es95']].copy()
            buffer['t'] = test
            buffer['fold'] = year
            buffer['train_count'] = len(train)
            buffer['train_last_matured_label'] = matures[train[-1]]
            buffer['model'] = name
            buffer['horizon'] = h
            buffer['info_delay'] = extra
            buffer['omit_2022_training'] = remove
            x = f[cols].to_numpy()
            for i, target in enumerate(('Y1','Y2','Y3')):
                observed = y[train, i]
                if not cols:
                    p = np.full(len(test), observed.mean())
                    fit = np.full(len(train), observed.mean())
                elif target == 'Y3':
                    p, fit, _, _ = logit(x[train], observed, x[test])
                else:
                    p, fit = ridge(x[train], observed, x[test])
                buffer['p_' + target] = p
                if target == 'Y1':
                    buffer['rank_group'] = 1 + np.searchsorted(np.quantile(fit, [.2,.4,.6,.8]), p)
                if target == 'Y3':
                    buffer['risk_threshold'] = np.quantile(fit, .8)
                    buffer['risk_alert'] = p >= buffer.risk_threshold
            frames.append(buffer)
    return pd.concat(frames, ignore_index=True), coverage


def scores(f):
    p = np.clip(f.p_Y3, 1e-10, 1 - 1e-10)
    loss = -(f.Y3*np.log(p)+(1.-f.Y3)*np.log1p(-p))
    return dict(mse_y1=((f.Y1-f.p_Y1)**2).mean(), mse_y2=((f.Y2-f.p_Y2)**2).mean(),
                mae_y1=abs(f.Y1-f.p_Y1).mean(), mae_y2=abs(f.Y2-f.p_Y2).mean(),
                direction_y1=(f.Y1.lt(0)==f.p_Y1.lt(0)).mean(),
                direction_y2=(f.Y2.lt(0)==f.p_Y2.lt(0)).mean(),
                direction_y3=(f.Y3.eq(1)==f.p_Y3.ge(.5)).mean(),
                brier=((f.Y3-p)**2).mean(), logloss=loss.mean(),
                daily_alert_freq=f.risk_alert.mean(),
                daily_risk_recall=f.loc[f.Y3.eq(1),'risk_alert'].mean())


def compare(pred, subset, name):
    scoreset = {k:scores(f) for k,f in subset.groupby('model')}
    p, n = scoreset['P'], scoreset['N']
    return [
        dict(window=name, model=k, n=len(subset)//len(MODELS), start=subset.date.min(),
             end=subset.date.max(), horizon=pred[0], info_delay=pred[1], omit_2022_training=pred[2],
             **v, y1_mse_gain_vs_P=1.-v['mse_y1']/p['mse_y1'], y1_mse_gain_vs_N=1.-v['mse_y1']/n['mse_y1'],
             y2_mse_gain_vs_P=1.-v['mse_y2']/p['mse_y2'], brier_gain_vs_P=1.-v['brier']/p['brier'],
             logloss_delta_vs_P=v['logloss']-p['logloss'])
        for k,v in scoreset.items()
    ]


def phase_state(a):
    return np.select([a.gt(0), a.lt(0), a.eq(0)], ['UP','DOWN','FLAT'], default='UNKNOWN')


def mechanism(m, features, main):
    market = features.loc[features.date.ge(s.old.START)].copy()
    cond, hedge, recover, support = [], [], [], []
    b = main.set_index('t')
    for k in RATE:
        states = pd.Series(phase_state(market[k]), index=market.index)
        relief = states.ne('UP') & states.ne('UNKNOWN') & states.shift(1).eq('UP')
        for name in ('UP','DOWN','FLAT','UNKNOWN'):
            mask = states.eq(name)
            f = market[mask]
            cf = f.dropna(subset=['Y1'])
            cond.append(dict(factor=k, state=name, known_observations=len(f), complete=len(cf),
                             tlt=cf.TLT.mean(), ief=cf.IEF.mean(), bil=cf.BIL.mean(), tlt_ief=cf.Y1.mean(),
                             tlt_bil=cf.Y2.mean(), tlt_drawdown=cf.TLT_drawdown.mean(),
                             tlt_es95=cf.TLT_es95.mean(),
                             contemporaneous_tlt=cf.TLT21.mean(), contemporaneous_tlt_ief=cf.TLT_IEF21.mean()))
            for scenario, z in [('SPY<0',cf[cf.SPY.lt(0)]),
                                ('SPY<0且TLT<0',cf[cf.SPY.lt(0)&cf.TLT.lt(0)])]:
                hedge.append(dict(factor=k,state=name,scenario=scenario,n=len(z),tlt=z.TLT.mean(),
                                  ief=z.IEF.mean(),bil=z.BIL.mean(),tlt_ief=z.Y1.mean(),
                                  tlt_positive=z.TLT.gt(0).mean()))
        # Form raw contiguous periods and separate ten-session aggregation. Only complete
        # prior observations and follow-up qualify for comparison. Retain right-censored events.
        for side, mask in [('SHORTEN', states.eq('UP')), ('RESTORE', relief)]:
            for gap in (0,10):
                e = events(mask.to_numpy(), market.date.to_list(), gap=gap)
                for left,right,start,end,n in e:
                    t = market.index[left]
                    future = market.iloc[left]
                    common = t in b.index
                    full = bool(left > 0 and right < len(market)-1 and market.iloc[right].label_matures is not None
                                and pd.notna(market.iloc[right].Y1))
                    support.append(dict(factor=k,side=side,gap=gap,start=start,end=end,year=start[:4],
                                        complete=full,eligible_count=n,common_prediction=common,
                                        comparable=common and full,t=t,y1=future.Y1,y2=future.Y2))
                    if side=='RESTORE' and gap==10:
                        recover.append(dict(factor=k,start=start,end=end,year=start[:4],
                                            complete=full,common_prediction=common,actual_y1=future.Y1,
                                            actual_y2=future.Y2,tlT=future.TLT,
                                            p_nom_y1=b.loc[t,'p_Y1'] if common else np.nan,
                                            predicted_recovery=b.loc[t,'p_Y1']>0 if common else None))
    return cond, hedge, recover, support


def uncertainty(main, support):
    n = main[main.model=='P-NOM'].reset_index(drop=True)
    p = main[main.model=='P'].reset_index(drop=True)
    assert n.date.equals(p.date)
    gain = (p.Y1-p.p_Y1)**2 - (n.Y1-n.p_Y1)**2
    brier_gain = (p.Y3-p.p_Y3)**2 - (n.Y3-n.p_Y3)**2
    influence, boot = [], []
    total = float(gain.sum())
    losses = (p.Y1-p.p_Y1)**2
    for block in (21,63,126):
        rng = np.random.default_rng(s.SEED+block)
        count = int(np.ceil(len(n)/block))
        start = rng.integers(0,len(n),size=(2000,count))
        sizes = np.full(count,block)
        sizes[-1] = len(n)-block*(count-1)
        for target, z in [('Y1 squared error',gain),('Y3 Brier',brier_gain)]:
            prefix = np.r_[0., np.cumsum(np.tile(z.to_numpy(),2))]
            result = (prefix[start+sizes]-prefix[start]).sum(axis=1)/len(n)
            lo,hi = np.quantile(result,[.025,.975])
            boot.append(dict(target=target,block=block,draws=2000,effective_blocks=len(n)//block,
                             lo=lo,hi=hi,positive=np.mean(result>0)))
    masks = {'YEAR:'+k:n.fold.eq(k) for k in n.fold.unique()}
    # Prediction attribution is limited to disjoint clusters of joint evaluation coverage
    # and pressure or release dates. Overlap between Y1 labels stays in the block CI.
    events_table = pd.DataFrame(support)
    for row in events_table.query("factor == 'DGS10_BP21' and gap == 10 and comparable").itertuples():
        masks[f'{row.side}:{row.start}'] = n.date.between(row.start,row.end)
    for k, mask in masks.items():
        cut = gain.loc[mask].sum()
        gain_after = (total-cut)/losses.loc[~mask].sum()
        influence.append(dict(id=k, removed_days=int(mask.sum()), removed_gain=cut, gain_after=gain_after,
                              method='fixed forecast evaluation omission'))
    return influence, boot


def run():
    m, _, _, _, _ = load_audited()
    source = PRIOR_MAC / 'first_print_receipts.csv.gz'
    records = pd.read_csv(source).query("series in ['DGS10','DFII10']").copy()
    js(DUR/'duration_prediction_protocol.json',dict(
       version=VERSION, pinned_commit=PIN, source_sha256=sha(source), variables=MODELS, horizons=[5,21,63],
       alpha=1, C=1, training_calendar_years=5, minimum_train_samples=1200, seed=s.SEED,
       roles=dict(primary_model='P-NOM', primary_horizon=21, primary_target='Y1'),
       target_clock='next XNYS open through horizon close, net-free underlying total return',
       y1='TLT minus IEF simple total returns', y2='TLT minus BIL simple total returns',y3='Y1 < 0',
       event_rule='21-session DGS10 / DFII10 change positive or first known nonpositive after positive; join within 10 intervening sessions; no use in trading',
       visibility='first regular XNYS close on strictly later day than original publication; 15 calendar day staleness',
       history='all viewed', validation='annual expanding; train label matures before first fold close',
       gates=dict(y1_mse_gain_p=.02,y1_mse_gain_n_gt_zero=True,brier_gain_p=.02,
                  log_loss_delta_at_most=0., positive_sections=2, events_per_side=8, years_per_side=3,
                  omit_2022_train_intersecting_labels_positive=True, largest_event_removed_positive=True,
                  extra_information_day_positive=True), allocation_backtest=False))
    visible, predictions, coverage = [], [], []
    for extra in (0,1):
        aligned, audit = inputs.align(m,records,extra)
        audit = audit[audit.series.isin(['DGS10','DFII10'])].copy()
        clock = s.market_statements(m)
        audit['close_available_utc'] = audit.available_session.map(clock)
        audit['signal_close_utc'] = audit.signal_date.map(clock)
        visible.append(audit)
        for cut in ('2015-12-31','2020-12-31','2022-12-30'):
            early, _ = inputs.align(m,records[records.release_date.le(cut)],extra,cut)
            pd.testing.assert_frame_equal(aligned.iloc[:len(early)].reset_index(drop=True),early)
        changes = aligned[['DGS10','DFII10']].diff(21)*100.
        for h in (5,21,63):
            f = panel(m,h)
            f[RATE] = changes.to_numpy()
            df, cov = predictive(f,h,extra)
            predictions.append(df)
            coverage.extend(cov)
            if (extra,h)==(0,21):
                main_features = f.copy()
                ex, cov = predictive(f,h,extra,remove=True)
                predictions.append(ex)
                coverage.extend(cov)
    df = pd.concat(predictions, ignore_index=True)
    csv(DUR/'duration_data_visibility.csv',pd.concat(visible,ignore_index=True))
    csv(DUR/'duration_walkforward_predictions.csv',df)
    csv(DUR/'duration_training_coverage.csv',coverage)
    output = []
    for keys, group in df.groupby(['horizon','info_delay','omit_2022_training']):
        output.extend(compare(keys,group,'共同全窗'))
        for name, (a,b) in SECTIONS.items():
            partial = group[group.date.between(a,b)]
            if len(partial):
                output.extend(compare(keys,partial,name))
    table = pd.DataFrame(output)
    csv(DUR/'duration_incremental_information.csv',table)
    csv(DUR/'duration_delay_sensitivity.csv',table.query("horizon == 21 and not omit_2022_training"))
    main = df.query("horizon == 21 and info_delay == 0 and not omit_2022_training")
    primary = main[main.model=='P-NOM']
    conditional, hedge, recover, support = mechanism(m, main_features, primary)
    csv(DUR/'duration_conditional_returns.csv',conditional)
    csv(DUR/'duration_hedge_performance.csv',hedge)
    csv(DUR/'duration_recovery_support.csv',recover)
    es = pd.DataFrame(support)
    for model in ('P','P-NOM'):
        values = main[main.model == model].set_index('t')
        es[model+'_p_y1'] = es.t.map(values.p_Y1)
        es[model+'_alert'] = es.t.map(values.risk_alert)
    es['nonoverlapping_comparable'] = False
    for _,group in es.query('gap == 10 and comparable').groupby(['factor','side']):
        prior_end = -100
        positions = dict(zip(m.dates,range(len(m.dates)),strict=True))
        for row in group.sort_values('start').itertuples():
            if row.t > prior_end:
                es.loc[row.Index,'nonoverlapping_comparable'] = True
                prior_end = positions[row.end] + 21
    csv(DUR/'duration_event_support.csv',es)
    event_scores = []
    for (factor,side),group in es[es.nonoverlapping_comparable].groupby(['factor','side']):
        realized = group.y1.lt(0) if side=='SHORTEN' else group.y1.gt(0)
        for name in ('P','P-NOM'):
            forecast = group[name+'_alert'].eq(True) if side=='SHORTEN' else group[name+'_p_y1'].gt(0)
            event_scores.append(dict(factor=factor,side=side,model=name,events=len(group),positive=int(realized.sum()),
                                     recall=forecast[realized].mean(),false_positive=forecast[~realized].mean(),
                                     predicted_positive=forecast.mean()))
    csv(DUR/'duration_event_scores.csv',event_scores)
    csv(DUR/'duration_prediction_groups.csv',
        main.groupby(['model','rank_group']).agg(n=('Y1','size'),p_y1=('p_Y1','mean'),
          realized_y1=('Y1','mean'),realized_y2=('Y2','mean'),tlt_drawdown=('TLT_drawdown','mean'),
          tlt_es95=('TLT_es95','mean')).reset_index())
    influence, boots = uncertainty(main,support)
    csv(DUR/'duration_period_influence.csv',influence)
    csv(DUR/'duration_bootstrap.csv',boots)
    base = table.query("model == 'P-NOM' and horizon == 21 and window == '共同全窗'")
    initial = base.query("info_delay == 0 and not omit_2022_training").iloc[0]
    delayed = base.query("info_delay == 1 and not omit_2022_training").iloc[0]
    retrain = base.query("omit_2022_training").iloc[0]
    parts = table.query("model == 'P-NOM' and horizon == 21 and info_delay == 0 and not omit_2022_training and window != '共同全窗'")
    merged = es.query("factor == 'DGS10_BP21' and gap == 10 and comparable")
    sample = merged[merged.nonoverlapping_comparable]
    summary = sample.groupby('side').agg(n=('year','size'),years=('year','nunique')).reindex(['SHORTEN','RESTORE'],fill_value=0)
    affected = [r for r in influence if not r['id'].startswith('YEAR') and r['removed_gain']>0]
    largest = max(affected,key=lambda r:r['removed_gain']) if affected else None
    longest_year = max((r for r in influence if r['id'].startswith('YEAR')),key=lambda r:r['removed_gain'])
    gates = dict(y1_vs_P=initial.y1_mse_gain_vs_P>=.02,y1_vs_N=initial.y1_mse_gain_vs_N>0,
       y3_brier=initial.brier_gain_vs_P>=.02, y3_logloss=initial.logloss_delta_vs_P<=0,
       segments=parts.y1_mse_gain_vs_P.gt(0).sum()>=2, without_2022_train=retrain.y1_mse_gain_vs_P>0,
       without_largest_event=largest is not None and largest['gain_after']>0,
       delay=delayed.y1_mse_gain_vs_P>0,both_event_sides=bool((summary.n>=8).all()),
       years_both_sides=bool((summary.years>=3).all()), prospective_value=initial.y1_mse_gain_vs_P>0)
    interval = next(b for b in boots if b['block']==63 and b['target']=='Y1 squared error')
    verdict = ('HISTORICALLY-SUPPORTED' if interval['lo']>0 else 'PROVISIONAL') if all(gates.values()) else 'REJECTED'
    nr,ny = summary.loc['SHORTEN']
    mr,my = summary.loc['RESTORE']
    correlation = main_features[RATE].dropna().corr().iloc[0,1]
    exact = dict(version=VERSION, verdict=verdict, formal_allocation_started=False, common_n=int(initial.n),
       start=initial.start,end=initial.end,y1_vs_P=initial.y1_mse_gain_vs_P,
       y1_vs_N=initial.y1_mse_gain_vs_N,brier_vs_P=initial.brier_gain_vs_P,
       logloss_delta=initial.logloss_delta_vs_P,y2_vs_P=initial.y2_mse_gain_vs_P,
       delay_gain=delayed.y1_mse_gain_vs_P,refit_without_2022_gain=retrain.y1_mse_gain_vs_P,
       gains_by_part=dict(zip(parts.window,parts.y1_mse_gain_vs_P)), y1_ci=interval,
       events=dict(shorten=int(nr),shorten_years=int(ny),restore=int(mr),restore_years=int(my),
                   merged_shorten=int(merged.side.eq('SHORTEN').sum()),merged_restore=int(merged.side.eq('RESTORE').sum())),
       largest_positive_event=largest,largest_contribution_year=longest_year,
       dgs10_dfii10_correlation=correlation,gates=gates)
    js(DUR/'duration_summary.json',exact)
    failed = '、'.join(k for k,v in gates.items() if not v) or '无'
    md(DUR/'duration_candidate_verdicts.md',f"""
# 久期预测裁决

**{VERSION} · {verdict}**

主候选 P-NOM 在 {initial.start} 至 {initial.end} 的 {int(initial.n):,} 个共同历史外推观察中，Y1 MSE 相对 P 改善 {initial.y1_mse_gain_vs_P:+.3%}，相对 N 改善 {initial.y1_mse_gain_vs_N:+.3%}。Y3 Brier 相对 P 改善 {initial.brier_gain_vs_P:+.3%}，Log Loss 差 {initial.logloss_delta_vs_P:+.6f}。Y2 MSE 相对 P 改善 {initial.y2_mse_gain_vs_P:+.3%}。

延迟一日后主 MSE 增量 {delayed.y1_mse_gain_vs_P:+.3%}，排除 2022 年训练日期及相交标签后增量 {retrain.y1_mse_gain_vs_P:+.3%}。主 63 日移动区块 95% 区间为 [{interval['lo']:+.8f}, {interval['hi']:+.8f}]（P 损失减候选损失，正值较优）。所有预测为已见历史的滚动外推。日标签重叠，观察数不能当作独立事件数。

名义、实际 21 日利率变化的共同相关系数 {correlation:.3f}。主特征十日归并后，再剔除完整随访交叠的事件，缩短侧为 {int(nr)} 组、覆盖 {int(ny)} 年，恢复侧为 {int(mr)} 组、覆盖 {int(my)} 年。两侧分别计算，可能共同经历同一个宏观时期。条件收益表单列同期债券表现和未来表现。

未通过项：{failed}。P-REAL 与 P-BOTH 是次要诊断，不能替换失败主候选或作为开工依据。研究分支结束后按冻结协议等待 Planning 评审。
""")
    md(DUR/'duration_next_experiment_protocol.md',f"""
# 久期配置预登记 · 待 Planning 评审

预测裁决 {verdict}。此文件仅保存预登记。

| 版本占位 | 机制 |
|---|---|
| D0 | {s.old.BASE}@1.2.0 |
| D1 | 固定 TLT 转至 IEF 2.5 个百分点 |
| D2 | 固定 TLT 转至 IEF 5 个百分点 |
| D3 | 固定 TLT 转至 BIL 5 个百分点 |
| D4 | TLT 价格趋势 |
| D5 | 名义利率变化 |
| D6 | 实际利率变化 |
| D7 | 价格与利率联合 |
| D-MATCH | 匹配实际 TLT、IEF、BIL 日均敞口 |
| D-MATCH-WF | 仅用训练期的实际敞口拟合 |

动态转移幅度为 0、2.5、5 个百分点。正式提交前需固定进入、退出双向门槛、最低事件与风险约束、信号及成交时钟、成本和延迟。以当前冻结基线、固定转移及自身现金和久期匹配为强基准。不得依据本轮历史收益反选规则。
""")
    print(f'{VERSION} {verdict}: MSE P {initial.y1_mse_gain_vs_P:+.3%}, Brier P {initial.brier_gain_vs_P:+.3%}',flush=True)


if __name__ == '__main__':
    run()
