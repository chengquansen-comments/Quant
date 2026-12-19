"""Replay Pi entry, release, and exposure variants on the frozen three-regime JM5 portfolio."""
import datetime as dt
import json
from pathlib import Path
from types import FunctionType
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm5_merge_three as three
from .jm5_merge_three import COSTS, SYMBOLS, anchors, bollinger, hourly, jm5, prior, sizing


ROOT = jm5.ROOT / 'jm5_pi'
SOURCE = three.ROOT / '20261127T054517_865850Z'
SOURCE_SHA = '3f8ba0318aeb88276f0051286899b039f07e4ce938b7f2ac96e9a567df3971d2'
BASE, OFF = 'pi_200_180', 'pi_off'
TOP = 'pi'


class Pi(NamedTuple):
    entry: float | None
    release: float | None
    cap: float = 0.


def specifications():
    cases = {f'pi_{enter}_{enter - gap}': Pi(enter / 100, (enter - gap) / 100)
             for enter in (175, 180, 185, 190, 195, 200, 205) for gap in (10, 20, 30)}
    cases.update({f'pi_{a}_{b}': Pi(a / 100, b / 100) for a, b in ((140, 125), (145, 130), (150, 135))})
    cases[OFF] = Pi(None, None)
    return cases


def cycle_for(daily, line, parameters, omit=()):
    handoff = anchors.handoff
    factory = handoff.decision_variant
    top_block = """        if not above200 or pi < 1.8:
            top = False
        elif pi > 2:
            top = True
        after_top = above200 and (top or (after_top and close < ma20 and not rising))"""
    revised_top = """        pi_allowed = pi_entry is not None and day not in omitted and above200
        if not pi_allowed or pi < pi_release:
            top = False
        elif pi > pi_entry:
            top = True
        after_top = pi_allowed and (top or (after_top and close < ma20 and not rising))"""

    def substitute(function, before, revised):
        if revised.count(anchors.floor.FLOOR_FORMULA) != 1 or revised.count(top_block) != 1:
            raise ValueError('Archived BTC cycle blocks changed')
        rewritten = revised.replace(anchors.floor.FLOOR_FORMULA, 'floor_by_date.get(day)').replace(top_block, revised_top)
        extra = {'floor_by_date': line, 'pi_entry': parameters.entry, 'pi_release': parameters.release,
                 'omitted': frozenset(omit)}
        return handoff.local_variant(function, before, rewritten, extra=extra)

    builder = FunctionType(factory.__code__, {**factory.__globals__, 'local_variant': substitute})
    decision = builder(*handoff.CASES['floor_reentry_weight_10pp'])
    return decision({d.isoformat(): (opened, max(opened, close), low, close)
                     for d, opened, close, low, _, _ in daily}, {})


def retain(plan, off_plan, states, cap):
    ceiling = cap * prior.WEIGHT
    return {d: {s: min(off_plan[d][s], ceiling) for s in SYMBOLS} if states[d] == TOP else row
            for d, row in plan.items()}


def pi_spans(plan, states):
    return jm5.episodes.changed_episodes(plan, {d: None if states[d] == TOP else row for d, row in plan.items()})


def minimum_gain(values, name, baseline=BASE):
    return min(three.calmar(values, name, c) - three.calmar(values, baseline, c) for c in COSTS)


