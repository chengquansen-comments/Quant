"""Ablate and stack the frozen JM strategy layers on one stated replay protocol."""
import datetime as dt
import hashlib
import itertools
import json
from pathlib import Path
from statistics import fmean
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import eth_sol_bollinger as bollinger
from . import eth_sol_cycle_roll as prior
from . import eth_sol_hourly_guard as hourly
from . import eth_sol_leverage_guard as four_hour
from . import eth_sol_bollinger_reversal as reversal
from . import eth_sol_bollinger_reversal_tune as reversal_tune
from . import jm1
from . import jm2
from . import jm2_drawdown as drawdown
from . import jm3
from . import jm3_floor_anchors as floor_anchors
from . import jm3_floor_stabilization as stabilization
from . import jm3_floor_zscore as zscore


ROOT = prior.ROOT.parent / 'jm_factorial'
WAIT_SOURCE = stabilization.ROOT / '20261127T021816_799097Z'
FLOOR_SOURCE = floor_anchors.ROOT / '20261127T014948_670918Z'
Z_SOURCE = zscore.ROOT / '20261127T020636_015539Z'
SEPARATE_SOURCE = prior.ROOT.parent / 'eth_sol_bollinger_separate' / '20261126T170526_287240Z'
H, A, Q, Z, W = 'hourly_guard', 'sol_atr', 'quantile_floor', 'floor_zscore', 'floor_wait'
FACTORS = {H: '一小时双跌保护', A: 'SOL 单腿退档', Q: '分位保底线', Z: '保底 Z-score 调仓', W: '等待企稳'}
ALL = frozenset(FACTORS)
JM3_FACTORS = frozenset((H, A))
LOW = reversal_tune.Params(25, 40, 1, 3.)
HIGH = reversal_tune.Params(25, 55, 1, 1.2)
RELATIVE = zscore.Rule('relative', 40, 1, .30)
BTC_LOW = zscore.Rule('btc', 40, -1, .30)


class Case(NamedTuple):
    target: dict
    clock: str


def case_id(enabled):
    if not enabled:
        return 'jm1'
    return '+'.join(name for name in FACTORS if name in enabled)


def switches():
    return [frozenset(name for name, on in zip(FACTORS, selection) if on)
            for selection in itertools.product((False, True), repeat=len(FACTORS))]


def overlay_reversal(plan, raw, low, high):
    out = {}
    for day, weights in plan.items():
        row = weights.copy()
        for s in prior.SYMBOLS:
            capped = raw[day][s] == drawdown.ATTACK and row[s] == drawdown.RETREAT
            if day in low[s] and not capped:
                row[s] = max(row[s], low[s][day])
            if day in high[s]:
                row[s] = min(row[s], high[s][day])
        out[day] = row
    return out


def factor_statistics(data):
    """Calmar contrasts on complete pairs of a full factorial grid."""
    def pair_score(groups, factor):
        return [data[g | {factor}] - data[g] for g in groups if g | {factor} in data]

    stats = {}
    for f in FACTORS:
        changes = pair_score((g for g in data if f not in g), f)
        single = frozenset((f,))
        stats[f] = dict(
            isolated=data[single] - data[frozenset()] if single in data and frozenset() in data else None,
            all_on_drop=data[ALL] - data[ALL - {f}] if ALL in data and ALL - {f} in data else None,
            marginal=fmean(changes) if changes else None, contexts=len(changes))
    interactions = {}
    for first, second in itertools.combinations(FACTORS, 2):
        increments = []
        for case in data:
            if first in case or second in case:
                continue
            left, right, both = case | {first}, case | {second}, case | {first, second}
            if all(k in data for k in (left, right, both)):
                increments.append(data[both] - data[left] - data[right] + data[case])
        interactions[f'{first} + {second}'] = dict(
            calmar=fmean(increments) if increments else None, contexts=len(increments))
    return dict(effects=stats, interactions=interactions)


def pair(data, case, key, percentage=False):
    values = [data[c][case].get('metrics', {}).get(key) for c in ('main', 'stress')]
    return '／'.join('—' if x is None else f'{x:.2%}' if percentage else f'{x:.3f}' for x in values)


