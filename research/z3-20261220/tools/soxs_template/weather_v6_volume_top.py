"""Ablate SOXX volume and reversal signals for V6 portfolio reductions."""

from datetime import datetime
from pathlib import Path
from statistics import mean, median

from tools.data_center.storage import UTC, atomic_write
from . import weather_independent_v6_limits as v6, weather_v6_soxx_right_left as prior
from .current_independent_monitor import load_active
from .d1_parameter_study import bound
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


STUDY = 'weather_v6_volume_top'
SOURCE = 'weather_v6_soxx_right_left_20261126T060646_927653Z'
SETTINGS = dict(volume_lookback=20, near_peak=.95, highest_lookback=20, wick_min=.45,
                wick_close_max=.40, rejection_drop=.004, overheat_lookback=10, overheat_rsi=60,
                overheat_z=.75, rsi_delta=2., z_delta=.25, rejection_rvol=1.25,
                peak_volume_ratio=.80, peak_volume_max=.95, break_rvol=1.30,
                break_low_days=5, break_mean=10, break_near_peak=.92, break_rsi=50., break_z=-.50,
                event_horizons=[5, 10], event_drop=.05)
CASES = {
    'v6': ('原 V6', None, None, None),
    'left75': ('原顶背离减至 0.75 倍，右侧恢复', 'old_top', .75, None),
    'left75_5': ('原顶背离，最多减仓 5 日', 'old_top', .75, 5),
    'reject_price': ('冲高回落，仅价格', 'reject_price', .75, 5),
    'reject_tech': ('冲高回落＋MACD/RSI/Z', 'reject_tech', .75, 5),
    'reject_volume': ('放量冲高回落＋MACD/RSI/Z', 'reject_volume', .75, 5),
    'dry_peak': ('新高缩量＋原顶背离', 'dry_peak', .75, 5),
    'break_price': ('高位破位，仅价格', 'break_price', .75, 5),
    'break_tech': ('高位破位＋MACD/RSI/Z', 'break_tech', .75, 5),
    'break_volume': ('放量破位＋MACD/RSI/Z', 'break_volume', .75, 5),
    'either75': ('量价逃顶或放量破位，0.75 倍最多 5 日', 'either', .75, 5),
    'either90': ('量价逃顶或放量破位，0.90 倍最多 5 日', 'either', .90, 5),
    'either75_10': ('量价逃顶或放量破位，0.75 倍最多 10 日', 'either', .75, 10),
}


def build_signals(bars, history):
    p = SETTINGS
    technical = prior.daily_features(bars, history)
    original = prior.signals(bars, technical, history)
    dollars = {d: float(bars[d]['volume'])*bars[d]['close'] for d in history}
    if any(value <= 0 for value in dollars.values()):
        raise ValueError('SOXX daily turnover must be positive')
    n = p['volume_lookback']
    turnover = {d: dollars[d]/median(dollars[k] for k in history[i-n:i]) for i,d in enumerate(history) if i>=n}
    recent = prior.PARAMETERS['recent_pivot_days']
    lookback = recent + prior.PARAMETERS['older_pivot_days']
    signals = {}
    for i, d in enumerate(history):
        if d not in original:
            continue
        day, previous = bars[d], bars[history[i-1]]
        x, y, y2 = (technical[history[i-j]] for j in range(3))
        indicator_span = [technical[k] for k in history[i-p['overheat_lookback']:i]]
        peak = max(history[i-recent:i], key=lambda k: bars[k]['high'])
        old_peak = max(history[i-lookback:i-recent], key=lambda k: bars[k]['high'])
        high = max(bars[k]['high'] for k in history[i-p['highest_lookback']:i])
        span = day['high']-day['low']
        had_heat = max(t['rsi'] for t in indicator_span)>=p['overheat_rsi'] or max(t['z'] for t in indicator_span)>=p['overheat_z']
        weakens = y['rsi']-x['rsi']>=p['rsi_delta'] or y['z']-x['z']>=p['z_delta']
        divergence = bars[peak]['high'] > bars[old_peak]['high'] and technical[peak]['hist'] < technical[old_peak]['hist']
        fade = x['hist'] < y['hist'] < y2['hist'] or divergence
        reject_price = (day['high']/high >= p['near_peak'] and span>0
                        and (day['high']-max(day['open'], day['close']))/span >= p['wick_min']
                        and (day['close']-day['low'])/span <= p['wick_close_max']
                        and day['close']/previous['close'] <= 1-p['rejection_drop'])
        reject_tech = reject_price and had_heat and weakens and fade
        reject_volume = reject_tech and turnover[d]>=p['rejection_rvol']

        dry_peak = (original[d]['left'] and turnover[peak] <= p['peak_volume_max']
                    and turnover[peak] <= p['peak_volume_ratio']*turnover[old_peak])
        close = day['close']
        old_closes = [bars[k]['close'] for k in history[i-p['break_low_days']:i]]
        recovery_mean = mean(bars[k]['close'] for k in history[i+1-p['break_mean']:i+1])
        break_price = close < min(old_closes) and close < recovery_mean and close/high>=p['break_near_peak']
        break_tech = (break_price and x['hist']<y['hist'] and weakens
                      and (x['rsi']<p['break_rsi'] or x['z']<p['break_z']))
        break_volume = break_tech and turnover[d]>=p['break_rvol']
        signals[d] = {**original[d], 'old_top': original[d]['left'], 'rvol': turnover[d],
            'reject_price': reject_price, 'reject_tech': reject_tech, 'reject_volume': reject_volume,
            'dry_peak': dry_peak, 'break_price': break_price, 'break_tech': break_tech,
            'break_volume': break_volume, 'either': reject_volume or dry_peak or break_volume}
    return signals


