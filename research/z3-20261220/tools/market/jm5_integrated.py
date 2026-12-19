"""Freeze and replay the three-regime, Pi-off, bear-recovery JM5 variant."""
import datetime as dt
import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import fmean
from types import FunctionType, SimpleNamespace

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm5_bear_cash as bear
from . import jm5_merge_three as three
from . import jm5_pi as pi
from .jm5_merge_three import COSTS, SYMBOLS, anchors, bollinger, hourly, jm5, prior, sizing


ROOT = jm5.ROOT / 'jm5_integrated'
BASE, OFF, BEAR, JOINT = 'three_regimes', 'without_pi', 'bear_recovery', 'integrated'
NAMES = {BASE: '三档分参母版', OFF: '只关闭 Pi', BEAR: '只调整熊市', JOINT: '整合版'}
SOURCES = {
    BASE: (three.ROOT / '20261127T054517_865850Z', three.TUNED,
           '3f8ba0318aeb88276f0051286899b039f07e4ce938b7f2ac96e9a567df3971d2'),
    OFF: (pi.ROOT / '20261127T055529_855144Z', pi.OFF,
          '1f1d0ac692a4dd8cff30b77f3d7c99a2418d88c58bbc3fc46ad03658f5b72a94'),
    BEAR: (bear.ROOT / 'refine_20261127T061043_900831Z', 'exit25_gap6_1_cap0.5',
           '281f7a580aa540fdc9b7343fa5b8cbfd5f46628ffa6bc94f3353a93e8791e41b'),
}


def cycle_for(tape, line, settings, pi_enabled):
    if pi_enabled:
        return bear.cycle_for(tape, line, settings)
    handoff = anchors.handoff
    top_block = """        if not above200 or pi < 1.8:
            top = False
        elif pi > 2:
            top = True
        after_top = above200 and (top or (after_top and close < ma20 and not rising))"""

    def without_pi(function, before, revised, extra=None):
        if revised.count(top_block) != 1:
            raise ValueError('Archived Pi logic changed')
        revised = revised.replace(top_block, '        top = after_top = False')
        return handoff.local_variant(function, before, revised, extra=extra)

    # Compose source substitutions locally so the archived bear and Pi tools remain replayable.
    local_handoff = SimpleNamespace(decision_variant=handoff.decision_variant, CASES=handoff.CASES,
                                    local_variant=without_pi)
    local_anchors = SimpleNamespace(handoff=local_handoff, floor=anchors.floor)
    variant = FunctionType(bear.cycle_for.__code__, {**bear.cycle_for.__globals__, 'anchors': local_anchors})
    return variant(tape, line, settings)


def build_targets(tape, days, daily, shared_params, settings, pi_enabled):
    line = anchors.levels(tape)[sizing.QUANTILE]
    cycle = cycle_for(tape, line, settings, pi_enabled)
    domains = {d: cycle[d]['reason'] for d in days}
    btc = {d.isoformat(): close for d, _, close, *_ in tape}
    model = jm5.jm4
    boll = {s: bollinger.features(rows, model.jm1.PARAMETERS['bollinger_days']) for s, rows in daily.items()}
    atr = {s: model.drawdown.daily_features(rows) for s, rows in daily.items()}
    closes = {s: {d: c for d, c, *_ in rows} for s, rows in daily.items()}
    rule = model.zscore.Rule(**model.PARAMETERS['zscore'])
    z = model.zscore.zprofiles(btc, closes)[rule.days][rule.source]
    floor_days = {d for d, state in domains.items() if state == 'floor'}
    core = model.floor.make_plan(cycle, days, boll, atr)
    sized = model.zscore.target_plan(core, floor_days, z, rule)
    parent = jm5.plans(sized, cycle, daily, btc)[-1]
    selected = {r: {s: three.shared.Leg(**p) for s, p in legs.items()} for r, legs in shared_params.items()}
    options = {r: tuple((legs[s],) for s in SYMBOLS) for r, legs in selected.items()}
    indicators, readings = three.make_indicators(daily, btc, options)
    combined, _ = three.build(parent, domains, selected, indicators, readings)
    prices = [row[2] for row in tape]
    recovery = {d.isoformat(): (close, i >= 20 and close > prices[i - 20] and close > fmean(prices[i-19:i+1]))
                for i, (d, _, close, *_) in enumerate(tape)}
    if settings.relative_strength:
        raise ValueError('The integrated version uses the same trial allocation for both legs')
    return bear.probe_plan(combined, cycle, recovery, {}, settings), domains


