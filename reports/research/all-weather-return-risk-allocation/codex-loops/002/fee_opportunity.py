"""Attribute the scale of existing S95-RB40 fees at SKIP10-eligible closes."""
from pathlib import Path
import hashlib
import json

import numpy as np
import pandas as pd


OUT = Path(__file__).resolve().parent
ARCHIVE = OUT.parents[1] / 'rr-2c'
FEE = .001
THRESHOLD = .10
CAPITAL = 100_000.


def frozen(path, manifest):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == manifest[path.relative_to(ARCHIVE).as_posix()]
    return pd.read_csv(path, float_precision='round_trip')


def main():
    manifest = json.loads((ARCHIVE/'manifest.sha256.json').read_text('utf8'))['files']
    paths = ARCHIVE/'fixed-scale'/'paths'
    ledger = frozen(paths/'S95-RB40.csv.gz', manifest).query("bps == 10 and mode == 'regular'").set_index('date')
    orders = frozen(paths/'S95-RB40-orders.csv.gz', manifest).query("bps == 10 and mode == 'regular'")
    orders = orders.set_index('signal_date')[['execution_date','notional','fee']]
    assert len(ledger) == 4654 and ledger.index.is_unique and orders.index.is_unique
    flags = pd.read_csv(OUT/'support_monthly.csv', float_precision='round_trip')
    assert flags.date.is_unique and flags.eligible.isin([True, False]).all()
    q = flags.set_index('date').join(orders, how='left', validate='one_to_one', rsuffix='_from_order')
    assert q.execution_date.notna().all() and q.execution_date.eq(q.execution_date_from_order).all()
    assert (q.routine_notional >= 0.).all()
    q['eligible_skip'] = q['skip']
    assert q.eligible_skip.eq(q.eligible & q.routine_notional.le(THRESHOLD+1e-12)).all()
    q['execution_year'] = q.execution_date.str[:4]
    q['signal_nav'] = ledger.loc[q.index,'nav'].to_numpy()
    q['fill_day_nav'] = ledger.loc[q.execution_date,'nav'].to_numpy()
    np.testing.assert_allclose(q.notional*FEE, q.fee, rtol=1e-12, atol=1e-8)
    q['signal_fee_fraction'] = (FEE*q.routine_notional).where(q.eligible_skip,0.)
    q['signal_fee_usd'] = q.signal_fee_fraction*q.signal_nav
    q['parent_fee_fraction'] = (q.fee/q.signal_nav).where(q.eligible_skip,0.)
    q['parent_fee_usd'] = q.fee.where(q.eligible_skip,0.)
    q['parent_fee_log_bridge'] = np.log1p(q.parent_fee_usd/q.fill_day_nav)
    expected = (pd.Timestamp(ledger.index[-1])-pd.Timestamp(ledger.index[0])).days+1
    years = expected/365.2425
    parent_cagr = (ledger.nav.iloc[-1]/CAPITAL)**(1./years)-1.
    annualized_units = q.signal_fee_fraction.sum()/FEE/years
    annual_parent_turnover = ledger.turnover.iloc[1:].sum()/years
    annual_fee_percent = q.signal_fee_fraction.sum()/years*100
    filled_percent = q.parent_fee_fraction.sum()/years*100
    refund = (1.+parent_cagr)*np.expm1(q.parent_fee_log_bridge.sum()/years)*100
    matches = int(q.eligible_skip.sum())
    yearly = q.groupby('execution_year').agg(
        eligible_closes=('eligible_skip','sum'),decision_closes=('eligible_skip','size'),
        close_estimated_fee_usd=('signal_fee_usd','sum'),actual_parent_fee_usd=('parent_fee_usd','sum'),
        close_fee_fraction=('signal_fee_fraction','sum'),actual_parent_fee_fraction=('parent_fee_fraction','sum'))
    for c in ('close_fee','actual_parent_fee'):
        yearly[c+'_bp'] = 10_000.*yearly.pop(c+'_fraction')
    yearly.to_csv(OUT/'fee_opportunity_by_year.csv',index_label='execution_year',float_format='%.12g',lineterminator='\n')
    doc = f"""# AW-RR-LOOP-002 可节省费用的经济量级

采用冻结母本 `S95-RB40@1.0.0` 的 10bp 常规开盘口径。{len(q)} 个已成交且非首次建仓的月末中，{matches} 个在收盘时通过 10% 双边名义及全部约束，涉及 {q.loc[q.eligible_skip,'execution_year'].nunique()} 个实际成交年份。窗口共 {years:.4f} 自然年。所有计数来自母本收盘时已知的信息；开盘成交数据仅用于核算此前实际支付的费用。

| 母本上的诊断量 | 全期或年化结果 |
|---|---:|
| 合格日收盘预计例行名义之和，除以当期净值再按年平均 | {annualized_units:.4%} / 年 |
| 母本实际年化换手（不计首次建仓） | {annual_parent_turnover:.4f} 倍 / 年 |
| 上述预计名义占母本换手 | {annualized_units/annual_parent_turnover:.2%} |
| 例行名义乘单边费率的预计费用 | {q.signal_fee_usd.sum():,.2f} 美元；年均 {annual_fee_percent:.5f} 个百分点 |
| 同一批母本开盘全部成交实际支付费用 | {q.parent_fee_usd.sum():,.2f} 美元；年均 {filled_percent:.5f} 个百分点 |
| 按母本后续日收益连乘，返还上述全部开盘费用对应的 CAGR 增量 | **{refund:+.5f} 个百分点** |

0.05 个百分点的净年化门槛相当于 {0.05*100:.1f}bp。正增量刚好达标时，50% 费用解释门槛约为 0.025 个百分点。以收盘名义直接估算，{matches} 个合格月全部按 10% 的名义上界计费，年均费用规模至多为 {matches*THRESHOLD*FEE/years*100:.5f} 个百分点。以这些月份实际例行名义计算的费用量级为净收益门槛的 {annual_fee_percent/.05:.1%}。母本净年化 {parent_cagr:.4%}，距原同期 SPY 净年化 11.3693% 相差 {11.3693-parent_cagr*100:.4f} 个百分点。

**口径。** 每月收盘预计费用按保护后例行调仓的风险腿与 BIL 双边名义占比乘以 0.001，再乘当时净值。实际费用按下一常规开盘的原母本成交核对。两者可能因隔夜跳空、可用资金及保护交易净额而不同。按实际成交年份归属；表中每年 bp 指当年各笔费用除以前一收盘净值之和，2008、2026 是部分年度。

**解释范围。** 全额返还诊断假定以后仍获得与母本相同的日收益，按 `(1+母本CAGR) × expm1(Σ log1p(当日返费/当日母本费用后净值)/自然年数)` 计算。仍须执行的 DBC 保护可能耗用部分费用。跳过调仓可改变下期持仓、合格日集合、以后成交成本及复利路径。实际策略的费用解释份额须以两条可执行净值的费用与持仓对数归因判定。

[按实际成交年拆分](fee_opportunity_by_year.csv) · [逐月资格](support_monthly.csv) · [复算源码](fee_opportunity.py)

复算命令：`python reports/research/all-weather-return-risk-allocation/codex-loops/002/fee_opportunity.py`。
"""
    (OUT/'fee_opportunity.md').write_text(doc,encoding='utf8')
    print(f'Eligible {matches}/{len(q)}, estimated fees {annual_fee_percent:.5f}pp/yr, whole-execution fee bridge {refund:.5f}pp.')


if __name__=='__main__':
    main()
