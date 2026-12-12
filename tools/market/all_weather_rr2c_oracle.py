"""Retrospective, finite-grid witnesses for RR-2C. No route here is tradable."""
from itertools import product

import numpy as np
import pandas as pd

from tools.market import all_weather_awdr as dr
from tools.market.all_weather_stage1r import csv, years
from tools.market.all_weather_v21 import metrics


SLEEVES = ('equity', 'TLT', 'IEF', 'GLD', 'DBC', 'BIL')
MODES = ('capital_and_equity_RC', 'also_parent_vol')
VERSION = '1.0.0'


def grid():
    # Integer units avoid excluding fully funded recipes through roundoff.
    recipes = []
    for e, t, i, g, d in product(range(7), range(7), range(7), range(4), range(4)):
        total = e + t + i + g + d
        if total <= 10 and t + i <= 6:
            recipes.append([e, t, i, g, d, 10-total])
    return np.asarray(recipes, dtype=float) / 10.


def under_guard(raw, protected):
    w = raw.copy()
    if protected:
        w[..., -1] += w[..., 4] * .5
        w[..., 4] *= .5
    return w


def monthly_constraints(marks, recipes, guard, features):
    eligible, valid_vol = [], []
    for t in marks:
        f = features[t]
        w = under_guard(recipes, guard[t])
        rc = w * (w @ f['cov'])
        risky_rc = rc[:, :5].sum(axis=1)
        cash_only = w[:, :5].sum(axis=1) == 0.
        equity_share = np.divide(rc[:, 0], risky_rc, out=np.zeros(len(w)), where=risky_rc > 0.)
        accepts = cash_only | ((risky_rc > 0.) & (equity_share <= max(.55, f['euler'][0]) + 1e-10))
        eligible.append(accepts)
        valid_vol.append(accepts & (rc.sum(axis=1) <= f['sigma']**2 + 1e-12))
    return dict(zip(MODES, (np.array(eligible), np.array(valid_vol)), strict=True))


def score_return(m, start, end, last_close=False):
    end_prices = m.closes[end] if last_close else m.opens[end]
    end_bill = m.bill_close[end] if last_close else m.bill_open[end]
    returns = end_prices / m.opens[start] - 1.
    return np.r_[returns[list(dr.EQ)].mean(), returns[1:5], end_bill / m.bill_open[start] - 1.]


def dynamic_choices(m, marks, recipes, available, guard, months, error):
    picks = np.zeros(len(marks), dtype=int)
    obscured = np.zeros(len(marks), dtype=bool)
    block_start = list(range(0, len(marks), months))
    shuffled = np.random.default_rng(20261212).permutation(len(block_start))
    hidden = set(shuffled[:round(len(shuffled)*error)])
    for block, i in enumerate(block_start):
        j = min(i+months, len(marks))
        entry = marks[i]+1
        final = j == len(marks)
        exit_day = len(m.dates)-1 if final else marks[j]+1
        valid = np.flatnonzero(available[i:j].all(axis=0))
        if block in hidden:
            # Only prior completed observations. Error levels share nested masks.
            length = exit_day-entry
            forecasts = score_return(m,max(0,marks[i]-length), marks[i], last_close=True)
            obscured[i:j] = True
        else:
            forecasts = score_return(m,entry,exit_day,last_close=final)
        effective = under_guard(recipes[valid], guard[marks[i]])
        picks[i:j] = valid[np.argmax(effective @ forecasts)]
    return picks, obscured