def run(folder):
    if prior.sha(SOURCE / 'results.json') != SOURCE_SHA:
        raise ValueError('Frozen three-regime results changed')
    source = json.loads((SOURCE / 'results.json').read_bytes())
    for n in ('protocol.json', 'targets.json', 'candidate.json'):
        if prior.sha(SOURCE / n) != source['evidence_sha256'][n]:
            raise ValueError(f'Frozen three-regime evidence changed: {n}')
    protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    if any(prior.sha(Path(__file__).with_name(n)) != h for n, h in protocol['code_sha256'].items()):
        raise ValueError('Archived implementation changed')
    registration = prior.sha(jm5.REGISTRATION)
    if registration != protocol['baseline_registration_sha256']:
        raise ValueError('JM5 registration changed')
    profile = json.loads((SOURCE / 'candidate.json').read_bytes())['parameters']
    chosen = {r: {s: three.shared.Leg(**p) for s, p in legs.items()} for r, legs in profile.items()}
    frozen = json.loads((SOURCE / 'targets.json').read_bytes())[three.TUNED]
    days = tuple(frozen)
    if prior.sha(prior.btc.SPOT) != protocol['btc_spot_sha256']:
        raise ValueError('Frozen BTC data changed')
    tape = list(anchors.tape(json.loads(prior.btc.SPOT.read_bytes())))
    line = anchors.levels(tape)[sizing.QUANTILE]
    btc = {d.isoformat(): c for d, _, c, *_ in tape}
    four, funding = prior.inputs.load_market()
    markets, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('Frozen perpetual input evidence changed')
    daily = {s: list(bollinger.daily_bars(s, rows)) for s, rows in four.items()}
    model = jm5.jm4
    boll = {s: bollinger.features(rows, model.jm1.PARAMETERS['bollinger_days']) for s, rows in daily.items()}
    retreat = {s: model.drawdown.daily_features(rows) for s, rows in daily.items()}
    closes = {s: {d: c for d, c, *_ in rows} for s, rows in daily.items()}
    rule = model.zscore.Rule(**model.PARAMETERS['zscore'])
    z = model.zscore.zprofiles(btc, closes)[rule.days][rule.source]
    options = {r: tuple((legs[s],) for s in SYMBOLS) for r, legs in chosen.items()}
    indicators, reversals = three.make_indicators(daily, btc, options)

    def prepare(p, omit=()):
        cycle = cycle_for(tape, line, p, omit)
        core = model.floor.make_plan(cycle, days, boll, retreat)
        floor = {d for d in days if cycle[d]['reason'] == 'floor'}
        sized = model.zscore.target_plan(core, floor, z, rule)
        jm5_weights = jm5.plans(sized, cycle, daily, btc)[-1]
        states = {d: cycle[d]['reason'] for d in days}
        return three.build(jm5_weights, states, chosen, indicators, reversals)[0], states

    cases = specifications()
    records = {n: prepare(p) for n, p in cases.items()}
    baseline, original_states = records[BASE]
    if baseline != frozen:
        raise ValueError('Original Pi parameters do not reproduce the three-regime weights')
    cutoff = protocol['training_window'][1][:10]
    prefix_tape = [r for r in tape if r[0].isoformat() < cutoff]
    for p in cases.values():
        truncated = cycle_for(prefix_tape, line, p)
        if truncated != {d: row for d, row in cycle_for(tape, line, p).items() if d < cutoff}:
            raise ValueError('Pi uses information after the signal day')
    sources = (anchors.handoff.aligned, anchors.handoff)
    protocol.update(pi_cases={n: p._asdict() for n, p in cases.items()}, reference_run=SOURCE.name,
                    reference_result_sha256=SOURCE_SHA, ranking='dual-cost minimum Calmar gain before 2024',
                    late_window='independent starting NAV on already seen history',
                    retained_per_leg=[.5, 1.], maximum_active_retention_shortlist=3,
                    code_sha256={**protocol['code_sha256'], Path(__file__).name: prior.sha(__file__),
                                 **{Path(m.__file__).name: prior.sha(m.__file__) for m in sources}})
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    kwargs = dict(seed=protocol['seed_usdt'], fee=protocol['fee'], maintenance=protocol['maintenance'],
                  drift=protocol['drift'], drop=protocol['joint_hourly_drop'], **hourly.daily_anchors(four))

    def replay(dates, plans, label=None):
        start, end = map(bollinger.to_stamp, dates)
        bars = {s: [r for r in rows if start <= r[0] < end] for s, rows in markets.items()}
        out = {}
        for c, slip in protocol['slippage'].items():
            scores = out[c] = {}
            for n, plan in plans.items():
                account, _ = hourly.book.replay(bars, plan, slip, **kwargs)
                scores[n] = three.shared.account_stats(account, start, end)
                if label:
                    payload = canonical(account)
                    if n == BASE and payload != (SOURCE / f'{label}_{c}_{three.TUNED}.json').read_bytes():
                        raise ValueError(f'Original Pi ledger differs: {label}/{c}')
                    atomic_write(folder / f'{label}_{c}_{n}.json', payload)
        return out

    train_dates = protocol['training_window']
    training = replay(train_dates, {n: rec[0] for n, rec in records.items()})
    spans = {n: pi_spans(plan, states) for n, (plan, states) in records.items()}
    viable = lambda n: all('metrics' in training[c][n] for c in COSTS)
    triggered = sorted((n for n in records if spans[n] and viable(n)),
                       key=lambda n: (-minimum_gain(training, n), n))
    active_shortlist = list(dict.fromkeys([BASE, *triggered[:3]]))
    partial_plans = {}
    for n in active_shortlist:
        plan, states = records[n]
        for cap in (.5, 1.):
            key = f'{n}_cap{cap:g}'
            partial_plans[key] = retain(plan, records[OFF][0], states, cap)
            cases[key] = cases[n]._replace(cap=cap)
            spans[key] = spans[n]
    partial_training = replay(train_dates, partial_plans)
    for c in COSTS:
        training[c].update(partial_training[c])
    plans = {**{n: rec[0] for n, rec in records.items()}, **partial_plans}
    eligible = [n for n in cases if viable(n)]
    best = max(eligible, key=lambda n: minimum_gain(training, n))
    best_active = max((n for n in eligible if spans[n]), key=lambda n: minimum_gain(training, n))
    atomic_write(folder / 'selection.json', canonical(dict(best=best, best_active=best_active,
                                                           active_shortlist=active_shortlist,
                                                           training_gains={n: minimum_gain(training, n) for n in eligible})))
    atomic_write(folder / 'targets.json', canonical(plans))
    atomic_write(folder / 'pi_episodes.json', canonical({n: [[x[0], x[-1], len(x)] for x in days] for n, days in spans.items()}))
    evaluation = {w: replay(dates, plans, w) for w, dates in protocol['windows'].items()}
    restore = {}
    for i, days_to_omit in enumerate(spans[best_active], 1):
        p = cases[best_active]
        ready, state = prepare(p, days_to_omit)
        restore[f'omit_{i}'] = retain(ready, records[OFF][0], state, p.cap) if p.cap else ready
    audit = replay(protocol['windows']['full'], restore, 'audit')
    result = dict(best=best, best_active=best_active, training=training, evaluation=evaluation, audit=audit,
                  cases={n: p._asdict() for n, p in cases.items()},
                  evidence_sha256={p.name: prior.sha(p) for p in folder.glob('*.json')})
    atomic_write(folder / 'results.json', canonical(result))
    lines = ['# JM5 三档分参版的 Pi 顶研究', '', f'训练首选 {best}。有效触发组首选 {best_active}。',
             '区间均为已见历史。0 表示触发后清仓，留仓上限是各腿预算的倍数。', '',
             '| 方案 | Pi 天／段 | 2024 年前 Calmar 主／压力 | 全期 Calmar 主／压力 | 全期回撤 主／压力 | 2024 年起 Calmar 主／压力 |',
             '|---|---:|---:|---:|---:|---:|']
    for n, p in sorted(cases.items(), key=lambda item: (item[0] != BASE, item[0] != OFF,
                                                       -minimum_gain(training, item[0]) if viable(item[0]) else float('inf'))):
        title = '关闭 Pi' if p.entry is None else f'{p.entry:.2f}／{p.release:.2f}，限 {p.cap:g} 倍'
        fields = [title, f'{sum(map(len, spans[n]))}／{len(spans[n])}']
        for rows, metric, fmt in ((training, 'calmar', '.3f'), (evaluation['full'], 'calmar', '.3f'),
                (evaluation['full'], 'drawdown', '.2%'), (evaluation['since2024'], 'calmar', '.3f')):
            data = [rows[c][n].get('metrics', {}) for c in COSTS]
            fields.append('／'.join(format(row[metric], fmt) if metric in row else '触线' for row in data))
        lines.append('| ' + ' | '.join(fields) + ' |')
    lines += ['', '## 逐段解除训练首选的 Pi 保护', '', '| 日期 | 天数 | 全期 Calmar 主／压力 |',
              '|---|---:|---:|']
    for key, days in zip(restore, spans[best_active], strict=True):
        values = '／'.join(f'{three.calmar(audit, key, c):.3f}' for c in COSTS)
        lines.append(f'| {days[0]} 至 {days[-1]} | {len(days)} | {values} |')
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