def report(protocol, results):
    names = protocol['cases']
    effects = results['contrasts']['full']
    lines = ['# JM 因子消融与叠加回放', '',
             '五个核心开关全交叉，比较各自单独加入、从全开方案逐项拿掉，以及跨组合的平均影响。'
             '战术反转在 JM3 和全开两条底板上分别测低位、高位与两侧。其余曾测试的互斥机制列为替代对照。', '',
             '条件组合在已看历史回放。排名以截至 2024 年初两种成本较弱的 Calmar 增量为准。'
             '含等待的方案才进入当前约束下的候选对照。', '',
             '| 核心因子 | 单独加入 ΔCalmar 主／压力 | 全开时保留因子贡献 主／压力 | 全组合平均 ΔCalmar 主／压力 |',
             '|---|---:|---:|---:|']
    for f, title in FACTORS.items():
        values = ['／'.join(f'{x:+.3f}' if x is not None else '—'
                  for x in (effects[c]['effects'][f][k] for c in ('main', 'stress')))
                  for k in ('isolated', 'all_on_drop', 'marginal')]
        lines.append('| ' + ' | '.join([title, *values]) + ' |')
    lines.extend(['', '## 平均二阶交互的全期 Calmar 增量', '',
                  '| 因子搭配 | 主／压力 | 配对数 主／压力 |',
                  '|---|---:|---:|'])
    for combo in effects['main']['interactions']:
        items = [effects[c]['interactions'][combo] for c in ('main', 'stress')]
        title = '＋'.join(FACTORS[k] for k in combo.split(' + '))
        gain = '／'.join('—' if r['calmar'] is None else f'{r["calmar"]:+.3f}' for r in items)
        lines.append(f'| {title} | {gain} | ' + '／'.join(str(r['contexts']) for r in items) + ' |')
    lines.extend(['', '## 完整组合结果', '',
                  '| 方案 | 全期年化 主／压力 | 最大回撤 主／压力 | 全期 Calmar 主／压力 | 2024 年起 Calmar 主／压力 | 训练最小 ΔCalmar |',
                  '|---|---:|---:|---:|---:|---:|'])
    for name, title in names.items():
        old, recent = results['evaluation']['full'], results['evaluation']['since2024']
        gain = results['training_min_gains'].get(name)
        row = [title, pair(old, name, 'cagr', True), pair(old, name, 'drawdown', True), pair(old, name, 'calmar'),
               pair(recent, name, 'calmar'), f'{gain:+.3f}' if gain is not None else '—']
        lines.append('| ' + ' | '.join(row) + ' |')
    lines.append('')
    return '\n'.join(lines)


