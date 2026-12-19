"""Tune bear-market entry, re-entry, and small recovery positions on JM5."""
import datetime as dt
import itertools
import json
from collections import Counter
from pathlib import Path
from statistics import fmean
from types import FunctionType
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm5_merge_three as three
from .jm5_merge_three import COSTS, SYMBOLS, anchors, bollinger, hourly, jm5, prior, sizing


ROOT = jm5.ROOT / 'jm5_bear_cash'
SOURCE = three.ROOT / '20261127T054517_865850Z'
SOURCE_SHA = '3f8ba0318aeb88276f0051286899b039f07e4ce938b7f2ac96e9a567df3971d2'
BASE, BEAR = 'three_regimes', 'bear'


class Case(NamedTuple):
    bear_below_band: float = .02
    wait: int = 2
    require_rising_ma20: bool = True
    probe_gross: float = 0.
    probe_gap: float | None = None
    confirmation: int = 1
    relative_strength: bool = False


def specifications():
    exit_cases = {f'exit_{p:g}': Case(bear_below_band=p / 100) for p in (0, 1, 1.5, 2.5, 3)}
    waiting = {f'wait_{d}': Case(wait=d) for d in (0, 1, 3, 4)}
    waiting.update(wait_0_no_trend=Case(wait=0, require_rising_ma20=False),
                   wait_2_no_trend=Case(require_rising_ma20=False))
    probe = {f'probe_{gap}_{days}_{gross:g}': Case(probe_gross=gross, probe_gap=gap / 100, confirmation=days)
             for gap, days, gross in itertools.product((3, 6, 10), (1, 2), (.25, .5))}
    probe.update({f'probe_relative_{gross:g}': Case(probe_gross=gross, probe_gap=.06, confirmation=2,
                                                   relative_strength=True) for gross in (.25, .5)})
    probe['bear_quarter_always'] = Case(probe_gross=.25)
    return {BASE: Case(), **exit_cases, **waiting, **probe}, {'exit': exit_cases, 'waiting': waiting, 'probe': probe}


def cycle_for(tape, line, case):
    handoff = anchors.handoff
    factory = handoff.decision_variant
    replacements = (
        (anchors.floor.FLOOR_FORMULA, 'floor_by_date.get(day)'),
        ('elif close < band * .98:', 'elif close < band * (1 - bear_below):'),
        ("    previous = 'cash'\n", "    previous = 'cash'\n    cash_origin = None\n"),
        ("target == 'normal' and (cash_days < 2 or not rising)",
         "target == 'normal' and (cash_days < (bear_wait if cash_origin == 'bear' else 2)\n"
         "                                            or (not rising and (cash_origin != 'bear' or bear_rising)))"),
        ("        previous = target\n",
         "        if target != 'cash':\n"
         "            cash_origin = None\n"
         "        elif reason != 'cooldown':\n"
         "            cash_origin = reason\n"
         "        previous = target\n"),
    )

    def substitute(function, before, revised):
        for old, new in replacements:
            if revised.count(old) != 1:
                raise ValueError(f'Original BTC cycle fragment changed: {old!r}')
            revised = revised.replace(old, new)
        extra = {'floor_by_date': line, 'bear_below': case.bear_below_band, 'bear_wait': case.wait,
                 'bear_rising': case.require_rising_ma20}
        return handoff.local_variant(function, before, revised, extra=extra)

    builder = FunctionType(factory.__code__, {**factory.__globals__, 'local_variant': substitute})
    decision = builder(*handoff.CASES['floor_reentry_weight_10pp'])
    return decision({d.isoformat(): (opened, max(opened, close), low, close)
                     for d, opened, close, low, _, _ in tape}, {})


def probe_plan(base, cycle, recovery, relative, case):
    gross = case.probe_gross
    if not gross:
        return base
    out, streak = {}, 0
    for day, initial in base.items():
        state = cycle[day]
        close, above_rising_ma20 = recovery[day]
        is_bear = state['reason'] == BEAR
        open_probe = is_bear and (case.probe_gap is None or (
            above_rising_ma20 and close >= state['band'] * (1 - case.probe_gap)))
        streak = streak + 1 if open_probe else 0
        if streak >= case.confirmation:
            if any(initial.values()):
                raise ValueError(f'Bear probe would overwrite an existing position: {day}')
            out[day] = {s: gross * prior.WEIGHT if not case.relative_strength or relative[s].get(day, False)
                        else 0. for s in SYMBOLS}
        else:
            out[day] = initial
    return out


def label(n, settings):
    if n == BASE:
        return '原三档分参'
    pieces = []
    if settings.bear_below_band != .02:
        pieces.append(f'低于支撑带 {settings.bear_below_band:.1%} 转熊')
    if settings.wait != 2 or not settings.require_rising_ma20:
        pieces.append(f'等 {settings.wait} 天' + ('，允许均线未转升' if not settings.require_rising_ma20 else ''))
    if settings.probe_gross:
        prefix = f'距支撑 {settings.probe_gap:.0%}、确认 {settings.confirmation} 天' if settings.probe_gap is not None else '普通熊市全段'
        pieces.append(prefix + f'，试仓 {settings.probe_gross:g} 倍' + ('，分腿相对走强' if settings.relative_strength else ''))
    return '＋'.join(pieces)