def sized_plans(days, previous, plans, signals, marker, cap, hold):
    if hold is None:
        return prior.size_targets(days, previous, plans, signals, cap)
    new_plans, events = plans.copy(), {}
    expires = None
    prior_warning = False
    for i, day in enumerate(days):
        closed = previous[day]
        flags = signals[closed]
        warning = flags[marker]
        start = warning and not prior_warning
        was_active = expires is not None
        if start:
            expires = i+hold
        elif expires is not None and (i>=expires or flags['right']):
            expires = None
        active = expires is not None
        if active:
            new_plans[closed] = min(cap, plans.get(closed, 1.))
        if was_active != active:
            events[day] = 'cut' if active else 'restore'
        prior_warning = warning
    return new_plans, events


def event_study(days, previous, bars, signals, windows):
    fields = list(dict.fromkeys(field for _,field,_,_ in CASES.values() if field))
    out = {}
    for name in ('full', 'etf_proxy', 'holdout', 'native', 'validation'):
        start, end = windows[name]
        out[name] = {}
        for field in fields:
            out[name][field] = {}
            for horizon in SETTINGS['event_horizons']:
                trade_ids = [i for i,d in enumerate(days[:-horizon+1]) if start<=d
                             and days[i+horizon-1]<=end and signals[previous[d]][field]
                             and (i==0 or not signals[previous[days[i-1]]][field])]
                moves, drops = [], []
                for i in trade_ids:
                    anchor = bars[days[i]]['open']
                    following = [bars[d] for d in days[i:i+horizon]]
                    moves.append(following[-1]['close']/anchor - 1)
                    drops.append(min(row['low'] for row in following)/anchor - 1)
                out[name][field][str(horizon)] = dict(count=len(moves), median_return=median(moves) if moves else None,
                    hit_rate=mean(drop<=-SETTINGS['event_drop'] for drop in drops) if drops else None)
    return out


def research_scoring(results):
    out = {}
    for case in CASES:
        changes = {w: min(r[case]['metrics'][w]['calmar']-r['v6']['metrics'][w]['calmar'] for r in results.values())
                   for w in ('train', 'full', 'holdout', 'native')}
        out[case] = dict(worst_cost_calmar_delta=changes)
    return out


