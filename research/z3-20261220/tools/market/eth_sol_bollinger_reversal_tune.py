"""Calibrate each reversal side on the frozen JM1 account."""
import datetime as dt
import itertools
import json
from pathlib import Path
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import eth_sol_bollinger as bollinger
from . import eth_sol_bollinger_reversal as reversal
from . import eth_sol_cycle_roll as prior
from . import jm1


SOURCE = reversal.ROOT / '20261126T220653_282075Z'
ROOT = prior.ROOT.parent / 'eth_sol_bollinger_reversal_tune'
ADX_LIMITS = (18, 20, 22, 25)
CONFIRM_DAYS = (1, 2)
GRID = {'low': ((35, 40, 45), (2., 2.5, 3.)), 'high': ((55, 60, 65), (.75, 1., 1.2))}
BASE_CASES = ('jm1', 'relaxed_jm1')
LABELS = {**reversal.NAMES, 'tuned_low': 'JM1＋调参低位', 'tuned_high': 'JM1＋调参高位',
          'tuned_both': 'JM1＋调参双侧'}
SHORTLIST = 5
MIN_CONFIRMATIONS = 3


class Params(NamedTuple):
    adx: int
    rsi: int
    days: int
    leverage: float


def active_dates(decisions, readings, side, params):
    low = side == 'low'
    active = False
    pending = None
    previous = None
    days, events = set(), {}
    for index, (day, state) in enumerate(decisions.items()):
        today = readings.get(day)
        if state['cycle'] != 'normal' or today is None:
            active, pending, previous = False, None, today
            continue
        in_half = today.lower < today.close < today.middle if low else today.middle < today.close < today.upper
        if active and not in_half:
            active = False
        if pending is not None and index - pending[0] > params.days:
            pending = None
        if not active and today.adx < params.adx:
            if pending is not None and in_half:
                follows_reversal = today.close > previous.close if low else today.close < previous.close
                if follows_reversal:
                    active = True
                    events[day] = pending[1]
                    pending = None
            touching = (today.low <= today.lower and today.rsi < params.rsi if low
                        else today.high >= today.upper and today.rsi > params.rsi)
            if not active and touching:
                pending = index, day
        if active:
            days.add(day)
        previous = today
    return days, events


def apply_targets(base, overrides):
    return {day: {s: overrides[s].get(day, target) for s, target in weights.items()}
            for day, weights in base.items()}


def generate(decisions, readings, side, params):
    days, events = {}, {}
    for s, values in readings.items():
        days[s], events[s] = active_dates(decisions, values, side, params)
    return {s: dict.fromkeys(by_day, prior.WEIGHT * params.leverage) for s, by_day in days.items()}, events


def combine(low, high):
    if any(low[s].keys() & high[s].keys() for s in low):
        raise ValueError('Lower-half and upper-half overrides overlap')
    return {s: {**low[s], **high[s]} for s in low}


def report(protocol, selection, results):
    lines = ['# ETH 与 SOL 布林带反转参数校准', '',
             '低位触及下轨后等待收盘向中轨反弹，高位触及上轨后等待收盘回落。'
             '园园牛市常态之外继续执行原目标。两侧参数分别筛选，再用共同净值选双侧搭配。'
             '以 2024 年初为界，用两个训练切片和两种成本里相对 JM1 的最小 Calmar 增量排名。', '',
             '| 训练首选 | ADX 上限 | RSI 门槛 | 等待确认日数 | 目标倍数 | 最小 Calmar 增量 |',
             '|---|---:|---:|---:|---:|---:|']
    picks = selection['picks']
    for case, sides in picks.items():
        for side, params in sides.items():
            parts = '低位' if side == 'low' else '高位'
            lines.append(f'| {LABELS[case]} {parts} | {params.adx} | {params.rsi} | {params.days} | '
                         f'{params.leverage:g} | {selection["picked_scores"][case]:+.3f} |')
    for label, costs in results.items():
        left, right = protocol['windows'][label]
        lines.extend(['', f'## {left} 至 {right} UTC', '',
                      '| 方案 | 每边滑点 | 年化 | 最大收盘回撤 | Calmar | 累计收益 |',
                      '|---|---:|---:|---:|---:|---:|'])
        for cost, cases in costs.items():
            for name, case in cases.items():
                stats = case.get('metrics')
                if stats is None:
                    hit = prior.utc_time(case['margin_event']['timestamp'])
                    values = [f'触线中止（{hit}）', '—', '—', '—']
                else:
                    calmar = f'{stats["calmar"]:.3f}' if stats['calmar'] is not None else '—'
                    values = [f'{stats["cagr"]:.2%}', f'{stats["drawdown"]:.2%}', calmar,
                              f'{stats["return_in_window"]:.2%}']
                lines.append('| ' + ' | '.join([LABELS[name], f'{protocol["slippage"][cost]:.2%}', *values]) + ' |')
    return '\n'.join(lines) + '\n'


