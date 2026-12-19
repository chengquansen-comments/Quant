"""Check neighboring RSI exits and restore each historical exit episode in turn."""
import datetime as dt
import hashlib
import json
from pathlib import Path
from statistics import fmean

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm4_left_exit as left
from .jm4_left_exit import ETH, SOL, bollinger, drawdown, hourly, prior


SOURCE = left.ROOT / '20261127T035958_935567Z'
PICK, BASE = 'rsi_attack_cash', 'floor_next_cash'
NEIGHBORS = {'rsi_4_6': (4, 6), PICK: (5, 7), 'rsi_6_8': (6, 8)}


def rsi_readings(daily, minimum_difference):
    readings = left.reversal.features(daily)
    out = {}
    for i in range(left.HIGH_DAYS, len(daily)):
        day, close, *_ = daily[i]
        reference = max(daily[i-30:i-4], key=lambda row: row[1])
        high = max(row[1] for row in daily[i-left.HIGH_DAYS:i])
        ref_rsi = readings[reference[0]].rsi
        mean = fmean(row[1] for row in daily[i-19:i+1])
        qualifies = (close > daily[i-1][1] and close > mean and close >= left.NEAR * high and
                     close > reference[1] and ref_rsi >= left.PRIOR_RSI and
                     ref_rsi - readings[day].rsi >= minimum_difference)
        out[day] = (close, {'rsi': qualifies})
    return out


def changed_episodes(base, variant):
    episodes = []
    previous = None
    for d in sorted(base):
        if base[d] == variant[d]:
            continue
        current = dt.date.fromisoformat(d)
        if previous is None or current - previous != dt.timedelta(days=1):
            episodes.append([])
        episodes[-1].append(d)
        previous = current
    return episodes


