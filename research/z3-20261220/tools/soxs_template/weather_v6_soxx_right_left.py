"""Research V6 entries after a SOXX recovery and reductions after a topping divergence."""

from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import mean
from types import FunctionType, SimpleNamespace

from tools.data_center.storage import UTC, atomic_write
from . import weather_bn_substitute_full_study as full_study
from . import weather_independent_v6_limits as v6
from .backtest_catalog import read_json
from .current_independent_monitor import load_active
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant
from .weather_v6_daily_technicals import daily_features


STUDY = 'weather_v6_soxx_right_left'
GAUGES = ('SOXX', 'SMH')
PARAMETERS = dict(macd=[12, 26, 9], rsi_period=14, z_period=20, indicator_warmup=60,
                  older_pivot_days=10, recent_pivot_days=5, confirmation_breakout_days=2,
                  confirmation_mean_days=5, bottom_rsi=45, bottom_z=-.75, reversal_rsi=2.,
                  reversal_z=.25, trend_rsi=55, trend_z=.50, top_rsi=60, top_z=.75,
                  top_max_pullback=.025, top_mean_days=20)
CASES = {
    'v6': (None, None, False),
    'right': ('right', None, False),
    'right_strict': ('right_strict', None, False),
    'left75': (None, .75, False),
    'both75': ('right', .75, False),
    'both50': ('right', .50, False),
    'right_attack': (None, None, True),
    'both_attack75': (None, .75, True),
}
LABELS = ('原 V6', '右侧确认加仓', '仅底背离确认才加仓', '左侧减至 0.75 倍',
          '双侧，减至 0.75 倍', '双侧，减至 0.50 倍', '右侧只确认 1.25 倍进攻', '右侧只确认 1.25 倍，左减至 0.75 倍')
VETO = 'SOXX_RIGHT_VETO'


def signals(bars, daily, days):
    p = PARAMETERS
    recent = p['recent_pivot_days']
    history = p['older_pivot_days'] + recent
    first = next(i for i, day in enumerate(days) if day in daily)
    out = {}
    for i in range(first + history, len(days)):
        day = days[i]
        old, new = days[i-history:i-recent], days[i-recent:i]
        old_low = min(old, key=lambda d: bars[d]['low'])
        low = min(new, key=lambda d: bars[d]['low'])
        old_high = max(old, key=lambda d: bars[d]['high'])
        high = max(new, key=lambda d: bars[d]['high'])
        today, prior = daily[day], daily[days[i-1]]
        close = bars[day]['close']

        bullish = bars[low]['low'] < bars[old_low]['low'] and daily[low]['hist'] > daily[old_low]['hist']
        from_low = ((daily[low]['rsi'] <= p['bottom_rsi'] and today['rsi']-prior['rsi'] >= p['reversal_rsi'])
                    or (daily[low]['z'] <= p['bottom_z'] and today['z']-prior['z'] >= p['reversal_z']))
        breakout = close > max(bars[d]['close'] for d in days[i-p['confirmation_breakout_days']:i])
        recovery = breakout and close > mean(bars[d]['close'] for d in days[i+1-p['confirmation_mean_days']:i+1])
        bottom = recovery and bullish and from_low
        continuation = recovery and today['hist'] > 0 and today['rsi'] >= p['trend_rsi'] and today['z'] >= p['trend_z']

        bearish = bars[high]['high'] > bars[old_high]['high'] and daily[high]['hist'] < daily[old_high]['hist']
        from_high = ((daily[high]['rsi'] >= p['top_rsi'] and prior['rsi']-today['rsi'] >= p['reversal_rsi'])
                     or (daily[high]['z'] >= p['top_z'] and prior['z']-today['z'] >= p['reversal_z']))
        near_high = close / bars[high]['high'] >= 1-p['top_max_pullback']
        above_mean = close > mean(bars[d]['close'] for d in days[i+1-p['top_mean_days']:i+1])
        out[day] = dict(right=bottom or continuation, right_strict=bottom,
                        left=bearish and from_high and near_high and above_mean)
    return out


def size_targets(days, previous, plans, signal, cap, confirm_attack=False):
    adjusted, changes = plans.copy(), {}
    capped = False
    for day in days:
        prior = previous[day]
        flags = signal.get(prior)
        if cap is not None and flags:
            next_capped = flags['left'] or (capped and not flags['right'])
            if next_capped != capped:
                changes[day] = 'cut' if next_capped else 'restore'
            capped = next_capped
        if capped:
            adjusted[prior] = min(cap, plans.get(prior, 1.))
        elif confirm_attack and flags and (flags['left'] or not flags['right']) and plans.get(prior, 1.) > 1.:
            adjusted[prior] = 1.
    return adjusted, changes


