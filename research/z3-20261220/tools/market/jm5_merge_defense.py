"""Replay JM5 with one shared allocation rule for its defensive and floor periods."""
import datetime as dt
import hashlib
import itertools
import json
from functools import partial
from pathlib import Path
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm5
from .jm5 import ETH, SOL, BTC, anchors, bollinger, hourly, prior, sizing


ROOT = jm5.ROOT / 'jm5_merge_defense'
COSTS = ('main', 'stress')
SYMBOLS = (ETH, SOL)
FLOOR, DEFENSE = 'floor', 'spot_only'
MERGED = (FLOOR, DEFENSE)
BASE, DIRECT = 'jm5', 'original_original'
TITLES = {BASE: '原 JM5', DIRECT: '合并档原参数', 'z_only': '仅扩展 Z 分数',
          'reversal_only': '仅扩展上轨反转'}


class Leg(NamedTuple):
    days: int = 40
    slope: float = .30
    maximum: float = 1.5
    adx: int = 30
    rsi: int = 55
    reversal_cap: float = 0.


ORIGINAL = Leg()
GRIDS = {
    ETH: {'original': ORIGINAL, 'fast': Leg(days=26), 'slow': Leg(days=55),
          'light': Leg(slope=.20, maximum=1.25), 'steep': Leg(slope=.40),
          'half_exit': Leg(reversal_cap=.5), 'strict_exit': Leg(adx=28, rsi=58)},
    SOL: {'original': ORIGINAL, 'fast': Leg(days=24, slope=.28), 'slow': Leg(days=65, slope=.26),
          'light': Leg(slope=.16, maximum=1.25), 'steep': Leg(slope=.42),
          'half_exit': Leg(reversal_cap=.5), 'strict_exit': Leg(adx=28, rsi=60)},
}


def allocate(base, states, profile, relative_z, reversal, *, z_reasons=MERGED, reversal_reasons=MERGED):
    rule = jm5.jm4.zscore.Rule('relative', profile.days, 1, profile.slope, False)
    targets = {d: prior.WEIGHT * min(profile.maximum, jm5.jm4.zscore.gear(relative_z.get(d, 0.), None, rule))
               if states[d] in z_reasons else v for d, v in base.items()}
    decisions = {d: {'cycle': 'normal' if states[d] in reversal_reasons and targets[d] > 0 else 'cash'}
                 for d in targets}
    params = jm5.top_exit.timing.Params(profile.adx, profile.rsi, 1, profile.reversal_cap)
    active, entries = jm5.top_exit.timing.active_dates(decisions, reversal, 'high', params)
    for d in active:
        targets[d] = min(targets[d], prior.WEIGHT * profile.reversal_cap)
    return targets, entries


def join(eth, sol):
    return {d: {ETH: eth[d], SOL: sol[d]} for d in eth}


def produce(base, states, daily, btc):
    relative = {s: {d: close / btc[d] for d, close, *_ in rows} for s, rows in daily.items()}
    splits, checks = {}, {}
    controls = {n: {} for n in ('old_floor', 'z_only', 'reversal_only')}
    for s in SYMBOLS:
        old = {d: row[s] for d, row in base.items()}
        reversal = jm5.left.reversal.features(daily[s])
        indicators = {n: jm5.jm4.zscore.zscores(relative[s], n) for n in {p.days for p in GRIDS[s].values()}}
        model = partial(allocate, old, states, reversal=reversal)
        splits[s], checks[s] = {}, {}
        for n, p in GRIDS[s].items():
            splits[s][n], checks[s][n] = model(p, indicators[p.days])
        for n, z, r in (('old_floor', (FLOOR,), (FLOOR,)), ('z_only', MERGED, (FLOOR,)),
                        ('reversal_only', (FLOOR,), MERGED)):
            controls[n][s], _ = model(ORIGINAL, indicators[ORIGINAL.days], z_reasons=z, reversal_reasons=r)
    if join(controls['old_floor'][ETH], controls['old_floor'][SOL]) != base:
        raise ValueError('Original floor allocation does not reproduce JM5')
    pairs = {f'{a}_{b}': (a, b) for a, b in itertools.product(GRIDS[ETH], GRIDS[SOL])}
    variants = {n: join(splits[ETH][a], splits[SOL][b]) for n, (a, b) in pairs.items()}
    variants.update({n: join(controls[n][ETH], controls[n][SOL]) for n in ('z_only', 'reversal_only')})
    variants[BASE] = base
    params = {n: {ETH: GRIDS[ETH][a]._asdict(), SOL: GRIDS[SOL][b]._asdict()} for n, (a, b) in pairs.items()}
    return variants, pairs, params, checks


