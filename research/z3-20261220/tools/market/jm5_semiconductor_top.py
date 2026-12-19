"""Replay semiconductor-inspired portfolio cash triggers on integrated JM5."""
import datetime as dt
import itertools
import json
from collections import deque
from pathlib import Path
from statistics import fmean, median
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm5_integrated as integrated
from .jm5_integrated import COSTS, SYMBOLS, anchors, bollinger, hourly, jm5, prior, three


ROOT = jm5.ROOT / 'jm5_semiconductor_top'
SOURCE = integrated.ROOT / '20261127T071411_738566Z'
SOURCE_SHA = 'd60902ce64c7f348feade755f798f3e055207702492c3649a67c0573028bc33e'
BASE, BTC = 'integrated', 'BTCUSDT'
SOURCES = (BTC, *SYMBOLS)
HOLD_REGIMES = ('normal', 'spot_only')
HIGH_DAYS, FAST_HIGH, MAX_AGE, VOLUME_DAYS = 252, 90, 15, 60
NEAR_HIGH, MIN_CONFIRM = .95, 2


class Case(NamedTuple):
    signal: str
    high_days: int = HIGH_DAYS
    drop: float = .08
    volume: float = 2.
    quorum: int = 2
    span: int = 7
    recovery_ma: int = 10
    max_days: int = 15
    fraction: float = 0.


def specifications():
    cases = {}
    for d, group in itertools.product((8, 10, 12), ('btc', 'two')):
        cases[f'newhigh_{d}_{group}'] = Case('drop', drop=d / 100, quorum=0 if group == 'btc' else 2)
    for d in (8, 10, 12):
        cases[f'newhigh90_{d}_two'] = Case('drop', high_days=FAST_HIGH, drop=d / 100)
    for vol in (1.5, 2.):
        cases[f'volume_{vol:g}_btc'] = Case('volume', volume=vol, quorum=0)
        cases[f'volume_{vol:g}_three'] = Case('volume', volume=vol, quorum=3, span=14)
    for vol, days in itertools.product((1.5, 2., 2.5), (7, 14)):
        cases[f'volume_{vol:g}_two_{days}'] = Case('volume', volume=vol, span=days)
    for d in (8, 10):
        cases[f'combined_{d}'] = Case('both', drop=d / 100, volume=1.5)
    return cases


def signal_inputs(tape, four):
    ohlcv = {BTC: {day.isoformat(): (open_, close, quantity) for day, open_, close, _, quantity, _ in tape}}
    for s, market in four.items():
        opens = {prior.btc.date_at(r[0] + prior.book.DAY): r[3] for r in market
                 if r[0] % prior.book.DAY == prior.book.OFFSET}
        daily = bollinger.daily_bars(s, market)
        ohlcv[s] = {d: (opens[d], close, volume) for d, close, _, _, volume in daily}
    return ohlcv


def features(ohlcv, high_days):
    prices, volume, out = [], [], {}
    peak = None
    for i, (day, (open_, close, traded)) in enumerate(ohlcv.items()):
        if i >= high_days and close > max(prices[-high_days:]):
            peak = i, close
        peak_id, drop = (None, 0.) if peak is None or i - peak[0] > MAX_AGE else (peak[0], 1 - close / peak[1])
        rvol = 0.
        if i >= max(VOLUME_DAYS, HIGH_DAYS) and close < open_ and close >= NEAR_HIGH * max(prices[-HIGH_DAYS:]):
            rvol = traded / fmean(volume[-VOLUME_DAYS:])
        right = {n: i >= n and close > prices[-n] and close > fmean([*prices[-(n - 1):], close]) for n in (10, 20)}
        out[day] = peak_id, drop, rvol, right
        prices.append(close)
        volume.append(traded)
    return out


def warnings(days, cache, case):
    flags, signals = {}, {}
    fired = dict.fromkeys(SOURCES)
    recent_drop = {s: deque() for s in SOURCES}
    recent_volume = {s: deque() for s in SOURCES}
    empty = (None, 0., 0., {10: False, 20: False})
    for i, d in enumerate(days):
        today_drop, today_volume = set(), set()
        for s in SOURCES:
            peak, dd, rvol, _ = cache[case.high_days][s].get(d, empty)
            if peak is not None and peak != fired[s] and dd >= case.drop:
                fired[s] = peak
                recent_drop[s].append(i)
                today_drop.add(s)
            if rvol >= case.volume:
                recent_volume[s].append(i)
                today_volume.add(s)
            for window in (recent_drop[s], recent_volume[s]):
                while window and i - window[0] >= case.span:
                    window.popleft()
        if not case.quorum:
            flag = BTC in (today_drop if case.signal == 'drop' else today_volume)
        else:
            drops = {s for s, window in recent_drop.items() if window}
            volumes = {s for s, window in recent_volume.items() if window}
            if case.signal == 'both':
                flag = bool(drops and volumes) and len(drops | volumes) >= case.quorum
            else:
                flag = len(drops if case.signal == 'drop' else volumes) >= case.quorum
        flags[d] = flag
        if flag:
            signals[d] = {'drawdown_today': sorted(today_drop), 'volume_today': sorted(today_volume)}
    return flags, signals