def gated_replay(bundle, inputs, signal, mode):
    parent = v6.tail.build_replay(bundle['v6_estimates'], v6.POLICY, bundle['v6_calendar'])
    exchange = parent.__globals__['ContinuousQuoteExchange']
    short = v6.V5.limit.short_leg
    blocked = []

    def veto(day, gauge):
        return gauge in GAUGES and day in signal and (signal[day]['left'] or not signal[day][mode])

    def short_account(*args, risk_control, gauge, **kwargs):
        # The ETF short ledger issues opening fills directly from prior-close intents.
        def gate_pending(day, close, shares, nav, pending, state):
            order = risk_control(day, close, shares, nav, pending, state)
            if order and order['quantity'] > 0 and veto(day, gauge):
                blocked.append((day, 'short'))
                return None
            return order

        return short.short_account(*args, risk_control=gate_pending, gauge=gauge, **kwargs)

    builder = FunctionType(short.partial_replay.__code__, {**short.partial_replay.__globals__, 'short_account': short_account})
    limit = SimpleNamespace(**{**vars(v6.V5.limit), 'short_leg': SimpleNamespace(short_replay=builder())})

    class RightSideExchange(exchange):
        def slices(self, asset, quantity, prior, day, role, gauge, reducing):
            if role == 'long' and asset in ('SOXL', 'SOXS') and not reducing and veto(prior, gauge):
                if prior != bundle['previous'][day]:
                    raise ValueError('SOXX gate must use the preceding completed session')
                blocked.append((prior, 'long'))
                anchor = self.fixed.limit_price(asset, quantity, prior, day)
                return dict(fills=[], attempts=[dict(phase='signal', limit=anchor, quantity=quantity, reason=VETO)])
            return super().slices(asset, quantity, prior, day, role, gauge, reducing)

    replay = FunctionType(parent.__code__, {**parent.__globals__, 'ContinuousQuoteExchange': RightSideExchange, 'limit': limit})
    return replay(bundle, inputs), blocked


def window_activity(days, previous, windows, signal, blocked, changes, book, cap):
    session = {previous[day]: day for day in days}
    out = {}
    for name, (start, end) in windows.items():
        window = [d for d in days if start <= d <= end]
        flags = [signal[previous[d]] for d in window if previous[d] in signal]
        vetoes = Counter(leg for prior, leg in blocked if start <= session.get(prior, '') <= end)
        out[name] = dict(sessions=len(window), observed=len(flags),
                         right=sum(r['right'] and not r['left'] for r in flags),
                         bottom=sum(r['right_strict'] and not r['left'] for r in flags),
                         left=sum(r['left'] for r in flags), veto_long=vetoes['long'], veto_short=vetoes['short'],
                         cuts=sum(changes.get(d) == 'cut' for d in window),
                         restores=sum(changes.get(d) == 'restore' for d in window),
                         capped_sessions=sum(start <= r['date'] <= end and r['target'] == cap for r in book['ledger']))
    return out


def score_replay(ledger, windows):
    # Flat windows from rare entries have undefined Sharpe.
    score = local_variant(full_study.score,
        "        stats['sharpe_3pct'] = math.sqrt(252)*(statistics.mean(returns)-RF)/statistics.stdev(returns)",
        "        volatility = statistics.stdev(returns)\n"
        "        stats['sharpe_3pct'] = math.sqrt(252)*(statistics.mean(returns)-RF)/volatility if volatility else None")
    original = v6.V5.limit.lab.metrics
    metrics = FunctionType(original.__code__, {**original.__globals__, 'champion': SimpleNamespace(full=SimpleNamespace(score=score))})
    return metrics(ledger, windows)


