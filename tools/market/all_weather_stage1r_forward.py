"""Freeze the original macro experiment and check archived H3 receiver evidence."""
import argparse
import json

import exchange_calendars as xc
import pandas as pd

from tools.market.all_weather_stage1r import (
    MAC, PIN, PRIOR_MAC, REC, STAGE, csv, js, load_audited, md, sha, s,
)

VERSION = 'R8-MACRO-RISK@1.0.0'
ARTIFACTS = ('macro_prediction_protocol.json','macro_training_coverage.csv','macro_model_coefficients.csv',
             'macro_prediction_walkforward.csv','first_print_receipts.csv.gz','macro_event_support.csv')
LEDGER_COLUMNS = ['signal_session','recorded_at_utc','data_cutoff_utc','first_tradable_session','model',
                  'horizon','info_delay','fold','model_hash','data_snapshot_hash','visibility','probability',
                  'training_threshold','alert','label_end_session','label_posted_at_utc','outcome','risk_event',
                  'recovery_event','signal_lead_sessions','potential_early_alert_opportunity_cost','evidence_receipt']


def hedge_check():
    f = pd.read_csv(STAGE/'hedge_diagnostic.csv')
    chosen = f.loc[f.asset.eq(f.receiver)&f.case.isin(['H1','H2','H3'])].copy()
    values = ['fwd21_excess','fwd21_stockdown','fwd63_excess','fwd63_stockdown']
    wide = chosen.pivot(index='date',columns='case',values=values+['asset'])
    rows = []
    for other in ('H1','H2'):
        for metric in values:
            a,b = (pd.to_numeric(wide[metric,k],errors='coerce') for k in ('H3',other))
            common = a.notna()&b.notna()
            different = common&wide['asset','H3'].ne(wide['asset',other])
            for scope,mask in [('共同选择日期',common),('接收资产不同',different)]:
                rows.append(dict(comparison='H3-'+other,scope=scope,label=metric,n=int(mask.sum()),
                                 years=len(set(wide.index[mask].str[:4])),
                                 h3=a[mask].mean(),reference=b[mask].mean(),gain=(a[mask]-b[mask]).mean()))
    csv(REC/'hedge_future_label_audit.csv',rows)
    t = pd.DataFrame(rows)
    selected = t[t.scope.eq('接收资产不同')]
    table = '\n'.join(f'| {z.comparison} | {z.label} | {z.n} | {z.years} | {z.gain:+.6f} |'
                      for z in selected.itertuples())
    md(REC/'hedge_diagnostic_status.md',f"""
# R1-HEDGE63 冻结核对

H1 依 63 日股票下跌日的条件收益选接收资产，H2 选超 BIL 的相对强势资产，H3 使用两者的交集。沿用原商品过滤和未来收益标签。使用共同有选择且标签完整的月份配对，另核对只有接收资产不同的月份。标签窗口有重叠。

| 对照 | 未来标签 | 月份 | 年份 | H3 − 对照 |
|---|---|---:|---:|---:|
{table}

共同选择日期上 H3 相对 H2 的 21 日选中接收资产收益与股票下跌日条件收益在 CSV 中逐项报告。选中资产不变的配对差异为零。稀少切换下这些结果不足以认定 H3 提供独立前瞻增量。H4 继承原共同失效条件，仅一组确认进入及退出。整个策略家族保持 DIAGNOSTIC ONLY，等待独立双向事件及强对照证据。
""")


