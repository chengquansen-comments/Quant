"""Compare daily leverage caps and four-hour reduction rules against frozen JM1."""
import datetime as dt
import json
import math
from pathlib import Path
from statistics import fmean, stdev

from tools.data_center.storage import UTC, atomic_write, canonical
from . import eth_sol_bollinger as bollinger
from . import eth_sol_cycle_roll as prior
from . import eth_sol_leverage_book as book
from . import jm1


ROOT = prior.ROOT.parent / 'eth_sol_leverage_guard'
VOL_DAYS, VOL_HISTORY, VOL_QUANTILE = 20, 60, .75
CASES = {
    'jm1': ('JM1 原版', 'none', False, False),
    'daily_cap': ('双腿满档限至 2.5 倍', 'all', False, False),
    'volatile_cap': ('高波动日限至 2.5 倍', 'high_vol', False, False),
    'shock': ('四小时同步急跌', 'none', True, False),
    'gross': ('四小时杠杆超标', 'none', False, True),
    'either': ('四小时任一条件', 'none', True, True),
    'combined': ('高波动限额＋四小时任一条件', 'high_vol', True, True),
}
CRASH_OPEN = bollinger.to_stamp('2021-01-10 20:00')
CRASH_FIRST_ALERT = bollinger.to_stamp('2021-01-11 04:00')
CRASH_STOP = bollinger.to_stamp('2021-01-12 20:00')


def volatility_days(daily):
    returns, vol_history = [], []
    latest = None
    signals = {}
    for day, values in daily.items():
        if latest is not None:
            returns.append(fmean(values[s] / latest[s] - 1 for s in book.SYMBOLS))
        latest = values
        if len(returns) < VOL_DAYS:
            continue
        vol = stdev(returns[-VOL_DAYS:]) * math.sqrt(365.25)
        if len(vol_history) >= VOL_HISTORY:
            limit = sorted(vol_history[-VOL_HISTORY:])[math.ceil(VOL_QUANTILE * VOL_HISTORY) - 1]
            signals[day] = dict(volatility=vol, limit=limit, active=vol > limit)
        vol_history.append(vol)
    return signals


def risk_metrics(account, start, stop):
    result = prior.summary(account, start, stop)
    if 'metrics' not in result:
        return result
    ledger = account['ledger']
    returns = [b['nav'] / a['nav'] - 1 for a, b in zip(ledger, ledger[1:])]
    annualizer = math.sqrt(365.25)
    volatility = annualizer * stdev(returns)
    result['metrics'].update(volatility=volatility, sharpe=365.25 * fmean(returns) / volatility,
                             worst_daily_return=min(returns))
    return result


def crash_metrics(diag):
    records = {row['timestamp']: row for row in diag['audit']}
    opening = records[CRASH_OPEN]['opening']['equity']
    alert_equity = records[CRASH_FIRST_ALERT]['opening']['equity']
    close = records[CRASH_OPEN + book.DAY - book.STEP]['closing']['equity']
    rebound = records[CRASH_STOP - book.STEP]['closing']['equity']
    prior_alerts = [row for row in diag['alerts'] if row['execution_timestamp'] < CRASH_OPEN]
    return dict(before_first_reduction_point=alert_equity / opening - 1.,
                after_first_reduction_point=close / alert_equity - 1.,
                crash_session=close / opening - 1., following_session=rebound / close - 1.,
                opening_leverage=records[CRASH_OPEN]['after_fill']['gross_leverage'],
                last_prior_alert=prior_alerts[-1] if prior_alerts else None,
                first_alert=next((row for row in diag['alerts']
                                  if CRASH_OPEN <= row['execution_timestamp'] < CRASH_STOP), None))


def report(protocol, results, crash):
    lines = ['# JM1 双腿杠杆保护回测', '',
             '双腿日线目标同时为 3 倍时，测试常设 2.5 倍总目标、波动率高时才限额，以及四小时保护。'
             '四小时保护在双币单根均跌至少 5%，或实际总名义超过净值 3.5 倍时触发，'
             '按类型单测及合并测试。下一根开盘降至最多 2.2 倍，保护至少持续 24 小时。', '',
             '各窗口独立起算，主／压力成本每边滑点为 0.05%／0.25%，手续费每边 0.05%，计入实际资金费。'
             '波动率及夏普用 UTC 20:00 日收益年化，收益基准取零。', '']
    for label, costs in results.items():
        start, end = protocol['windows'][label]
        lines.extend([f'## {start} 至 {end} UTC', '',
                      '| 方案 | 每边滑点 | 年化 | 最大回撤 | Calmar | 夏普率 | 年化波动率 | 最差单日 | 盘内／日调仓触发成交次数 |',
                      '|---|---:|---:|---:|---:|---:|---:|---:|---:|'])
        for cost, scenarios in costs.items():
            for name, scenario in scenarios.items():
                m = scenario.get('metrics')
                if m is None:
                    hit = prior.utc_time(scenario['margin_event']['timestamp'])
                    values = [f'触线中止（{hit} UTC）', '—', '—', '—', '—', '—']
                else:
                    values = [f'{m["cagr"]:.2%}', f'{m["drawdown"]:.2%}', f'{m["calmar"]:.3f}',
                              f'{m["sharpe"]:.3f}', f'{m["volatility"]:.2%}', f'{m["worst_daily_return"]:.2%}']
                row = [CASES[name][0], f'{protocol["slippage"][cost]:.2%}', *values,
                       f'{scenario["intraday_reductions"]}／{scenario["daily_guard_fills"]}']
                lines.append('| ' + ' | '.join(row) + ' |')
        lines.append('')
    lines.extend(['## 2021 年 1 月 11 日急跌 · 主成本', '',
                  '盘初为前一日 20:00 UTC。04:00 是本交易日第一个同步急跌或实际杠杆超标的可减仓开盘。'
                  '盘初实际杠杆取成交后数值，保护可能已在前一个交易日触发。前后两段各按本段起点的账户净值计算。', '',
                  '| 方案 | 盘初杠杆 | 04:00 减仓点前 | 减仓点后至日收盘 | 当日合计 | 下一日反弹 |',
                  '|---|---:|---:|---:|---:|---:|'])
    for name, stats in crash['main'].items():
        row = [CASES[name][0], f'{stats["opening_leverage"]:.2f} 倍', *(f'{stats[key]:.2%}' for key in (
            'before_first_reduction_point', 'after_first_reduction_point', 'crash_session', 'following_session'))]
        lines.append('| ' + ' | '.join(row) + ' |')
    return '\n'.join(lines) + '\n'