def protect(base, regimes, features_by_symbol, flags, case):
    plan, entries = {}, []
    activated, confirmed, previous = None, 0, False
    for i, (d, row) in enumerate(base.items()):
        eligible = regimes[d] in HOLD_REGIMES and any(row.values())
        warning = flags[d]
        if not eligible:
            activated, confirmed = None, 0
        elif activated is not None:
            if case.recovery_ma:
                recovery = all(features_by_symbol[s][d][3][case.recovery_ma] for s in SYMBOLS)
                confirmed = confirmed + 1 if recovery else 0
            if i - activated >= case.max_days or confirmed >= MIN_CONFIRM:
                activated, confirmed = None, 0
        elif warning and not previous:
            activated, confirmed = i, 0
            entries.append(d)
        plan[d] = {s: v * case.fraction for s, v in row.items()} if activated is not None else row
        previous = warning
    return plan, entries


def forward(episodes, ohlcv, days):
    index = {day: i for i, day in enumerate(days)}
    samples = {s: [] for s in SOURCES}
    for d in episodes:
        i = index[d]
        if i + 10 < len(days):
            stop = days[i + 10]
            for s in samples:
                samples[s].append(ohlcv[s][stop][1] / ohlcv[s][d][1] - 1)
    return {s: dict(count=len(xs), median=median(xs) if xs else None) for s, xs in samples.items()}


def read_reference():
    if prior.sha(SOURCE / 'results.json') != SOURCE_SHA:
        raise ValueError('Integrated baseline results changed')
    result = json.loads((SOURCE / 'results.json').read_bytes())
    for n in ('protocol.json', 'targets.json', 'states.json'):
        if prior.sha(SOURCE / n) != result['evidence_sha256'][n]:
            raise ValueError(f'Integrated input changed: {n}')
    protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    if any(prior.sha(Path(__file__).with_name(n)) != h for n, h in protocol['code_sha256'].items()):
        raise ValueError('Archived implementation changed')
    return protocol, result