def account_stats(account, start, end):
    stats = hourly.four_hour.risk_metrics(account, start, end)
    if 'metrics' in stats:
        _, day = min((b['nav'] / a['nav'] - 1, b['date']) for a, b in zip(account['ledger'], account['ledger'][1:]))
        stats['metrics']['worst_daily_date'] = day
    return stats


def report(protocol, result):
    selected = result['selected']
    lines = ['# JM5 牛市防守档与保底档合并', '',
             f'训练首选为 {selected}。原 JM5 作为对照。全期与 2024 年起均为已见历史。', '',
             '| 方案 | 全期 Calmar 主／压力 | 全期回撤 主／压力 | 全期年化 主／压力 | 全期夏普 主／压力 | 2024 年起 Calmar 主／压力 |',
             '|---|---:|---:|---:|---:|---:|']
    data = result['evaluation']
    for n in result['finalists']:
        row = [TITLES.get(n, n)]
        for w, metric, fmt in (('full', 'calmar', '.3f'), ('full', 'drawdown', '.2%'), ('full', 'cagr', '.2%'),
                               ('full', 'sharpe', '.3f'), ('since2024', 'calmar', '.3f')):
            measured = [data[w][c][n].get('metrics', {}) for c in COSTS]
            row.append('／'.join(format(m[metric], fmt) if metric in m else '触线' for m in measured))
        lines.append('| ' + ' | '.join(row) + ' |')
    params = protocol['parameters'][selected]
    lines += ['', '## 训练首选参数', '', '| 参数 | ETH | SOL |', '|---|---:|---:|']
    lines.extend(f'| {k} | {v} | {params[SOL][k]} |' for k, v in params[ETH].items())
    return '\n'.join(lines) + '\n'