def run():
    record, _, path = load_active(v6.ACTIVE, version=v6.VERSION)
    source_folder = Path(record['ledger']).parent
    protocol = read_json(source_folder/'protocol.json')
    source = read_json(source_folder/'results.json')
    binding = read_json(v6.V5.ROOT/'backtest_catalog'/source_folder.name/'backtest_record.json')
    refs = {str(source_folder/name): digest for name, digest in binding['artifacts_sha256'].items()}
    if source['protocol_sha256'] != refs[str(source_folder/'protocol.json')]:
        raise ValueError('V6 source replay is not bound to its frozen protocol')
    dependencies = (Path(__file__).resolve(), Path(daily_features.__code__.co_filename).resolve(), path)
    evidence = {**record['inputs'], **record['evidence'], **refs, **{str(p): sha(p) for p in dependencies}}
    verify_hashes(evidence)
    folder = v6.V5.ROOT/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    windows, costs = protocol['windows'], protocol['costs']
    save(folder, 'protocol.json', dict(
        strategy_id=STUDY, baseline=v6.VERSION, source_run=source_folder.name, baseline_sha256=sha(path),
        windows=windows, costs=costs, initial_equity=protocol['initial_equity'],
        parameters=dict(indicators=PARAMETERS, cases=CASES, opening_gross_cap=v6.V5.PARAMETERS['opening_gross_cap']),
        data_visibility=dict(as_of=record['through_date'], hashes=evidence, contract_from=v6.V5.FIRST,
                             signal='SOXX 已完成的复权日线。高低点取前 15 日两段极值，以极值日收盘后的 MACD 柱衡量背离。'),
        execution='右侧仅裁决 V6 新增半导体敞口，卖空 SOXS 与买入 SOXL 同向，原减仓及 SPY 指令照常。'
                  '底背离且 RSI 或 Z-score 转升，或三指标确认趋势延续，两者都要收盘站上前两日收盘最高价和五日均线。'
                  '左侧在顶背离且 RSI 或 Z-score 转弱时触发，还须站在 20 日均线以上且距近期峰值不超 2.5%。'
                  '左侧信号优先，下一常规盘开盘将组合持有份额上限压到指定倍数，后续右侧确认后解除。'
                  '另测右侧只决定能否使用原 1.25 倍进攻，无确认时限制为 1 倍，底层委托继续由 V6 决定。'
                  '组合调整按原 V6 外层开盘估值与成本模拟，包含防守份额，普通合约订单仍走原 V6 两段挂单。',
        scoring='各窗口报告累计、年化、收盘回撤及 Calmar，重点看主成本、压力成本、ETF 代理段和真实合约段。'
                '历史窗口用作回看，参数在本次回放前冻结。'))
    protocol_hash = sha(folder/'protocol.json')
    print('RUN', folder, flush=True)
    try:
        bundle = v6.load_bundle()
        days, previous = bundle['sample'], bundle['previous']
        bars, history = bundle['market']['SOXX'], bundle['days']
        daily = daily_features(bars, history)
        signal = signals(bars, daily, history)
        split = history.index(v6.V5.FIRST)
        assert signals(bars, daily, history[:split]) == {d: flags for d, flags in signal.items() if d < v6.V5.FIRST}
        assert bundle['end'] == record['through_date'] and all(previous[d] in signal for d in days)

        results = {}
        for cost, terms in costs.items():
            inputs = v6.scenario_inputs(bundle, cost)
            baseline = v6.replay(bundle, inputs)
            replays = {None: (baseline, []),
                       'right': gated_replay(bundle, inputs, signal, 'right'),
                       'right_strict': gated_replay(bundle, inputs, signal, 'right_strict')}
            results[cost] = {}
            for name, (mode, cap, confirm_attack) in CASES.items():
                (book, _, market, _, plans, *_), blocked = replays[mode]
                changes = {}
                if cap is not None or confirm_attack:
                    targets, changes = size_targets(days, previous, plans, signal, cap, confirm_attack)
                    book = v6.V5.capped_replay(days, market, targets, gross_cap=v6.V5.PARAMETERS['opening_gross_cap'],
                                               trade_fee=terms['external_trade_fee'], borrow_rate=terms['external_borrow'])
                if book['status'] != 'ok':
                    raise ValueError(f'{cost} {name} replay failed: {book.get("failure")}')
                metrics = score_replay(book['ledger'], windows)
                if name == 'v6' and metrics != source['scenarios'][cost]['metrics']:
                    raise ValueError(f'{cost} registered V6 did not reproduce')
                activity = window_activity(days, previous, windows, signal, blocked, changes, book, cap)
                results[cost][name] = dict(metrics=metrics, activity=activity, costs=book['costs'],
                                           next_open_changes=changes)
                print('DONE', cost, name, f'{metrics["full"]["calmar"]:.4f}', flush=True)

        save(folder, 'results.json', dict(strategy_id=STUDY, protocol_sha256=protocol_hash,
             baseline_verified=True, windows=windows, scenarios=results))
        lines = ['# 半导体晴雨 V6 的 SOXX 右侧加仓与左侧减仓', '',
                 '|方案|全周期累计收益|年化|最大收盘回撤|Calmar|合约段收益|合约段回撤|后 37 日收益|压力全周期 Calmar|',
                 '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for name, label in zip(CASES, LABELS, strict=True):
            metrics = results['main'][name]['metrics']
            full, native, val = (metrics[key] for key in ('full', 'native', 'validation'))
            stress = results['stress'][name]['metrics']['full']
            lines.append(f'|{label}|{full["return_in_window"]:,.2%}|{full["cagr"]:.2%}|{full["drawdown"]:.2%}|'
                         f'{full["calmar"]:.2f}|{native["return_in_window"]:.2%}|{native["drawdown"]:.2%}|'
                         f'{val["return_in_window"]:.2%}|{stress["calmar"]:.2f}|')
        atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode('utf-8'))
    except Exception as exc:
        save(folder, 'failed_run.json', dict(protocol_sha256=protocol_hash, error=type(exc).__name__, detail=str(exc)))
        raise
    print('COMPLETE', folder, flush=True)


if __name__ == '__main__':
    run()