def run(folder):
    frozen = jm1.verify_replay()
    source = json.loads((jm1.SOURCE / 'protocol.json').read_bytes())
    target = json.loads((jm1.SOURCE / 'targets.json').read_bytes())[jm1.CASE]
    markets, evidence = prior.inputs.load_market()
    if evidence != source['evidence'] or prior.sha(prior.btc.SPOT) != source['btc_spot_sha256']:
        raise ValueError('Market inputs differ from JM1')
    daily = {s: {d: close for d, close, _, _, _ in bollinger.daily_bars(s, bars)} for s, bars in markets.items()}
    dates = list(daily[book.SYMBOLS[0]])
    if any(list(series) != dates for series in daily.values()):
        raise ValueError('Daily volatility inputs are not aligned')
    vol = volatility_days({d: {s: daily[s][d] for s in book.SYMBOLS} for d in dates})
    cap_days = {'none': set(), 'all': set(target), 'high_vol': {d for d, row in vol.items() if row['active']}}
    protocol = {k: source[k] for k in ('symbols', 'weight_per_leg', 'windows', 'seed_usdt', 'fee',
                                        'slippage', 'maintenance', 'drift', 'decision', 'funding', 'risk',
                                        'evidence', 'btc_spot_sha256')}
    protocol.update(jm1_evidence=jm1.SOURCE_HASHES, cases=CASES, daily_cap=book.DAILY_CAP,
                    volatility_days=VOL_DAYS, volatility_reference_days=VOL_HISTORY, volatility_quantile=VOL_QUANTILE,
                    shock_threshold=book.SHOCK_ALERT, leverage_threshold=book.DRIFT_ALERT,
                    emergency_cap=book.EMERGENCY_CAP, minimum_protection_hours=24,
                    code_sha256={**frozen['code_sha256'], Path(__file__).name: prior.sha(__file__),
                                 Path(book.__file__).name: prior.sha(book.__file__)})
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    atomic_write(folder / 'volatility.json', canonical(vol))
    results, crash = {}, {}
    for label, (left, right) in protocol['windows'].items():
        start, stop = bollinger.to_stamp(left), bollinger.to_stamp(right)
        window = {s: [r for r in bars if start <= r[0] < stop] for s, bars in markets.items()}
        results[label] = {}
        for cost, slip in protocol['slippage'].items():
            results[label][cost] = {}
            for name, (_, cap, shock, drift) in CASES.items():
                account, diag = book.replay(window, target, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                                             maintenance=protocol['maintenance'], drift=protocol['drift'],
                                             cap_days=cap_days[cap], shock_guard=shock, drift_guard=drift,
                                             audit_start=CRASH_OPEN, audit_stop=CRASH_STOP)
                data = canonical(account)
                if name == 'jm1' and data != (jm1.SOURCE / f'{label}_{cost}_{jm1.CASE}.json').read_bytes():
                    raise ValueError(f'Four-hour book did not reproduce JM1 in {label}/{cost}')
                metric = risk_metrics(account, start, stop)
                metric['intraday_reductions'] = sum(d['fills'] > 0 and
                    d['execution_timestamp'] % book.DAY != book.OFFSET for d in diag['alerts'])
                metric['daily_guard_fills'] = sum(d['fills'] > 0 and
                    d['execution_timestamp'] % book.DAY == book.OFFSET for d in diag['alerts'])
                metric['daily_cap_eligible_days'] = sum(start <= bollinger.to_stamp(f'{d} 20:00') < stop
                    and all(w == 1.5 for w in target[d].values()) for d in cap_days[cap] & target.keys())
                if label == 'full' and len(diag['audit']) == (CRASH_STOP - CRASH_OPEN) // book.STEP:
                    crash.setdefault(cost, {})[name] = crash_metrics(diag)
                results[label][cost][name] = metric
                atomic_write(folder / f'{label}_{cost}_{name}.json', data)
                atomic_write(folder / f'{label}_{cost}_{name}_protection.json', canonical(diag))
    atomic_write(folder / 'results.json', canonical(dict(evaluation=results, crash_event=crash)))
    atomic_write(folder / 'report.md', report(protocol, results, crash).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