def read_sources():
    source_results, protocols = {}, {}
    for name, (folder, _, digest) in SOURCES.items():
        if prior.sha(folder / 'results.json') != digest:
            raise ValueError(f'Frozen source result changed: {folder.name}')
        result = json.loads((folder / 'results.json').read_bytes())
        for filename in ('protocol.json', 'targets.json', 'candidate.json', 'pi_episodes.json'):
            if filename in result['evidence_sha256'] and prior.sha(folder / filename) != result['evidence_sha256'][filename]:
                raise ValueError(f'Frozen source evidence changed: {folder.name}/{filename}')
        protocol = json.loads((folder / 'protocol.json').read_bytes())
        if any(prior.sha(Path(__file__).with_name(n)) != h for n, h in protocol['code_sha256'].items()):
            raise ValueError(f'Archived implementation changed: {folder.name}')
        if prior.sha(jm5.REGISTRATION) != protocol['baseline_registration_sha256']:
            raise ValueError('Frozen JM5 registration changed')
        source_results[name], protocols[name] = result, protocol
    return source_results, protocols


def run(folder):
    archived, protocols = read_sources()
    common_fields = ('windows', 'seed_usdt', 'fee', 'slippage', 'maintenance', 'drift', 'joint_hourly_drop',
                     'btc_spot_sha256', 'hourly_input_sha256', 'funding_input_sha256')
    protocol = {k: protocols[BASE][k] for k in common_fields}
    if any(q[k] != v for q in protocols.values() for k, v in protocol.items()):
        raise ValueError('Combination sources use different replay settings')
    shared_profile = json.loads((SOURCES[BASE][0] / 'candidate.json').read_bytes())['parameters']
    tuned_bear = bear.Case(**json.loads((SOURCES[BEAR][0] / 'candidate.json').read_bytes())['parameters'])
    standard = bear.Case()
    settings = {BASE: (True, standard), OFF: (False, standard), BEAR: (True, tuned_bear), JOINT: (False, tuned_bear)}
    if prior.sha(prior.btc.SPOT) != protocol['btc_spot_sha256']:
        raise ValueError('Frozen BTC tape changed')
    tape = list(anchors.tape(json.loads(prior.btc.SPOT.read_bytes())))
    four, funding = prior.inputs.load_market()
    markets, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('Frozen market evidence changed')
    daily = {s: list(bollinger.daily_bars(s, bars)) for s, bars in four.items()}
    baseline = json.loads((SOURCES[BASE][0] / 'targets.json').read_bytes())[SOURCES[BASE][1]]
    days = tuple(baseline)
    plans, states = {}, {}
    for name, (pi_on, config) in settings.items():
        plans[name], states[name] = build_targets(tape, days, daily, shared_profile, config, pi_on)
    for name, (source, series, _) in SOURCES.items():
        expected = json.loads((source / 'targets.json').read_bytes())[series]
        if plans[name] != expected:
            raise ValueError(f'Archived standalone targets fail to reproduce: {name}')
    cutoff = protocols[BASE]['training_window'][1][:10]
    truncated = [r for r in tape if r[0].isoformat() < cutoff]
    daily_prefix = {s: [r for r in rows if r[0] < cutoff] for s, rows in daily.items()}
    previous, _ = build_targets(truncated, tuple(d for d in days if d < cutoff), daily_prefix, shared_profile, tuned_bear, False)
    if previous != {d: row for d, row in plans[JOINT].items() if d < cutoff}:
        raise ValueError('Integrated signals depend on later candles')
    code = {n: h for row in protocols.values() for n, h in row['code_sha256'].items()}
    variants = {n: {'pi_enabled': v, 'bear': p._asdict()} for n, (v, p) in settings.items()}
    protocol.update(baseline_registration_sha256=prior.sha(jm5.REGISTRATION), variants=variants,
                    shared_regime_parameters=shared_profile, all_windows_seen=True,
                    source_runs={n: {'run': f.relative_to(jm5.ROOT).as_posix(), 'case': k, 'results_sha256': h}
                                 for n, (f, k, h) in SOURCES.items()},
                    code_sha256={**code, Path(__file__).name: prior.sha(__file__)})
    folder.mkdir(parents=True, exist_ok=False)
    for fn, data in (('protocol.json', protocol), ('targets.json', plans), ('states.json', states)):
        atomic_write(folder / fn, canonical(data))
    replay_args = dict(seed=protocol['seed_usdt'], fee=protocol['fee'], maintenance=protocol['maintenance'],
                       drift=protocol['drift'], drop=protocol['joint_hourly_drop'], **hourly.daily_anchors(four))

    def replay(window, dates, targets):
        start, end = map(bollinger.to_stamp, dates)
        trading = {s: [r for r in rows if start <= r[0] < end] for s, rows in markets.items()}
        data, accounts = {}, {}
        for c, slip in protocol['slippage'].items():
            by_case, ledgers = data[c], accounts[c] = {}, {}
            for n, plan in targets.items():
                account, diagnostics = hourly.book.replay(trading, plan, slip, **replay_args)
                encoded = canonical(account)
                if n in SOURCES:
                    path, case, _ = SOURCES[n]
                    fn = f'{window}_{c}_{case}.json'
                    if (prior.sha(path / fn) != archived[n]['evidence_sha256'][fn] or encoded != (path / fn).read_bytes()):
                        raise ValueError(f'Archived standalone account fails to reproduce: {window}/{c}/{n}')
                stats = by_case[n] = three.shared.account_stats(account, start, end)
                stats['hourly_guard_count'] = len(diagnostics['alerts'])
                ledgers[n] = account
                atomic_write(folder / f'{window}_{c}_{n}.json', encoded)
        return data, accounts

    evaluated = {w: replay(w, dates, plans) for w, dates in protocol['windows'].items()}
    evaluation = {w: data for w, (data, _) in evaluated.items()}
    full_accounts = evaluated['full'][1]
    windowsize = lambda n: {c: full_accounts[c][n] for c in COSTS}
    blocks = jm5.strongest_spans(plans[OFF], plans[JOINT], windowsize(OFF), windowsize(JOINT))
    restored = {f'restore_{i}': days for i, days in enumerate(dict.fromkeys(blocks.values()), 1)}
    audit, _ = replay('audit', protocol['windows']['full'],
                      {n: {**plans[JOINT], **{d: plans[OFF][d] for d in ds}} for n, ds in restored.items()})
    pi_episodes = json.loads((SOURCES[OFF][0] / 'pi_episodes.json').read_bytes())[pi.BASE]
    first, last, _ = pi_episodes[0]
    end = (dt.date.fromisoformat(last) + dt.timedelta(days=1)).isoformat()
    pi_interval = {n: {c: jm5.jm4.drawdown.fixed_interval(full_accounts[c][n]['ledger'], first, end) for c in COSTS}
                   for n in (BEAR, JOINT)}
    probes = {n: [d for d, row in plan.items() if states[n][d] == bear.BEAR and any(row.values())]
              for n, plan in plans.items()}
    frozen = dict(id='jm5-integrated', status='RESEARCH_CANDIDATE', parameters=variants[JOINT],
                  merged_regime_parameters=shared_profile, source_run=folder.name, holdout='pending',
                  parameter_sha256=hashlib.sha256(canonical([variants[JOINT], shared_profile])).hexdigest(),
                  historical={w: {c: rows[c][JOINT] for c in COSTS} for w, rows in evaluation.items()})
    atomic_write(folder / 'candidate.json', canonical(frozen))
    result = dict(evaluation=evaluation, audit=audit, restored=restored, probe_dates=probes,
                  state_days={n: dict(Counter(rows.values())) for n, rows in states.items()},
                  original_pi_interval={'dates': [first, end], 'metrics': pi_interval},
                  evidence_sha256={p.name: prior.sha(p) for p in folder.glob('*.json')})
    atomic_write(folder / 'results.json', canonical(result))
    lines = ['# JM5 最新研究整合版', '', 'ETH／SOL 各半预算，关闭 Pi，采用三档分参与普通熊市企稳试仓。'
             '两个对照窗口均为已见历史。', '',
             '| 方案 | 全期 Calmar 主／压力 | 全期回撤 主／压力 | 全期年化 主／压力 | 2024 年起 Calmar 主／压力 |',
             '|---|---:|---:|---:|---:|']
    for n in NAMES:
        fields = [NAMES[n]]
        for w, k, fmt in (('full', 'calmar', '.3f'), ('full', 'drawdown', '.2%'),
                          ('full', 'cagr', '.2%'), ('since2024', 'calmar', '.3f')):
            fields.append('／'.join(format(evaluation[w][c][n]['metrics'][k], fmt) for c in COSTS))
        lines.append('| ' + ' | '.join(fields) + ' |')
    lines.extend(['', '## 恢复最大贡献段', ''])
    for n, ds in restored.items():
        values = '／'.join(f'{three.calmar(audit, n, c):.3f}' for c in COSTS)
        lines.append(f'- {ds[0]} 至 {ds[-1]} 恢复只关闭 Pi 的目标，全期 Calmar 为 {values}。')
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