def run(folder):
    parent = json.loads(jm5.REGISTRATION.read_bytes())
    for name, checksum in parent['evidence'].items():
        if prior.sha(jm5.ROOT / name) != checksum:
            raise ValueError(f'JM5 evidence changed: {name}')
    old_code = parent['code_sha256']
    if any(prior.sha(Path(__file__).with_name(n)) != digest for n, digest in old_code.items()):
        raise ValueError('Original JM5 implementation changed')
    source = json.loads((jm5.SOURCE / 'protocol.json').read_bytes())
    if prior.sha(prior.btc.SPOT) != source['btc_spot_sha256']:
        raise ValueError('BTC tape changed')
    tape = list(anchors.tape(json.loads(prior.btc.SPOT.read_bytes())))
    cycle = anchors.cycle_with_line(tape, anchors.levels(tape)[sizing.QUANTILE])
    btc = {d.isoformat(): c for d, _, c, *_ in tape}
    four, funding = prior.inputs.load_market()
    market, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != source['hourly_input_sha256'] or funding != source['funding_input_sha256']:
        raise ValueError('Original hourly or funding data changed')
    daily = {s: list(bollinger.daily_bars(s, rows)) for s, rows in four.items()}
    base = json.loads((jm5.SOURCE / 'targets.json').read_bytes())[jm5.CASE]
    states = {d: cycle[d]['reason'] for d in base}
    plans, pairs, parameters, events = produce(base, states, daily, btc)
    cutoff = source['windows']['since2024'][0]
    before = cutoff[:10]
    prefixed, *_ = produce({d: row for d,row in base.items() if d < before}, states,
                           {s: [r for r in bars if r[0] < before] for s, bars in daily.items()},
                           {d: close for d,close in btc.items() if d < before})
    if prefixed != {n: {d: row for d, row in plan.items() if d < before} for n, plan in plans.items()}:
        raise ValueError('An earlier target changes after adding future bars')
    if any(row != base[d] for plan in plans.values() for d,row in plan.items() if states[d] not in MERGED):
        raise ValueError('A candidate modified an unrelated BTC regime')
    protocol = {k: source[k] for k in ('windows','seed_usdt','fee','slippage','maintenance','drift','joint_hourly_drop',
                                       'btc_spot_sha256','hourly_input_sha256','funding_input_sha256')}
    protocol.update(baseline_registration_sha256=prior.sha(jm5.REGISTRATION), parameters=parameters,
                    merged_states=MERGED, controls=TITLES, weight_each=prior.WEIGHT,
                    training_window=[source['windows']['full'][0],cutoff],
                    score='maximize minimum dual-cost training Calmar gain against JM5',
                    historical_calmar_gate=jm5.left.SCORE_GATE, historical_windows_seen=True,
                    code_sha256={**old_code,Path(__file__).name: prior.sha(__file__)})
    folder.mkdir(parents=True,exist_ok=False)
    for name, payload in (('protocol.json',protocol),('target_grid.json',plans),('reversal_events.json',events)):
        atomic_write(folder/name, canonical(payload))
    kwargs = dict(seed=protocol['seed_usdt'],fee=protocol['fee'],maintenance=protocol['maintenance'],
                  drift=protocol['drift'],drop=protocol['joint_hourly_drop'],**hourly.daily_anchors(four))

    def replay(dates, names, window=None):
        start, end = map(bollinger.to_stamp, dates)
        rows = {s:[r for r in bars if start<=r[0]<end] for s,bars in market.items()}
        result = {}
        for c, slip in protocol['slippage'].items():
            result[c] = {}
            for n in names:
                account, diagnostics = hourly.book.replay(rows,plans[n],slip,**kwargs)
                stats = result[c][n] = account_stats(account,start,end)
                stats['hourly_guard_count'] = len(diagnostics['alerts'])
                if window:
                    encoded = canonical(account)
                    if n==BASE and encoded != (jm5.SOURCE/f'{window}_{c}_{jm5.CASE}.json').read_bytes():
                        raise ValueError(f'JM5 archive did not reproduce in {window}/{c}')
                    atomic_write(folder/f'{window}_{c}_{n}.json',encoded)
        return result

    training = replay(protocol['training_window'],plans)
    scores = {n:min(training[c][n]['metrics']['calmar'] - training[c][BASE]['metrics']['calmar'] for c in COSTS)
              for n in pairs if all('metrics' in training[c][n] for c in COSTS)}
    ranking = sorted(scores,key=lambda n:(-scores[n],n))
    selected = ranking[0]
    eth_only = next(n for n in ranking if pairs[n][1]=='original')
    sol_only = next(n for n in ranking if pairs[n][0]=='original')
    finalists = list(dict.fromkeys([BASE,DIRECT,'z_only','reversal_only',selected,eth_only,sol_only,*ranking[:5]]))
    atomic_write(folder/'selection.json',canonical(dict(selected=selected,scores=scores,ranking=ranking)))
    evaluation = {w:replay(dates,finalists,w) for w,dates in protocol['windows'].items()}
    coverage = {state:sum(v==state for v in states.values()) for state in MERGED}
    changes = {n:{state:sum(states[d]==state and row!=base[d] for d,row in plans[n].items()) for state in MERGED}
               for n in finalists}
    selection = dict(id='jm5-merged-defense',status='RESEARCH_CANDIDATE',profile=selected,
                     source_run=folder.name,parameters=parameters[selected],holdout='pending',
                     parameter_sha256=hashlib.sha256(canonical(parameters[selected])).hexdigest())
    atomic_write(folder/'candidate.json',canonical(selection))
    final = dict(selected=selected,finalists=finalists,training=training,evaluation=evaluation,
                 coverage=coverage,changed_days=changes,evidence_sha256={p.name:prior.sha(p) for p in folder.glob('*.json')})
    atomic_write(folder/'results.json',canonical(final))
    atomic_write(folder/'report.md',report(protocol,final).encode('utf-8'))
    print(folder)


if __name__=='__main__':
    run(ROOT/dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