def run(folder):
    archive = json.loads((SOURCE / 'results.json').read_bytes())['evidence_sha256']
    for filename in ('protocol.json', 'targets.json', 'exit_events.json'):
        if prior.sha(SOURCE / filename) != archive[filename]:
            raise ValueError(f'Archived evidence differs: {filename}')
    protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    if any(prior.sha(Path(__file__).with_name(n)) != sha for n, sha in protocol['code_sha256'].items()):
        raise ValueError('Archived implementations have changed')
    archived_targets = json.loads((SOURCE / 'targets.json').read_bytes())
    base, pick = archived_targets[BASE], archived_targets[PICK]
    jm4 = archived_targets['jm4']
    if prior.sha(prior.btc.SPOT) != protocol['btc_spot_sha256']:
        raise ValueError('Frozen BTC tape changed')
    tape = list(left.anchors.tape(json.loads(prior.btc.SPOT.read_bytes())))
    cycle = left.anchors.cycle_with_line(tape, left.anchors.levels(tape)[left.sizing.QUANTILE])
    normal = {d for d in base if cycle[d]['target'] == 'normal' and cycle[d]['reason'] != 'floor'}
    four, funding = prior.inputs.load_market()
    market, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('Frozen market evidence has changed')
    daily = {s: list(bollinger.daily_bars(s, bars)) for s, bars in four.items()}
    case = left.specifications()[PICK]
    plans = {'jm4': jm4, BASE: base}
    events = {}
    for name, thresholds in NEIGHBORS.items():
        readings = {s: rsi_readings(daily[s], points) for s, points in zip((ETH, SOL), thresholds, strict=True)}
        plans[name], events[name] = left.build_targets(base, normal, readings, case)
        if name == PICK:
            central = readings
    original_events = json.loads((SOURCE / 'exit_events.json').read_bytes())[PICK]
    if plans[PICK] != pick or events[PICK] != original_events:
        raise ValueError('Independent RSI implementation did not reproduce the central candidate')
    for key, symbol in (('only_eth', ETH), ('only_sol', SOL)):
        plans[key], events[key] = left.build_targets(base, normal, central, case._replace(legs=(symbol,)))
    plans['no_floor'], events['no_floor'] = left.build_targets(jm4, normal, central, case)
    episodes = {}
    for i, days in enumerate(changed_episodes(base, pick), 1):
        name = f'restore_{i:02d}'
        plans[name] = {**pick, **{d: base[d] for d in days}}
        episodes[name] = days
    protocol.update(source_run=SOURCE.name, source_evidence_sha256=archive,
                    robust_cases={'thresholds_eth_sol': NEIGHBORS, 'episodes': episodes},
                    code_sha256={**protocol['code_sha256'], Path(__file__).name: prior.sha(__file__)})
    folder.mkdir(parents=True, exist_ok=False)
    evidence = {}
    for filename, payload in (('protocol.json', protocol), ('targets.json', plans), ('exit_events.json', events)):
        atomic_write(folder / filename, canonical(payload))
        evidence[filename] = prior.sha(folder / filename)
    evaluation = {}
    daily_anchors = hourly.daily_anchors(four)
    for w, dates in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, dates)
        rows = {s: [r for r in bars if start <= r[0] < end] for s, bars in market.items()}
        evaluation[w] = {}
        for cost, slip in protocol['slippage'].items():
            scores = evaluation[w][cost] = {}
            for name, plan in plans.items():
                account, _ = hourly.book.replay(rows, plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                                                maintenance=protocol['maintenance'], drift=protocol['drift'],
                                                drop=protocol['joint_hourly_drop'], **daily_anchors)
                filename = f'{w}_{cost}_{name}.json'
                encoded = canonical(account)
                digest = hashlib.sha256(encoded).hexdigest()
                if name in ('jm4', BASE, PICK) and digest != archive[filename]:
                    raise ValueError(f'Baseline failed to reproduce: {filename}')
                result = scores[name] = hourly.four_hour.risk_metrics(account, start, end)
                if w == 'full' and account['ledger'][-1]['date'] >= protocol['fixed_interval'][1]:
                    result['fixed_interval'] = drawdown.fixed_interval(account['ledger'], *protocol['fixed_interval'])
                atomic_write(folder / filename, encoded)
                evidence[filename] = digest
    costs = ('main', 'stress')
    deltas = {n: {c: evaluation['full'][c][PICK]['metrics']['calmar'] - evaluation['full'][c][n]['metrics']['calmar']
                  for c in costs} for n in episodes}
    largest = {c: max(deltas, key=lambda n: deltas[n][c]) for c in costs}
    final = dict(evaluation=evaluation, episodes=episodes, episode_calmar_contribution=deltas,
                 largest_episode_by_cost=largest, evidence_sha256=evidence)
    atomic_write(folder / 'results.json', canonical(final))
    lines = ['# JM4 左侧 RSI 背离敏感性', '',
             '| 方案 | 全期 Calmar 主／压力 | 全期回撤 主／压力 | 2024 年起 Calmar 主／压力 |',
             '|---|---:|---:|---:|']
    labels = {'jm4': 'JM4', BASE: '保底档清仓', 'rsi_4_6': 'ETH／SOL RSI 差 4／6 点', PICK: '原方案 RSI 差 5／7 点',
              'rsi_6_8': 'ETH／SOL RSI 差 6／8 点', 'only_eth': '仅 ETH 左侧清仓',
              'only_sol': '仅 SOL 左侧清仓', 'no_floor': '仅左侧清仓'}
    for name in plans:
        label = labels[name] if name in labels else f'恢复 {episodes[name][0]} 至 {episodes[name][-1]} 原目标'
        fields = [label]
        for w, k, fmt in (('full', 'calmar', '.3f'), ('full', 'drawdown', '.2%'), ('since2024', 'calmar', '.3f')):
            fields.append('／'.join(format(evaluation[w][c][name]['metrics'][k], fmt) for c in costs))
        lines.append('| ' + ' | '.join(fields) + ' |')
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(left.ROOT / ('robust_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')))