def run(m, parent, guard, features, out):
    """Compare truly executed hindsight recipes on the frozen calendar and fee model."""
    marks = [t for t in sorted(parent) if t + 1 < len(m.dates)]
    assert marks[0] == m.start-1
    dates = pd.Series(m.dates[m.start:])
    rf = m.cash_returns[m.start:]
    span = years(dates)
    recipes = grid()
    slots = np.c_[recipes[:,0]*.5, recipes[:,1:5], recipes[:,0]*.5]
    valid = monthly_constraints(marks,recipes,guard,features)
    all_month = {mode:ok.all(axis=0) for mode,ok in valid.items()}
    baseline = pd.read_csv(dr.REPORT/'strategy_comparison.csv')
    es_ref = baseline.query('route == "A0" and window == "全期" and mode == "regular"').set_index('bps').daily_es95
    def replay(book, label, fee):
        path, orders, _, residual = dr.x1.replay(m,label,book,guard,fee)
        stats = metrics.risk_metrics(metrics.returns(path),rf,span)
        stats.update(fee_usd=path.cost.sum(),annual_turnover=path.turnover.iloc[1:].sum()/span,
                     accounting_residual_usd=residual,opening_trades=len(orders),
                     met_risk_gates=bool(stats['max_drawdown']<=.157748 and stats['daily_es95']<=es_ref[fee]*1.05),
                     met_four_numeric_gates=bool(stats['max_drawdown']<=.157748 and stats['daily_es95']<=es_ref[fee]*1.05
                                                  and stats['calmar']>=.7207 and stats['cagr']>=.113693))
        return stats,path

    census = []
    for ix, w in enumerate(slots):
        row = dict(grid_id=ix, version=f'rr2c-oracle-fixed-{ix}@{VERSION}',
                   feasible_months=int(valid[MODES[0]][:,ix].sum()),
                   feasible_months_parent_vol=int(valid[MODES[1]][:,ix].sum()),
                   **dict(zip(SLEEVES,recipes[ix],strict=True)))
        if all_month[MODES[0]][ix]:
            stats,_ = replay(dict.fromkeys(marks,w),row['version'],10)
            row.update(stats)
        census.append(row)
    fixed = pd.DataFrame(census)
    csv(out/'oracle_static_grid.csv',fixed)

    paths, records, targets = [], [], []
    def evaluate(key, picks, mode, freq, error, hidden):
        assert valid[mode][np.arange(len(marks)),picks].all()
        book = {t:slots[ix] for t,ix in zip(marks,picks,strict=True)}
        for i,(t,ix) in enumerate(zip(marks,picks,strict=True)):
            row = features[t]
            final = under_guard(recipes[ix],guard[t])
            rc = final * (row['cov'] @ final)
            equity_rc = rc[0]/rc[:5].sum() if final[:5].sum() else 0.
            targets.append(dict(route=key,decision=m.dates[t], grid_id=ix, observed_lookahead=not hidden[i],
                        parent_annual_vol=row['sigma'], proposal_annual_vol=np.sqrt(rc.sum()),
                        parent_equity_rc=row['euler'][0],proposal_equity_rc=equity_rc,
                        **dict(zip(SLEEVES,final,strict=True))))
        for fee in (5,10,20):
            stats,path = replay(book,key,fee)
            records.append(dict(route=key,version=key.lower()+'@'+VERSION, oracle_only=True, mode=mode,
                           decision_interval_months=freq, masked_forecast_fraction=error,
                           bps=fee, **stats))
            paths.append(path[['date','nav','cost','turnover',*['w_'+a for a in dr.ASSETS]]].assign(route=key,bps=fee))

    for tag,mode in zip(('HARD','VOL'),MODES,strict=True):
        allowed = fixed.loc[all_month[mode]]
        for label,subset in [('MAX',allowed),('RISK',allowed[allowed.met_risk_gates.eq(True)])]:
            if len(subset):
                ix = int(subset.sort_values(['cagr','grid_id'],ascending=[False,True]).grid_id.iloc[0])
                evaluate(f'O-STATIC-{tag}-{label}',np.full(len(marks),ix),mode,0,0.,np.zeros(len(marks),bool))
        for interval in (1,3,12):
            for err in ((0.,.25,.50,1.) if interval==1 else (0.,)):
                picks,hidden = dynamic_choices(m,marks,recipes,valid[mode],guard,interval,err)
                label = f'O-{tag}-M{interval}-ERR{round(100*err)}'
                evaluate(label,picks,mode,interval,err,hidden)
    csv(out/'oracle_comparison.csv',records)
    csv(out/'oracle_targets.csv',targets)
    csv(out/'oracle_nav.csv.gz',pd.concat(paths,ignore_index=True))
    (out/'oracle_methodology.md').write_text(
        '# RR-2C 事后配置空间\n\n'
        f'枚举风险资本配置的 10 个百分点格点，含 BIL 余额，共 {len(recipes)} 个组合。SPY 与 QQQ 等额归入股票组。'
        '股票组与美债组受 65% 上限限制，所以 10pp 格点在这两组的最高权重为 60%。黄金与商品各限 30%。'
        '每个月末在原 DBC 保护后的目标上计算股票 Euler 风险份额，上限为 55% 与该月 RB40 原有份额的较大值。'
        'VOL 路径另外约束含 BIL 的事前波动率不超过 RB40。资本与风险上限适用于计划目标，持有期允许市场价格引起的漂移。\n\n'
        f'共有 {int(all_month[MODES[0]].sum())} 个固定目标在全窗通过资本与股票风险约束，其中 {int(all_month[MODES[1]].sum())} 个也满足逐月母本波动上限。'
        '逐一使用原执行引擎核算全窗 10bp 净值，再取净年化最高组合。RISK 子集额外以历史回撤与 ES95 门槛筛选。'
        '固定是指每月恢复同一保护前目标，日频商品保护仍会改变实际仓位。成本敏感性对所选配置复算。'
        '固定域最优只覆盖以上格点；连续权重空间的全局最优值仍未确定。\n\n'
        '动态路径在未来 1、3 或 12 个月的整个选择周期内，先保留逐月通过约束的格点，使用下个开盘至下一选择期开盘的实际收益排序；'
        '样本末端按最后收盘估值。排序用选择时的受保护权重，实际收益按完整交易路径复算。较长周期内仍逐月再平衡。'
        '未来约束可行性和未来收益都带有事后信息。动态结果是特定理想选择规则的历史可行示例，未对全路径复利求全局最大值。\n\n'
        '月频误差实验预设种子 20261212，将精确前瞻收益向量在 25%、50%、100% 的月份替换为等时距历史收益估计。'
        '三种遮蔽程度使用嵌套月份，均维持当月相同可行集合。遮蔽比例衡量可用信息减少，不等于实际方向错误率。'
        '所有 Oracle、误差情景与事后固定赢家仅用于诊断。\n',encoding='utf8')
    return pd.DataFrame(records)