def run():
    root = v6.V5.ROOT
    _, source, registered, evidence = bound(root, SOURCE)
    active, _, path = load_active(v6.ACTIVE, version=v6.VERSION)
    if source['baseline_sha256']!=sha(path):
        raise ValueError('Registered V6 differs from the sealed earlier exit study')
    for path_used in (Path(__file__).resolve(), Path(bound.__code__.co_filename).resolve()):
        evidence[str(path_used)] = sha(path_used)
    verify_hashes(evidence)
    windows, costs = source['windows'], source['costs']
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder, 'protocol.json', dict(strategy_id=STUDY, source_run=SOURCE, baseline=v6.VERSION,
        baseline_sha256=sha(path), windows=windows, costs=costs, initial_equity=source['initial_equity'],
        parameters=dict(cases=CASES, indicators=prior.PARAMETERS, settings=SETTINGS,
                        gross_cap=v6.V5.PARAMETERS['opening_gross_cap']),
        data_visibility=dict(as_of=active['through_date'], contract_from=v6.V5.FIRST, hashes=evidence,
            signal='已完成的 SOXX 复权日线。相对量为同一拆股口径日成交股数乘收盘价，除以前 20 个交易日中位数。'
                   '只用收盘时已见行情。不把回报标签送入信号。'),
        execution='原 V6 普通委托和成交保持。逃顶于下一常规开盘限制整个组合资金份额，包含 SPY，沿用 V6 外层成本与 170% 总名义上限。'
                  '相同信号连续成立只触发一次，下一次新信号可重新计时。限期内遇原右侧确认可提前恢复。'
                  '无时限的原逃顶对照保持既有复权、右侧恢复和开盘回放。',
        scoring='同成本比较全周期、2017–2023、2024 起和真实合约最大收盘回撤、收益、Calmar。'
                '按冻结 2017–2023 窗口四成本最差 Calmar 增量排序。事件研究以次开为起点，观察后 5/10 日价格，'
                '统计最大下探超过 5% 的比例及期末中位收益。完整历史窗均为回看。'))
    digest = sha(folder/'protocol.json')
    print('RUN', folder, flush=True)
    try:
        bundle = v6.load_bundle()
        days, previous, history = bundle['sample'], bundle['previous'], bundle['days']
        bars = bundle['market']['SOXX']
        signals = build_signals(bars, history)
        cut = history.index(v6.V5.FIRST)
        assert build_signals(bars, history[:cut]) == {d: r for d,r in signals.items() if d < v6.V5.FIRST}
        assert all(previous[d] in signals for d in days) and bundle['end']==active['through_date']
        results = {}
        for cost, terms in costs.items():
            base, _, market, _, plans, *_ = v6.replay(bundle, v6.scenario_inputs(bundle, cost))
            results[cost] = {}
            for case, (_, marker, cap, hold) in CASES.items():
                book, changes = base, {}
                if cap is not None:
                    adjusted, changes = sized_plans(days, previous, plans, signals, marker, cap, hold)
                    book = v6.V5.capped_replay(days, market, adjusted, gross_cap=v6.V5.PARAMETERS['opening_gross_cap'],
                        trade_fee=terms['external_trade_fee'], borrow_rate=terms['external_borrow'])
                if book['status']!='ok':
                    raise ValueError(f'Portfolio replay failed {cost}/{case}')
                metrics = prior.score_replay(book['ledger'], windows)
                if case in ('v6', 'left75'):
                    comparison = registered['scenarios'][cost][case]
                    assert metrics==comparison['metrics'] and changes==comparison['next_open_changes']
                activity = {name: dict(cuts=sum(start<=d<=end and event=='cut' for d,event in changes.items()),
                                       capped=sum(start<=r['date']<=end and r['target']==cap for r in book['ledger']))
                            for name,(start,end) in windows.items()}
                results[cost][case] = dict(metrics=metrics, activity=activity, next_open_changes=changes, costs=book['costs'])
            print('DONE', cost, flush=True)
        publish(folder, digest, windows, results, event_study(days, previous, bars, signals, windows))
    except Exception as exc:
        save(folder, 'failed_run.json', dict(protocol_sha256=digest, error=type(exc).__name__, detail=str(exc)))
        raise
    print('COMPLETE', folder, flush=True)


def publish(folder, digest, windows, results, events):
    scoring = research_scoring(results)
    save(folder, 'results.json', dict(strategy_id=STUDY, protocol_sha256=digest, baselines_verified=True,
        windows=windows, scenarios=results, event_study=events, comparison=scoring))
    lines = ['# V6 量价逃顶研究', '',
             '|方案|全期累计收益|全期年化|全期最大收盘回撤|全期 Calmar|合约段收益|合约段回撤|合约段减仓次数|压力合约段收益|',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for case, (label, *_) in CASES.items():
        row = results['main'][case]
        full, native = [row['metrics'][w] for w in ('full', 'native')]
        adverse = results['stress'][case]['metrics']['native']
        lines.append(f'|{label}|{full["return_in_window"]:.2%}|{full["cagr"]:.2%}|{full["drawdown"]:.2%}|'
                     f'{full["calmar"]:.2f}|{native["return_in_window"]:.2%}|{native["drawdown"]:.2%}|'
                     f'{row["activity"]["native"]["cuts"]}|{adverse["return_in_window"]:.2%}|')
    atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode('utf-8'))


if __name__=='__main__':
    run()
