"""Finite return-first study of the original SQQQ open-marked research proxy."""
import datetime as dt
import hashlib
import itertools
import math
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = Path(__file__).with_name('upstream')
sys.path.insert(0, str(UPSTREAM))
from sqqq_v12_weekly import simulate, full_week_endpoints
from sqqq_v14_leading_risk import risk_flags, make_schedule
from sqqq_v12_optimize import metrics
from sqqq_research import metric_summary
from tools.data_center.storage import Store, load_bars, canonical, atomic_write

COMMIT = 'dcbd9463bc3f4a0abeafafbe33f6487a8efe2709'
OUTPUT = ROOT / 'data/local/sqqq_research'
BASE = (.60, .20, 'W02_08')
GRID = tuple(itertools.product((.60, .70, .80, .90), (.20, .30, .40), ('W02_08', None)))


def load_inputs():
    store = Store(ROOT / 'data/local/data_center', read_only=True)
    rows = {s: load_bars(store, 'alpaca', 'us_equity', s, '2016-10-14',
                        '2026-10-14', adjustment='split', minimum=2500)
            for s in ('SQQQ', 'QQQ')}
    dates = [r['session'] for r in rows['SQQQ']]
    if dates != [r['session'] for r in rows['QQQ']]:
        raise ValueError('MISMATCHED_SESSIONS')
    import exchange_calendars as xc
    expected = [d.date().isoformat() for d in xc.get_calendar('XNYS').sessions_in_range(dates[0], dates[-1])]
    if dates != expected:
        raise ValueError('INCOMPLETE_XNYS_CALENDAR')
    bars = [dict(date=dt.date.fromisoformat(day), SQQQ=rows['SQQQ'][i]['open'],
                 SQQQ_close=rows['SQQQ'][i]['close'], QQQ=rows['QQQ'][i]['open'],
                 QQQ_close=rows['QQQ'][i]['close']) for i, day in enumerate(dates)]
    return bars, {s: hashlib.sha256(canonical(r)).hexdigest() for s, r in rows.items()}


def schedule_for(flags, spec, lag=False):
    target, cap, fast = spec
    if cap is None:
        return None
    schedule = make_schedule(flags, fast, cap, 0)
    if lag:
        dates = sorted(schedule)
        schedule = {d: ({'cap': None, 'label': 'LAG_WARMUP'} if i == 0 else schedule[dates[i-1]])
                    for i, d in enumerate(dates)}
    return schedule


def evaluate(bars, flags, spec, borrow=5., fees=3.6, lag=False):
    path, audit, trades, _, _ = simulate(bars, target=spec[0], borrow_pct=borrow,
        trade_bps=fees, guard_schedule=schedule_for(flags, spec, lag))
    return {'parameters': {'target': spec[0], 'defense': spec[1], 'fast': spec[2]},
            'full': metric_summary(path), 'train': metrics(path, '2016-01-01', '2023-12-31'),
            'test_seen_history': metrics(path, '2024-01-01', '2026-10-14'),
            'audit': audit, 'trades': len(trades)}


def select_train(rows):
    eligible = [r for r in rows if survives(r) and r['train'] and r['train']['terminal_wealth'] > 0]
    if not eligible:
        raise ValueError('NO_TRAIN_SURVIVOR')
    return max(eligible, key=lambda r: r['train']['cagr'])