def run(folder):
    frozen = jm1.verify_replay()
    source = json.loads((SOURCE / 'protocol.json').read_bytes())
    saved = json.loads((SOURCE / 'targets.json').read_bytes())
    source_results = json.loads((SOURCE / 'results.json').read_bytes())['evaluation']
    code = source['code_sha256']
    if any(prior.sha(Path(__file__).with_name(name)) != digest for name, digest in code.items()):
        raise ValueError('Source strategy code differs from its frozen version')
    markets, evidence = prior.inputs.load_market()
    if evidence != source['evidence'] or prior.sha(prior.btc.SPOT) != source['btc_spot_sha256']:
        raise ValueError('Market data differs from the frozen reversal study')
    spot = list(prior.btc.spot.bars(json.loads(prior.btc.SPOT.read_bytes())))
    market, _, days, first, end = prior.prepare(markets, prior.signals.cycle(spot))
    if [prior.utc_time(first), prior.utc_time(end)] != source['windows']['full']:
        raise ValueError('Backtest window differs from the frozen study')
    cutoff_clock = source['windows']['since2024'][0]
    cutoff = bollinger.to_stamp(cutoff_clock)
    train_dates = prior.btc.date_at(first + prior.book.DAY), bollinger.TRAIN_TAIL_FIRST_CLOSE
    tail_start = (dt.date.fromisoformat(train_dates[1]) - dt.timedelta(days=1)).isoformat()
    grid = {side: [Params(adx, rsi, confirmations, gear)
                   for adx, rsi, confirmations, gear in itertools.product(ADX_LIMITS, rsi_set, CONFIRM_DAYS, gears)]
            for side, (rsi_set, gears) in GRID.items()}
    code[Path(__file__).name] = prior.sha(__file__)
    source.update(parent_run=SOURCE.name, parent_hashes={
        name: prior.sha(SOURCE / name) for name in ('protocol.json', 'results.json', 'targets.json')},
        calibration_grid={s: [p._asdict() for p in group] for s, group in grid.items()},
        train_end=cutoff_clock, train_first_closes=train_dates,
        selection='min Calmar delta vs JM1 across both costs and training slices; select one and both sides',
        minimum_training_confirmations=MIN_CONFIRMATIONS, minimum_tail_confirmations=1,
        shortlist_per_side=SHORTLIST)
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(source))
    readings = {s: reversal.features(list(bollinger.daily_bars(s, bars))) for s, bars in markets.items()}
    for side, params in (('low', Params(25, 40, 1, 3.)), ('high', Params(25, 60, 1, 1.))):
        edits, _ = generate(days, readings, side, params)
        if apply_targets(saved['jm1'], edits) != saved[f'relaxed_{side}_jm1']:
            raise ValueError(f'Original single-side targets failed to reproduce: {side}')

    training_market = {s: [r for r in bars if r[0] < cutoff] for s, bars in market.items()}
    training_days = {d: state for d, state in days.items() if d < cutoff_clock[:10]}
    train_base = {d: saved['jm1'][d] for d in training_days}
    train_readings = {s: {d: item for d, item in series.items() if d < cutoff_clock[:10]}
                      for s, series in readings.items()}

    def replay(bars, plan, slip):
        return prior.book.replay(bars, plan, slip, seed=source['seed_usdt'], fee=source['fee'],
                                 maintenance=source['maintenance'], drift=source['drift'])

    def evaluate_train(plan):
        results = {}
        for cost, slip in source['slippage'].items():
            account = replay(training_market, plan, slip)
            results[cost] = {left: prior.measure(account['ledger'], left, cutoff_clock[:10])
                             if account['status'] == 'complete' else None for left in train_dates}
        return results

    reference = evaluate_train(train_base)
    candidates, shortlist = {}, {}
    for side, group in grid.items():
        candidates[side] = {}
        cache, ranking = {}, []
        for p in group:
            overrides, events = generate(training_days, train_readings, side, p)
            count = sum(len(by_day) for by_day in events.values())
            tail_count = sum(d >= tail_start for by_day in events.values() for d in by_day)
            row = dict(params=p._asdict(), count=count, tail_count=tail_count, score=None)
            candidates[side][p] = row
            if count < MIN_CONFIRMATIONS or not tail_count:
                continue
            fingerprint = tuple(tuple(sorted(overrides[s].items())) for s in prior.SYMBOLS)
            if fingerprint not in cache:
                stats = evaluate_train(apply_targets(train_base, overrides))
                score = bollinger.score(stats, reference)
                cache[fingerprint] = score, stats
                if score is not None:
                    ranking.append((score, p, overrides))
            row['score'], row['windows'] = cache[fingerprint]
        shortlist[side] = sorted(ranking, key=lambda item: (-item[0], item[1]))[:SHORTLIST]
        if not shortlist[side]:
            raise ValueError(f'No eligible training candidate for {side}')

    paired = []
    for low, high in itertools.product(shortlist['low'], shortlist['high']):
        stats = evaluate_train(apply_targets(train_base, combine(low[2], high[2])))
        score = bollinger.score(stats, reference)
        paired.append(dict(low=low[1], high=high[1], score=score, windows=stats))
    eligible = [p for p in paired if p['score'] is not None]
    if not eligible:
        raise ValueError('No paired training candidate passed the risk boundary')
    best = min(eligible, key=lambda p: (-p['score'], p['low'], p['high']))
    picks = {'tuned_low': {'low': shortlist['low'][0][1]}, 'tuned_high': {'high': shortlist['high'][0][1]},
             'tuned_both': {side: best[side] for side in GRID}}
    picked_scores = {'tuned_low': shortlist['low'][0][0], 'tuned_high': shortlist['high'][0][0],
                     'tuned_both': best['score']}
    selection = dict(picks=picks, picked_scores=picked_scores, reference=reference, pairs=paired,
                     single_side={side: list(rows.values()) for side, rows in candidates.items()})
    atomic_write(folder / 'selection.json', canonical(selection))

    plans, events = {case: saved[case] for case in BASE_CASES}, {}
    for name, sides in picks.items():
        events[name], edits = {}, {s: {} for s in prior.SYMBOLS}
        for side, p in sides.items():
            override, events[name][side] = generate(days, readings, side, p)
            edits = combine(edits, override)
        plans[name] = apply_targets(saved['jm1'], edits)
        expected = best['windows'] if name == 'tuned_both' else next(
            candidates[side][p]['windows'] for side, p in sides.items())
        if evaluate_train(plans[name]) != expected:
            raise ValueError(f'Training replay changed after appending evaluation data: {name}')
    atomic_write(folder / 'targets.json', canonical(plans))
    atomic_write(folder / 'confirmations.json', canonical(events))

    results = {}
    for label, (left, _) in source['windows'].items():
        start = bollinger.to_stamp(left)
        bars = {s: [r for r in rows if r[0] >= start] for s, rows in market.items()}
        results[label] = {}
        for cost, slip in source['slippage'].items():
            cases = results[label][cost] = {}
            for name, plan in plans.items():
                account = replay(bars, plan, slip)
                cases[name] = prior.summary(account, start, end)
                if name in BASE_CASES and cases[name] != source_results[label][cost][name]:
                    raise ValueError(f'Reference did not reproduce in {label}/{cost}/{name}')
                if name == 'jm1' and cases[name] != frozen['metrics'][label][cost]:
                    raise ValueError(f'JM1 differs from its registration: {label}/{cost}')
                atomic_write(folder / f'{label}_{cost}_{name}.json', canonical(account))
    atomic_write(folder / 'results.json', canonical(results))
    atomic_write(folder / 'report.md', report(source, selection, results).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
