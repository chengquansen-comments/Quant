"""Study one allocation rule with per-regime and per-leg parameters on JM5."""
import datetime as dt
import itertools
import json
from collections import Counter
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm5_merge_defense as shared
from .jm5_merge_defense import BASE, COSTS, DEFENSE, ETH, FLOOR, SOL, SYMBOLS
from .jm5_merge_defense import anchors, bollinger, hourly, jm5, prior, sizing


ROOT = jm5.ROOT / 'jm5_merge_three'
SOURCE = shared.ROOT / 'refine_20261127T052857_972268Z'
DEEP = 'deep'
REGIMES = (DEFENSE, FLOOR, DEEP)
TWO, SAME, TUNED, TUNED_TWO = 'two_regimes', 'three_shared', 'three_tuned', 'two_tuned'
NAMES = {BASE: '原 JM5', TWO: '两档合并版', SAME: '三档直接沿用参数', TUNED: '三档独立调参',
         TUNED_TWO: '仅两档独立调参', DEFENSE: '只重调牛市防守', FLOOR: '只重调熊市保底', DEEP: '只重调深坑反弹'}


def profiles(center):
    e, s = (center[x] for x in SYMBOLS)
    return {
        DEFENSE: ((
            e, e._replace(days=45), e._replace(days=65), e._replace(slope=.40),
        ), (
            s, s._replace(days=32), s._replace(days=50, slope=.26), s._replace(adx=26),
        )),
        FLOOR: ((
            e, e._replace(days=40), e._replace(days=30, slope=.22), e._replace(rsi=60),
        ), (
            s, s._replace(adx=30, rsi=55), s._replace(days=25, slope=.26), s._replace(days=55, slope=.22, maximum=1.25),
        )),
        DEEP: ((
            e, e._replace(days=40, slope=.15, maximum=1.25), e._replace(days=30, slope=.25),
            e._replace(slope=.15),
        ), (
            s, s._replace(days=24, slope=.18, maximum=1.25), s._replace(days=32, slope=.24),
            s._replace(days=55, slope=.15),
        )),
    }


def reversal_dates(schedule, readings):
    active = False
    pending = None
    previous = None
    caps, events = {}, {}
    for index, (day, profile) in enumerate(schedule.items()):
        row = readings.get(day)
        if profile is None or row is None:
            active, pending, previous = False, None, row
            continue
        within = row.middle < row.close < row.upper
        if active and not within:
            active = False
        if pending is not None and index - pending[0] > 1:
            pending = None
        if not active and row.adx < profile.adx:
            if pending is not None and within and row.close < previous.close:
                active = True
                events[day] = pending[1]
                pending = None
            if not active and row.high >= row.upper and row.rsi > profile.rsi:
                pending = index, day
        if active:
            caps[day] = prior.WEIGHT * profile.reversal_cap
        previous = row
    return caps, events


def build(base, states, settings, indicators, readings, omit=()):
    omit = frozenset(omit)
    plan, events = {}, {}
    for s in SYMBOLS:
        schedule = {d: settings.get(states[d], {}).get(s) if d not in omit else None for d in base}
        caps, events[s] = reversal_dates(schedule, readings[s])
        gears = {p: jm5.jm4.zscore.Rule('relative', p.days, 1, p.slope, False) for p in set(schedule.values()) if p}
        weights = {}
        for d, profile in schedule.items():
            if profile is None:
                weights[d] = base[d][s]
                continue
            z = indicators[s][profile.days].get(d, 0.)
            gear = jm5.jm4.zscore.gear(z, None, gears[profile])
            target = prior.WEIGHT * min(profile.maximum, gear)
            weights[d] = min(target, caps.get(d, target))
        plan[s] = weights
    return shared.join(plan[ETH], plan[SOL]), events


def make_indicators(daily, btc, options):
    z, reversal = {}, {}
    for s, rows in daily.items():
        leg = SYMBOLS.index(s)
        ratios = {d: close / btc[d] for d, close, *_ in rows}
        window = {p.days for pair in options.values() for p in pair[leg]}
        z[s] = {n: jm5.jm4.zscore.zscores(ratios, n) for n in window}
        reversal[s] = jm5.left.reversal.features(rows)
    return z, reversal