def run(folder):
    protocol, archive = read_reference()
    base = json.loads((SOURCE / 'targets.json').read_bytes())[integrated.JOINT]
    regimes = json.loads((SOURCE / 'states.json').read_bytes())[integrated.JOINT]
    if prior.sha(prior.btc.SPOT) != protocol['btc_spot_sha256']:
        raise ValueError('Frozen BTC inputs changed')
    tape = list(anchors.tape(json.loads(prior.btc.SPOT.read_bytes())))
    four, funding = prior.inputs.load_market()
    market, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('Frozen ETH/SOL market changed')
    ohlcv = signal_inputs(tape, four)
    cache = {n: {s: features(rows, n) for s, rows in ohlcv.items()} for n in (HIGH_DAYS, FAST_HIGH)}
    training_dates = [protocol['windows']['full'][0], protocol['windows']['since2024'][0]]
    cutoff = training_dates[-1][:10]
    for n, by_asset in cache.items():
        for s, days in by_asset.items():
            shortened = features({d: row for d, row in ohlcv[s].items() if d < cutoff}, n)
            if shortened != {d: row for d, row in days.items() if d < cutoff}:
                raise ValueError('High-zone features read future candles')
    cases = specifications()
    protocol.update(semiconductor_reference='docs/策略数学引擎.md#三尺强防守与高位放量阴线',
                    baseline_source=SOURCE.name, baseline_results_sha256=SOURCE_SHA,
                    first_round_parameters={k: v._asdict() for k, v in cases.items()},
                    parameters=dict(high_days=HIGH_DAYS, short_high_days=FAST_HIGH, max_age=MAX_AGE,
                                    volume_days=VOLUME_DAYS, near_high=NEAR_HIGH, confirmations=MIN_CONFIRM),
                    recovery_shortlist=3, alternate_recovery=['fixed5', 'fixed10', 'ma20', 'half'],
                    training_window=training_dates, windows_seen=True, code_sha256={
                        **protocol['code_sha256'], Path(__file__).name: prior.sha(__file__)})
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    replay_args = dict(seed=protocol['seed_usdt'], fee=protocol['fee'], maintenance=protocol['maintenance'],
                       drift=protocol['drift'], drop=protocol['joint_hourly_drop'], **hourly.daily_anchors(four))

    def replay(dates, variants, window=None):
        start, end = map(bollinger.to_stamp, dates)
        bars = {s: [r for r in rows if start <= r[0] < end] for s, rows in market.items()}
        result = {}
        for c, slip in protocol['slippage'].items():
            stats = result[c] = {}
            for n, plan in variants.items():
                account, _ = hourly.book.replay(bars, plan, slip, **replay_args)
                stats[n] = three.shared.account_stats(account, start, end)
                if window:
                    payload = canonical(account)
                    if n == BASE:
                        name = f'{window}_{c}_{integrated.JOINT}.json'
                        if prior.sha(SOURCE / name) != archive['evidence_sha256'][name] or payload != (SOURCE / name).read_bytes():
                            raise ValueError(f'Integrated baseline ledger differs: {window}/{c}')
                    atomic_write(folder / f'{window}_{c}_{n}.json', payload)
        return result

    plans, events, traces = {BASE: base}, {}, {}

    def make(name, case):
        flags, traces[name] = warnings(ohlcv[BTC], cache, case)
        plans[name], events[name] = protect(base, regimes, cache[case.high_days], flags, case)

    for name, case in cases.items():
        make(name, case)
    training = replay(training_dates, plans)

    def gain(result, n):
        if not all('metrics' in result[c][n] for c in COSTS):
            return float('-inf')
        return min(three.calmar(result, n, c) - three.calmar(result, BASE, c) for c in COSTS)

    shortlist = sorted((n for n in cases if events[n]), key=lambda n: (-gain(training, n), n))[:3]
    extra = {}
    for n in shortlist:
        p = cases[n]
        extra.update({f'{n}_fixed5': p._replace(recovery_ma=0, max_days=5),
                      f'{n}_fixed10': p._replace(recovery_ma=0, max_days=10),
                      f'{n}_ma20': p._replace(recovery_ma=20),
                      f'{n}_half': p._replace(fraction=.5)})
    for name, case in extra.items():
        make(name, case)
    for c, rows in replay(training_dates, {n: plans[n] for n in extra}).items():
        training[c].update(rows)
    cases.update(extra)
    ranked = sorted((n for n in cases if events[n] and cases[n].fraction == 0.),
                    key=lambda n: (-gain(training, n), n))
    selected = ranked[0]
    atomic_write(folder / 'selection.json', canonical(dict(training_best=selected, shortlist=shortlist,
                                                           cases={n: p._asdict() for n, p in cases.items()})))
    atomic_write(folder / 'targets.json', canonical(plans))
    atomic_write(folder / 'events.json', canonical({n: {d: traces[n][d] for d in dates} for n, dates in events.items()}))
    results = {w: replay(dates, plans, w) for w, dates in protocol['windows'].items()}
    full_best = max(ranked, key=lambda n: gain(results['full'], n))
    lead = full_best if gain(results['full'], full_best) > 0 else selected
    books = {n: {c: json.loads((folder / f'full_{c}_{n}.json').read_bytes()) for c in COSTS} for n in (BASE, lead)}
    restored = {f'restore_{i}': days for i, days in enumerate(
        dict.fromkeys(jm5.strongest_spans(base, plans[lead], books[BASE], books[lead]).values()), 1)}
    audit = replay(protocol['windows']['full'], {n: {**plans[lead], **{d: base[d] for d in days}}
                                                 for n, days in restored.items()}, 'audit')
    measures = {n: forward(events[n], ohlcv, list(base)) for n in events}
    final = dict(training=training, evaluation=results, training_best=selected, full_best=full_best, audit_case=lead,
                 audit=audit, restored=restored, forward=measures,
                 changed_days={n: sum(row != base[d] for d, row in plan.items()) for n, plan in plans.items()},
                 evidence_sha256={p.name: prior.sha(p) for p in folder.glob('*.json')})
    atomic_write(folder / 'results.json', canonical(final))
    lines = ['# 半导体式组合逃顶研究', '', '同成本对照 JM5 整合版。只限制牛市持仓，全部窗口属于已见历史。', '',
             '| 方案 | 触发阶段 | 全期 Calmar 主／压力 | 全期回撤 主／压力 | 2024 年起 Calmar 主／压力 |',
             '|---|---:|---:|---:|---:|']
    for n in (BASE, *sorted(cases, key=lambda k: (-gain(results['full'], k), k))):
        fields = [n, str(len(events.get(n, ())))]
        for w, metric, fmt in (('full', 'calmar', '.3f'), ('full', 'drawdown', '.2%'), ('since2024', 'calmar', '.3f')):
            rows = [results[w][c][n].get('metrics', {}) for c in COSTS]
            fields.append('／'.join(format(row[metric], fmt) if metric in row else '触线' for row in rows))
        lines.append('| ' + ' | '.join(fields) + ' |')
    lines += ['', f'训练首选 {selected}，全期清仓类首选 {full_best}。', '', '## 最大贡献段恢复原仓位', '']
    for n, days in restored.items():
        score = '／'.join(f'{three.calmar(audit, n, c):.3f}' for c in COSTS)
        lines.append(f'- {lead} 在 {days[0]} 至 {days[-1]} 保留原目标，全期 Calmar 为 {score}。')
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