def freeze(ts):
    load_audited()
    t = pd.Timestamp(ts)
    if t.tz is None:
        raise ValueError('Freeze timestamp requires UTC offset.')
    t = t.tz_convert('UTC')
    cal = xc.get_calendar('XNYS')
    schedule = cal.schedule.loc[t.strftime('%Y-%m-%d'):(t+pd.Timedelta(days=14)).strftime('%Y-%m-%d')]
    opening = schedule.loc[schedule.open > t].iloc[0]
    date = opening.name.strftime('%Y-%m-%d')
    if (MAC/'macro_forward_prediction_ledger.csv').exists():
        assert pd.read_csv(MAC/'macro_forward_prediction_ledger.csv').empty, 'Cannot replace a live ledger'
    frozen = json.loads((PRIOR_MAC/ARTIFACTS[0]).read_text(encoding='utf-8'))
    hist = pd.read_csv(PRIOR_MAC/'macro_prediction_walkforward.csv')
    limits = (hist[hist.fold.eq(2026)].groupby(['horizon','info_delay','fold','case']).train_threshold
              .agg(['first','nunique']).reset_index())
    assert limits['nunique'].eq(1).all() and len(limits)==42
    thresholds = limits.drop(columns='nunique').rename(columns={'first':'training_threshold'})
    csv(MAC/'macro_forward_frozen_thresholds.csv',thresholds)
    js(MAC/'macro_forward_freeze_receipt.json',dict(
        strategy=VERSION,verdict='INSUFFICIENT',reference_commit=PIN,frozen_at_utc=t.isoformat(),
        earliest_full_xnys_session_calculated=date,earliest_full_open_utc=opening.open.isoformat(),
        actual_activation='first full XNYS open strictly after both freeze time and publication of this receipt on official GitHub branch',
        historical_end=s.old.END,forward_completed_labels=0,forward_recorded_forecasts=0,
        proof='empty clean append-only ledger at freeze; pre-receipt prices are training or known history only',
        hashes={k:sha(PRIOR_MAC/k) for k in ARTIFACTS},
        threshold_csv_sha256=sha(MAC/'macro_forward_frozen_thresholds.csv')))
    csv(MAC/'macro_forward_prediction_ledger.csv',pd.DataFrame(columns=LEDGER_COLUMNS))
    js(MAC/'macro_forward_alert_protocol.json',dict(
        version=VERSION,source=PIN,feature_groups=frozen['feature_groups'], horizons=[5,21,63],primary=21,
        model=frozen['model'],training=frozen['holdout'],
        max_input_staleness_calendar_days=frozen['max_input_staleness_calendar_days'],
        macro_visibility=frozen['macro_visibility'],information_delay_sessions=[0,1],
        forecast_label='unchanged Stage 1M daily SPY and TLT close-to-close total returns both negative over next horizon',
        alert_rule='p >= percentile(training-only fitted probabilities, 0.80), fixed within calendar fold',
        tie_rule='keep ties, track actually realized alert frequency, no percentile from forecast horizon',
        event_rule='original D21 qualifying days joined if separated by at most 10 nonqualifying sessions',
        recovery_rule=frozen['recovery_definition'],
        scoring=['Brier','Log Loss','event recall','false positive rate','alert frequency','lead sessions',
                 'potential extra missed return from early warning'],
        ledger_write='append dated immutable forecast before the next eligible open; publish label later with separate evidence date',
        price_and_macro_manifest='record source timestamps and hashes by data cut; common availability for all models; UNKNOWN if missing',
        annual_update='recompute coefficients, normalization and frozen thresholds only with past 5-year eligible data and purged labels before new fold',
        existing_observations_are_historical=True))
    md(MAC/'macro_reopen_gate.md',f"""
# 完整宏观研究冻结观察

**{VERSION} · INSUFFICIENT**

预测模型和首发可见性沿用 Stage 1M。冻结回执之后首个完整 XNYS 常规开盘启动计时，如正式发布晚于计算的开盘时点则顺延。成立条件是同时可验证冻结时间和 GitHub 正式发布。冻结时前瞻账本为零。未来先在信号收盘后登记当时可见数据、模型哈希、概率和警戒线，再在成熟后追加标签及时间凭证。美元纳入原冻结预测审计，继续作为观察因子。

**路径 A · 可见历史扩展。** 取得定义一致且有首发时点证明的长历史数据后用原模型重验。PM 相对 P 的 Brier 改善至少 2%，Log Loss 不恶化，至少两个原历史分段支持。完整风险和恢复各至少 8 事件、覆盖至少 3 年，移除最大贡献事件后增量保持。

**路径 B · 可验证前瞻。** 从冻结生效后首个完整时点计至少 24 个月，新增完整风险和恢复事件各至少 8，覆盖不同风险环境。PM 须优于 P 和 N，Brier 改善至少 2%，Log Loss 不恶化。预警预算事前确定，事件召回或领先时间改善，排除单个事件后及增加信息延迟后主要增量保持。前瞻验证使用自己的真实时间窗口。

两条路径均提交 Planning 人工评审。账本只接受可核验的后续证据，任何旧日期预测记录均继续归为历史外推。
""")
    hedge_check()
    print(f'Frozen macro at {t.isoformat()}; earliest eligible session {date}',flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--at',required=True,help='actual UTC timestamp or the original receipt timestamp in offline reproduction')
    freeze(parser.parse_args().at)