def survives(row):
    """Ruin anywhere in the observed replay disqualifies a candidate."""
    return (not row['audit']['ruin']
            and math.isfinite(row['full']['terminal_wealth'])
            and row['full']['terminal_wealth'] > 0
            and math.isfinite(row['full']['mdd']) and row['full']['mdd'] > -1)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    # Freeze the finite experiment before reading market observations.
    plan = {'source_commit': COMMIT, 'grid': GRID, 'baseline': BASE,
            'objective': 'TRAIN_CAGR_MAX_NO_TRAIN_RUIN', 'split': '2024-01-01',
            'marking': 'DAILY_OPEN_PRICE_PROXY', 'automatic_orders_enabled': False}
    atomic_write(OUTPUT / 'plan.json', canonical(plan))
    bars, hashes = load_inputs()
    flags = risk_flags(bars, full_week_endpoints(bars))
    rows = [evaluate(bars, flags, spec) for spec in GRID]
    controls = [evaluate(bars, flags, (t, None, None)) for t in (.60, .70, .80, .90)]
    baseline = rows[GRID.index(BASE)]
    chosen = select_train(rows)
    surviving = [r for r in rows if not r['audit']['ruin']]
    best = max(surviving, key=lambda r: r['full']['cagr']) if surviving else None
    p = chosen['parameters']
    selected_spec = (p['target'], p['defense'], p['fast'])
    stresses = {label: {'selected': evaluate(bars, flags, selected_spec, **cost),
                       'baseline': evaluate(bars, flags, BASE, **cost)}
                for label, cost in [('borrow10', {'borrow': 10.}), ('fee30bps', {'fees': 30.}),
                                    ('guard_lag1week', {'lag': True})]}
    result = {'status': 'RETROSPECTIVE_PRICE_PROXY_ONLY', 'plan': plan,
        'first': str(bars[0]['date']), 'last': str(bars[-1]['date']), 'sessions': len(bars),
        'input_sha256': hashes, 'source_sha256': {f.name: hashlib.sha256(f.read_bytes()).hexdigest()
                                                for f in UPSTREAM.glob('*.py')},
        'baseline': baseline, 'selected_by_train_only': chosen,
        'full_history_best_NOT_CHAMPION': best, 'candidates': rows, 'no_guard_controls': controls,
        'stress': stresses, 'automatic_orders_enabled': False, 'champion_promoted': False,
        'economic_performance_verified': False, 'independent_oos': False}
    atomic_write(OUTPUT / 'result.json', canonical(result))
    atomic_write(OUTPUT / 'candidate.json', canonical({
        'strategy_id': 'sqqq-return-first-90-40-research',
        'parameters': p, 'trigger': 'QQQ_2W_RETURN_LE_MINUS_8PCT_OR_BELOW_MA200',
        'trend_risk_and_delayed_restore': True, 'selected_using': 'PRE_2024_TRAIN_CAGR',
        'source_commit': COMMIT, 'input_sha256': hashes,
        'automatic_orders_enabled': False, 'champion_promoted': False,
        'economic_performance_verified': False}))
    lines = ['# SQQQ 收益优先研究', '',
        f"样本：{result['first']}—{result['last']}，{len(bars)}交易日。每日开盘价格代理；不含分配款、保证金及盘中强平。",
        '全部历史已被观察，不是独立样本外；未修改冻结模板，未启用交易。', '',
        '| 方案 | 常态目标 | 防守目标 | 双周8%覆盖 | 年化代理 | 开盘净值最大回撤 | 最大敞口 | 净值归零 |',
        '|---|---:|---:|---|---:|---:|---:|---|']
    for label, row in [('冻结参考同口径', baseline), ('训练收益优先', chosen), ('全史最高（事后）', best)]:
        if row is None:
            continue
        p, m, a = row['parameters'], row['full'], row['audit']
        lines.append(f"| {label} | {p['target']:.0%} | {p['defense']:.0%} | {bool(p['fast'])} | {m['cagr']:.2%} | {m['mdd']:.2%} | {a['max_actual_short_exposure']:.2f}倍 | {a['ruin']} |")
    lines += ['', '## 时间片与压力', '', '```json', json.dumps({'train_selected': chosen,
        'stress': stresses}, ensure_ascii=False, indent=2), '```', '',
        '所有结果仍是研究候选；补空目标不是敞口上限，较高目标可导致净值耗尽。']
    atomic_write(OUTPUT / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print(json.dumps({k: result[k] for k in ('status', 'sessions', 'selected_by_train_only',
                                          'full_history_best_NOT_CHAMPION')}, ensure_ascii=True))


if __name__ == '__main__':
    main()