def run(folder):
    if prior.sha(SOURCE / 'results.json') != SOURCE_SHA:
        raise ValueError('Frozen three-regime results changed')
    source = json.loads((SOURCE / 'results.json').read_bytes())
    for name in ('protocol.json', 'targets.json', 'candidate.json'):
        if prior.sha(SOURCE / name) != source['evidence_sha256'][name]:
            raise ValueError(f'Frozen three-regime evidence changed: {name}')
    protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    if any(prior.sha(Path(__file__).with_name(n)) != h for n, h in protocol['code_sha256'].items()):
        raise ValueError('Archived implementation changed')
    if prior.sha(jm5.REGISTRATION) != protocol['baseline_registration_sha256']:
        raise ValueError('JM5 registration changed')
    if prior.sha(prior.btc.SPOT) != protocol['btc_spot_sha256']:
        raise ValueError('Frozen BTC data changed')
    tape = list(anchors.tape(json.loads(prior.btc.SPOT.read_bytes())))
    line = anchors.levels(tape)[sizing.QUANTILE]
    btc = {d.isoformat(): close for d, _, close, *_ in tape}
    prices = [row[2] for row in tape]
    recovery = {d.isoformat(): (close, i >= 20 and close > prices[i - 20] and close > fmean(prices[i - 19:i + 1]))
                for i, (d, _, close, *_) in enumerate(tape)}
    four, funding = prior.inputs.load_market()
    markets, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('Frozen ETH/SOL data changed')
    daily = {s: list(bollinger.daily_bars(s, rows)) for s, rows in four.items()}
    closes = {s: {d: c for d, c, *_ in rows} for s, rows in daily.items()}
    pairs = {s: [(d, c / btc[d]) for d, c in p.items()] for s, p in closes.items()}
    relative = {s: {d: ratio > rows[i - 20][1] for i, (d, ratio) in enumerate(rows) if i >= 20}
                for s, rows in pairs.items()}
    frozen = json.loads((SOURCE / 'targets.json').read_bytes())[three.TUNED]
    parent_params = json.loads((SOURCE / 'candidate.json').read_bytes())['parameters']
    chosen = {r: {s: three.shared.Leg(**leg) for s, leg in legs.items()} for r, legs in parent_params.items()}
    options = {r: tuple((legs[s],) for s in SYMBOLS) for r, legs in chosen.items()}
    z, reversal = three.make_indicators(daily, btc, options)
    jm4 = jm5.jm4
    boll = {s: bollinger.features(rows, jm4.jm1.PARAMETERS['bollinger_days']) for s, rows in daily.items()}
    atr = {s: jm4.drawdown.daily_features(rows) for s, rows in daily.items()}
    rule = jm4.zscore.Rule(**jm4.PARAMETERS['zscore'])
    floor_z = jm4.zscore.zprofiles(btc, closes)[rule.days][rule.source]
    cases, families = specifications()
    cycles = {}

    def make(case):
        core_case = case[:3]
        if core_case not in cycles:
            cycle = cycle_for(tape, line, case)
            raw = jm4.floor.make_plan(cycle, frozen, boll, atr)
            floor = {d for d in frozen if cycle[d]['reason'] == 'floor'}
            sized = jm4.zscore.target_plan(raw, floor, floor_z, rule)
            parent = jm5.plans(sized, cycle, daily, btc)[-1]
            regimes = {d: cycle[d]['reason'] for d in frozen}
            cycles[core_case] = cycle, three.build(parent, regimes, chosen, z, reversal)[0]
        cycle, plan = cycles[core_case]
        return probe_plan(plan, cycle, recovery, relative, case), cycle

    plans = {n: make(p) for n, p in cases.items()}
    if plans[BASE][0] != frozen:
        raise ValueError('Three-regime baseline targets did not reproduce')
    cutoff = protocol['training_window'][1][:10]
    prefix = [r for r in tape if r[0].isoformat() < cutoff]
    for values, (cycle, _) in cycles.items():
        short = cycle_for(prefix, line, Case(*values))
        if short != {d: row for d, row in cycle.items() if d < cutoff}:
            raise ValueError('The state model reads bars after the cutoff')
    protocol.update(bear_cases={n: p._asdict() for n, p in cases.items()}, max_combinations=4,
                    selection='dual-cost minimum Calmar improvement before 2024; best of each family and their combinations',
                    bear_reference_run=SOURCE.name, bear_reference_sha256=SOURCE_SHA,
                    code_sha256={**protocol['code_sha256'], Path(__file__).name: prior.sha(__file__)})
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    kwargs = dict(seed=protocol['seed_usdt'], fee=protocol['fee'], maintenance=protocol['maintenance'],
                  drift=protocol['drift'], drop=protocol['joint_hourly_drop'], **hourly.daily_anchors(four))

    def replay(dates, targets, window=None):
        start, end = map(bollinger.to_stamp, dates)
        rows = {s: [r for r in bars if start <= r[0] < end] for s, bars in markets.items()}
        results = {}
        for c, slip in protocol['slippage'].items():
            scores = results[c] = {}
            for n, target in targets.items():
                account, _ = hourly.book.replay(rows, target, slip, **kwargs)
                scores[n] = three.shared.account_stats(account, start, end)
                if window:
                    payload = canonical(account)
                    if n == BASE and payload != (SOURCE / f'{window}_{c}_{three.TUNED}.json').read_bytes():
                        raise ValueError(f'Baseline ledger differs: {window}/{c}')
                    atomic_write(folder / f'{window}_{c}_{n}.json', payload)
        return results

    train_dates = protocol['training_window']
    training = replay(train_dates, {n: p[0] for n, p in plans.items()})

    def gain(results, n):
        if not all('metrics' in results[c][n] for c in COSTS):
            return float('-inf')
        return min(three.calmar(results, n, c) - three.calmar(results, BASE, c) for c in COSTS)

    top = {group: max(rows, key=lambda n: gain(training, n)) for group, rows in families.items()}
    exit_rule, wait_rule, probe_rule = (cases[top[key]] for key in ('exit', 'waiting', 'probe'))
    merged = {
        'exit_wait': wait_rule._replace(bear_below_band=exit_rule.bear_below_band),
        'exit_probe': probe_rule._replace(bear_below_band=exit_rule.bear_below_band),
        'wait_probe': probe_rule._replace(wait=wait_rule.wait, require_rising_ma20=wait_rule.require_rising_ma20),
        'all_three': probe_rule._replace(bear_below_band=exit_rule.bear_below_band, wait=wait_rule.wait,
                                        require_rising_ma20=wait_rule.require_rising_ma20),
    }
    extras = {n: make(p) for n, p in merged.items()}
    extra_training = replay(train_dates, {n: p[0] for n, p in extras.items()})
    for c in COSTS:
        training[c].update(extra_training[c])
    cases.update(merged)
    plans.update(extras)
    selection = max(cases, key=lambda n: gain(training, n))
    targets = {n: p[0] for n, p in plans.items()}
    atomic_write(folder / 'selection.json', canonical(dict(selected=selection, family_winners=top,
                                                           settings={n: p._asdict() for n, p in cases.items()})))
    atomic_write(folder / 'targets.json', canonical(targets))
    evaluation = {w: replay(dates, targets, w) for w, dates in protocol['windows'].items()}
    overall = max(cases, key=lambda n: gain(evaluation['full'], n))
    counts = {}
    for n, (target, cycle) in plans.items():
        changed = sum(target[d] != frozen[d] for d in frozen)
        active = [d for d, row in target.items() if cycle[d]['reason'] == BEAR and any(row.values())]
        bears = Counter(cycle[d]['reason'] for d in frozen)
        counts[n] = dict(changed=changed, bear_days=bears[BEAR], cooldown_days=bears['cooldown'], active_bear_days=active)
    audit, restored = {}, {}
    if overall != BASE and targets[overall] != frozen:
        base_accounts, chosen_accounts = ({c: json.loads((folder / f'full_{c}_{n}.json').read_bytes()) for c in COSTS}
                                          for n in (BASE, overall))
        for i, block in enumerate(dict.fromkeys(jm5.strongest_spans(frozen, targets[overall], base_accounts,
                                                                   chosen_accounts).values()), 1):
            restored[f'omit_{i}'] = block
        restorations = {n: {**targets[overall], **{d: frozen[d] for d in block}} for n, block in restored.items()}
        audit = replay(protocol['windows']['full'], restorations, 'audit')
    result = dict(training_best=selection, full_best=overall, family_winners=top, settings={n: p._asdict() for n, p in cases.items()},
                  training=training, evaluation=evaluation, activity=counts, audit=audit, restoration_days=restored,
                  evidence_sha256={p.name: prior.sha(p) for p in folder.glob('*.json')})
    atomic_write(folder / 'results.json', canonical(result))
    lines = ['# JM5 普通熊市空仓参数', '', f'训练首选 {selection}，全期较优 {overall}。全部窗口属于已见历史。', '',
             '| 方案 | 全期 Calmar 主／压力 | 全期回撤 主／压力 | 2024 年起 Calmar 主／压力 | 普通熊市试仓日 |',
             '|---|---:|---:|---:|---:|']
    for n in sorted(cases, key=lambda n: (n != BASE, -gain(evaluation['full'], n), n)):
        fields = [label(n, cases[n])]
        for w, metric, fmt in (('full', 'calmar', '.3f'), ('full', 'drawdown', '.2%'), ('since2024', 'calmar', '.3f')):
            rows = [evaluation[w][c][n].get('metrics', {}) for c in COSTS]
            fields.append('／'.join(format(row[metric], fmt) if metric in row else '触线' for row in rows))
        fields.append(str(len(counts[n]['active_bear_days'])))
        lines.append('| ' + ' | '.join(fields) + ' |')
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