def read_evidence():
    original = json.loads((SOURCE / 'results.json').read_bytes())
    expected = original['evidence_sha256']
    for name in ('protocol.json', 'target_grid.json', 'candidate.json'):
        if prior.sha(SOURCE / name) != expected[name]:
            raise ValueError(f'Frozen two-regime evidence changed: {name}')
    protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    if any(prior.sha(Path(__file__).with_name(n)) != h for n, h in protocol['code_sha256'].items()):
        raise ValueError('Archived implementation changed')
    if prior.sha(jm5.REGISTRATION) != protocol['baseline_registration_sha256']:
        raise ValueError('JM5 registration changed')
    return original, protocol


def encode(settings):
    return {r: {s: p._asdict() for s, p in legs.items()} for r, legs in settings.items()}


def calmar(book, name, cost):
    return book[cost][name]['metrics']['calmar']


def run(folder):
    source, protocol = read_evidence()
    frozen = json.loads((SOURCE / 'target_grid.json').read_bytes())[source['selected']]
    candidate = json.loads((SOURCE / 'candidate.json').read_bytes())
    center = {s: shared.Leg(**candidate['parameters'][s]) for s in SYMBOLS}
    options = profiles(center)
    parent = json.loads(jm5.REGISTRATION.read_bytes())
    parent_path = jm5.SOURCE / 'targets.json'
    if prior.sha(parent_path) != parent['evidence'][parent_path.relative_to(jm5.ROOT).as_posix()]:
        raise ValueError('Original JM5 target evidence changed')
    base = json.loads(parent_path.read_bytes())[jm5.CASE]
    if prior.sha(prior.btc.SPOT) != protocol['btc_spot_sha256']:
        raise ValueError('Frozen BTC data changed')
    tape = list(anchors.tape(json.loads(prior.btc.SPOT.read_bytes())))
    cycle = anchors.cycle_with_line(tape, anchors.levels(tape)[sizing.QUANTILE])
    states = {d: cycle[d]['reason'] for d in base}
    btc = {d.isoformat(): close for d, _, close, *_ in tape}
    four, funding = prior.inputs.load_market()
    markets, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('Original ETH/SOL market data changed')
    daily = {s: list(bollinger.daily_bars(s, rows)) for s, rows in four.items()}
    indicators, readings = make_indicators(daily, btc, options)
    reference = {DEFENSE: center, FLOOR: center}
    common = {r: center for r in REGIMES}
    two, _ = build(base, states, reference, indicators, readings)
    if two != frozen:
        raise ValueError('Shared rule did not reproduce the two-regime targets')
    deep_episodes = jm5.episodes.changed_episodes(base, {d: None if reason == DEEP else base[d] for d, reason in states.items()})
    biggest = max(deep_episodes, key=len)
    grid = {r: {f'{r}_{i}_{j}': {ETH: p, SOL: q}
                for (i, p), (j, q) in itertools.product(enumerate(eth), enumerate(sol))}
            for r, (eth, sol) in options.items()}
    protocol.update(three_regimes=REGIMES, previous_run=SOURCE.name, previous_results_sha256=prior.sha(SOURCE / 'results.json'),
                    shared_parameter_profile=encode(common), candidates={r: {n: encode({r: legs})[r] for n, legs in rows.items()}
                                                                        for r, rows in grid.items()},
                    historical_selection='minimum Calmar gain across both costs in training; deep also remove longest episode',
                    deep_episodes=deep_episodes, longest_deep_episode=biggest,
                    code_sha256={**protocol['code_sha256'], Path(__file__).name: prior.sha(__file__)})
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    kwargs = dict(seed=protocol['seed_usdt'], fee=protocol['fee'], maintenance=protocol['maintenance'],
                  drift=protocol['drift'], drop=protocol['joint_hourly_drop'], **hourly.daily_anchors(four))

    def replay(dates, plans, window=None):
        start, end = map(bollinger.to_stamp, dates)
        bars = {s: [r for r in rows if start <= r[0] < end] for s, rows in markets.items()}
        results = {}
        for c, slip in protocol['slippage'].items():
            stats = results[c] = {}
            for name, target in plans.items():
                account, _ = hourly.book.replay(bars, target, slip, **kwargs)
                stats[name] = shared.account_stats(account, start, end)
                if window:
                    encoded = canonical(account)
                    if name == TWO:
                        old_name = f'{window}_{c}_{source["selected"]}.json'
                        if encoded != (SOURCE / old_name).read_bytes():
                            raise ValueError(f'Two-regime baseline ledger differs: {old_name}')
                    elif name == BASE:
                        if encoded != (jm5.SOURCE / f'{window}_{c}_{jm5.CASE}.json').read_bytes():
                            raise ValueError(f'Original JM5 ledger differs: {window}/{c}')
                    atomic_write(folder / f'{window}_{c}_{name}.json', encoded)
        return results

    original_plans = {BASE: base, TWO: two, SAME: build(base, states, common, indicators, readings)[0]}
    train_window = protocol['training_window']
    train_plans = dict(original_plans)
    for r, cases in grid.items():
        for name, legs in cases.items():
            setting = {**common, r: legs}
            train_plans[name] = build(base, states, setting, indicators, readings)[0]
            if r == DEEP:
                train_plans[f'{name}_omit'] = build(base, states, setting, indicators, readings, biggest)[0]
    training = replay(train_window, train_plans)
    scores, winners = {}, {}
    for r, cases in grid.items():
        reference_name = TWO if r == DEEP else SAME
        scores[r] = {}
        for name in cases:
            compared = (name, f'{name}_omit') if r == DEEP else (name,)
            scores[r][name] = min(calmar(training, n, c) - calmar(training, reference_name, c)
                                  for c in COSTS for n in compared)
        winners[r] = max(cases, key=lambda n: scores[r][n])
    chosen = {r: grid[r][n] for r, n in winners.items()}
    selected, events = build(base, states, chosen, indicators, readings)
    cutoff = train_window[1][:10]
    prefix_base = {d: row for d, row in base.items() if d < cutoff}
    prefix = {s: [r for r in rows if r[0] < cutoff] for s, rows in daily.items()}
    prefix_z, prefix_r = make_indicators(prefix, btc, options)
    if build(prefix_base, states, chosen, prefix_z, prefix_r)[0] != {d: selected[d] for d in prefix_base}:
        raise ValueError('The same prefix changed when later bars were added')
    if any(row != base[d] for d, row in selected.items() if states[d] not in REGIMES):
        raise ValueError('The chosen variant changed a different BTC regime')
    final_plans = dict(original_plans)
    final_plans.update({TUNED: selected, TUNED_TWO: build(base, states, {r: chosen[r] for r in (DEFENSE, FLOOR)},
                                                        indicators, readings)[0]})
    final_plans.update({r: train_plans[n] for r, n in winners.items()})
    atomic_write(folder / 'selection.json', canonical(dict(winners=winners, scores=scores, parameters=encode(chosen))))
    atomic_write(folder / 'targets.json', canonical(final_plans))
    atomic_write(folder / 'reversal_events.json', canonical(events))
    evaluation = {w: replay(dates, final_plans, w) for w, dates in protocol['windows'].items()}
    omissions = {f'omit_{i + 1}': build(base, states, chosen, indicators, readings, span)[0]
                 for i, span in enumerate(deep_episodes)}
    sensitivity = replay(protocol['windows']['full'], omissions, 'audit')
    daily_changes = {n: dict(Counter(states[d] for d, row in plan.items() if row != two[d])) for n, plan in final_plans.items()}
    params = encode(chosen)
    ranking = {w: {c: evaluation[w][c][TUNED] for c in COSTS} for w in evaluation}
    frozen = dict(id='jm5-merged-three', status='RESEARCH_CANDIDATE', parameters=params,
                  source_run=folder.name, holdout='pending', historical=ranking)
    atomic_write(folder / 'candidate.json', canonical(frozen))
    final = dict(evaluation=evaluation, training=training, sensitivity=sensitivity, winners=winners,
                 changes=daily_changes, evidence_sha256={p.name: prior.sha(p) for p in folder.glob('*.json')})
    atomic_write(folder / 'results.json', canonical(final))
    lines = ['# JM5 合并三档分参', '', '全期与 2024 年起窗口均属于已见历史。', '',
             '| 方案 | 全期 Calmar 主／压力 | 全期回撤 主／压力 | 2024 年起 Calmar 主／压力 |',
             '|---|---:|---:|---:|']
    for name in final_plans:
        fields = [NAMES[name]]
        for w, metric, fmt in (('full', 'calmar', '.3f'), ('full', 'drawdown', '.2%'), ('since2024', 'calmar', '.3f')):
            fields.append('／'.join(format(evaluation[w][c][name]['metrics'][metric], fmt) for c in COSTS))
        lines.append('| ' + ' | '.join(fields) + ' |')
    lines += ['', '## 逐段恢复深坑原仓位', '', '| 日期 | 天数 | 全期 Calmar 主／压力 |', '|---|---:|---:|']
    for n, days in zip(omissions, deep_episodes, strict=True):
        value = '／'.join(f'{calmar(sensitivity, n, c):.3f}' for c in COSTS)
        lines.append(f'| {days[0]} 至 {days[-1]} | {len(days)} | {value} |')
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