def run(folder):
    registered = jm3.verify_replay()
    if canonical(registered) != jm3.REGISTRATION.read_bytes():
        raise ValueError('JM3 registration differs from source')
    source = json.loads((WAIT_SOURCE / 'protocol.json').read_bytes())
    code = source['code_sha256']
    if any(prior.sha(Path(__file__).with_name(name)) != digest for name, digest in code.items()):
        raise ValueError('A frozen source file changed')
    if prior.sha(prior.btc.SPOT) != source['btc_spot_sha256']:
        raise ValueError('BTC spot tape differs from the frozen source')
    four, funding = prior.inputs.load_market()
    hour, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != source['hourly_input_sha256'] or funding != source['funding_input_sha256']:
        raise ValueError('Market data differs from the frozen source')
    tape = list(floor_anchors.tape(json.loads(prior.btc.SPOT.read_bytes())))
    floors = floor_anchors.levels(tape)
    frozen_jm1 = json.loads((jm1.SOURCE / 'targets.json').read_bytes())
    dates = frozen_jm1[jm1.CASE].keys()
    alt_bars = {s: list(bollinger.daily_bars(s, rows)) for s, rows in four.items()}
    price = {d.isoformat(): close for d, _, close, *_ in tape}
    alt_prices = {s: {d: close for d, close, *_ in rows} for s, rows in alt_bars.items()}
    fields = {s: bollinger.features(rows, jm1.PARAMETERS['bollinger_days']) for s, rows in alt_bars.items()}
    retreats = {s: drawdown.daily_features(rows) for s, rows in alt_bars.items()}
    reversal_fields = {s: reversal.features(rows) for s, rows in alt_bars.items()}
    profiles = zscore.zprofiles(price, alt_prices)
    base, with_retreat, floor_days, ready, tactical = {}, {}, {}, {}, {}
    cutoff = source['windows']['since2024'][0][:10]
    tape_prefix = [row for row in tape if row[0].isoformat() < cutoff]
    for use_quantile, key in ((False, 'original'), (True, 'quantile_25')):
        state = floor_anchors.cycle_with_line(tape, floors[key])
        left_state = floor_anchors.cycle_with_line(tape_prefix, {d: x for d, x in floors[key].items() if d < cutoff})
        if left_state != {d: value for d, value in state.items() if d < cutoff}:
            raise ValueError(f'BTC cycle differs with appended data: {key}')
        daily = {d: {'cycle': state[d]['target']} for d in dates}
        reference = {d: dict.fromkeys(prior.SYMBOLS, prior.WEIGHT * prior.CYCLE_REFERENCE[state[d]['target']]) for d in dates}
        base[use_quantile] = bollinger.make_targets(
            daily, reference, fields, jm1.PARAMETERS['entry_stddevs'], jm1.PARAMETERS['confirmation'],
            jm1.PARAMETERS['sizing'])
        with_retreat[use_quantile] = drawdown.target_plan(
            base[use_quantile], retreats, (drawdown.SOL,), False,
            jm3.PARAMETERS['retreat_above_atr_multiple'])
        floor_days[use_quantile] = {d for d in dates if state[d]['reason'] == 'floor'}
        ready[use_quantile], _ = stabilization.stabilization(tape, floor_days[use_quantile], 'rise1', False)
        prefix_ready, _ = stabilization.stabilization(tape_prefix, floor_days[use_quantile], 'rise1', False)
        if prefix_ready != {d for d in ready[use_quantile] if d < cutoff}:
            raise ValueError(f'Wait state differs with appended data: {key}')
        tactical[use_quantile] = {
            side: reversal_tune.generate(daily, reversal_fields, side, settings)[0]
            for side, settings in (('low', LOW), ('high', HIGH))}
    if base[False] != frozen_jm1[jm1.CASE]:
        raise ValueError('JM1 target plan did not reproduce')
    if with_retreat[False] != json.loads((jm3.SOURCE / 'targets.json').read_bytes())[jm3.CASE]:
        raise ValueError('JM3 target plan did not reproduce')

    cases, names, core = {}, {}, {}
    for enabled in switches():
        name = case_id(enabled)
        quantile = Q in enabled
        plan = with_retreat[quantile] if A in enabled else base[quantile]
        if Z in enabled:
            plan = zscore.target_plan(plan, floor_days[quantile], profiles[RELATIVE.days][RELATIVE.source], RELATIVE)
        if W in enabled:
            plan = stabilization.wait_plan(plan, floor_days[quantile], ready[quantile])
        cases[name] = Case(plan, 'hour' if H in enabled else 'none')
        names[name] = '＋'.join(title for f, title in FACTORS.items() if f in enabled) or 'JM1 原版'
        core[name] = enabled
    for enabled, title in ((JM3_FACTORS, 'JM3'), (ALL, '五开关全开')):
        parent = case_id(enabled)
        quantile = Q in enabled
        blank = {s: {} for s in prior.SYMBOLS}
        for mode, low, high in (('低位反转', True, False), ('高位减仓', False, True), ('双侧反转', True, True)):
            name = f'{parent}+{("low" if low else "")}{("high" if high else "")}'
            plan = overlay_reversal(cases[parent].target, base[quantile],
                                    tactical[quantile]['low'] if low else blank,
                                    tactical[quantile]['high'] if high else blank)
            cases[name], names[name] = Case(plan, 'hour'), f'{title}＋{mode}'

    alternative_z = zscore.target_plan(with_retreat[True], floor_days[True], profiles[40]['btc'], BTC_LOW)
    alternative_z = stabilization.wait_plan(alternative_z, floor_days[True], ready[True])
    variants = {
        'cycle_only': ('园园常态固定 1.4 倍', Case(frozen_jm1['cycle_reference'], 'none')),
        'four_hour_guard': ('JM1＋四小时双跌保护', Case(base[False], 'four')),
        'separate_breakout': ('JM1 替换为原分参版', Case(
            json.loads((SEPARATE_SOURCE / 'targets.json').read_bytes())['portfolio'], 'none')),
        'sol_fixed_cap': ('JM2＋SOL 单腿限 2 倍', Case(drawdown.target_plan(
            base[False], retreats, (drawdown.SOL,), False, entry_cap=True), 'hour')),
        'weak_standby': ('JM3＋弱势待机降档', Case(drawdown.target_plan(
            base[False], retreats, (drawdown.SOL,), True), 'hour')),
        'btc_z_replacement': ('五开关全开，改用 BTC 低位分数', Case(alternative_z, 'hour')),
    }
    for name, (title, case) in variants.items():
        names[name], cases[name] = title, case
    protocol = {k: source[k] for k in ('windows', 'seed_usdt', 'fee', 'slippage', 'maintenance', 'drift',
                                        'btc_spot_sha256', 'funding_input_sha256', 'hourly_input_sha256')}
    protocol.update(jm1_sha256=prior.sha(jm1.REGISTRATION), jm2_sha256=prior.sha(jm2.REGISTRATION),
                    jm3_sha256=prior.sha(jm3.REGISTRATION), cases=names, core={
                        k: [f for f in FACTORS if f in rows] for k, rows in core.items()}, factors=FACTORS,
                    reversal_low=LOW._asdict(), reversal_high=HIGH._asdict(), training_end=cutoff,
                    code_sha256={**code, Path(__file__).name: prior.sha(__file__),
                                 **{Path(module.__file__).name: prior.sha(module.__file__)
                                    for module in (reversal, reversal_tune)}},
                    source_hashes={str(path.relative_to(prior.ROOT.parent)): prior.sha(path)
                        for path in (WAIT_SOURCE / 'protocol.json', FLOOR_SOURCE / 'protocol.json',
                                     Z_SOURCE / 'protocol.json', SEPARATE_SOURCE / 'targets.json',
                                     reversal_tune.SOURCE / 'protocol.json')})
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    atomic_write(folder / 'targets.json', canonical({name: row.target for name, row in cases.items()}))

    frozen_refs = {
        'jm1': (jm1.SOURCE, jm1.CASE),
        case_id({H}): (jm2.SOURCE, f'{jm2.CASE}_anchored'),
        case_id(JM3_FACTORS): (jm3.SOURCE, jm3.CASE),
        case_id(ALL - {W}): (Z_SOURCE, 'relative_40_trend_0.3'),
        case_id(ALL): (WAIT_SOURCE, 'relative_40_trend_0.3_rise1_hold'),
    }
    anchors = hourly.daily_anchors(four)
    evaluation, training, hashes_by_case = {}, {c: {} for c in protocol['slippage']}, {}
    for w, (left, right) in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, (left, right))
        hours = {s: [r for r in bars if start <= r[0] < end] for s, bars in hour.items()}
        four_hours = {s: [r for r in bars if start <= r[0] < end] for s, bars in four.items()}
        evaluation[w] = {}
        for c, slip in protocol['slippage'].items():
            outcomes = evaluation[w][c] = {}
            for name, case in cases.items():
                settings = dict(seed=protocol['seed_usdt'], fee=protocol['fee'],
                                maintenance=protocol['maintenance'], drift=protocol['drift'])
                if case.clock == 'four':
                    account, diagnostics = four_hour.book.replay(
                        four_hours, case.target, slip, shock_guard=True, **settings)
                else:
                    drop = jm2.PARAMETERS['joint_minimum_hourly_drop'] if case.clock == 'hour' else None
                    account, diagnostics = hourly.book.replay(hours, case.target, slip, drop=drop, **anchors, **settings)
                data = canonical(account)
                filename = f'{w}_{c}_{name}.json'
                hashes_by_case[filename] = hashlib.sha256(data).hexdigest()
                if name in frozen_refs:
                    src, stem = frozen_refs[name]
                    archive = (src / f'{w}_{c}_{stem}.json').read_bytes()
                    if name == 'jm1':
                        if not hourly.same_daily_book(account, json.loads(archive)):
                            raise ValueError(f'JM1 baseline does not reproduce in {w}/{c}')
                    elif archive != data:
                        raise ValueError(f'Baseline does not reproduce: {w}/{c}/{name}')
                summary = four_hour.risk_metrics(account, start, end)
                summary['protection_fills'] = sum(a['fills'] > 0 for a in diagnostics['alerts'])
                outcomes[name] = summary
                if w == 'full':
                    ledger = account['ledger']
                    first_close = prior.btc.date_at(start + prior.book.DAY)
                    training[c][name] = prior.measure(ledger, first_close, cutoff) if ledger[-1]['date'] >= cutoff else None
                atomic_write(folder / filename, data)
    contrasts = {w: {c: factor_statistics({enabled: row[name]['metrics']['calmar']
                 for name, enabled in core.items() if 'metrics' in row[name]})
                 for c, row in costs.items()} for w, costs in evaluation.items()}
    benchmark = case_id(JM3_FACTORS)
    gains = {name: min(training[c][name]['calmar'] - training[c][benchmark]['calmar'] for c in training)
             for name in cases if all(training[c][name] is not None for c in training)}
    wait_names = [name for name, enabled in core.items() if W in enabled]
    wait_names.extend([name for name in cases if name.startswith(case_id(ALL) + '+') or name == 'btc_z_replacement'])
    qualifying = [name for name in wait_names if all(
        'metrics' in row[name] and row[name]['metrics']['calmar'] - row[benchmark]['metrics']['calmar'] >= .10
        for row in evaluation['full'].values())]
    result = dict(evaluation=evaluation, training=training, training_min_gains=gains, contrasts=contrasts,
                  waits=wait_names, passes_historical_gate=qualifying, ledger_sha256=hashes_by_case)
    atomic_write(folder / 'results.json', canonical(result))
    atomic_write(folder / 'report.md', report(protocol, result).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
