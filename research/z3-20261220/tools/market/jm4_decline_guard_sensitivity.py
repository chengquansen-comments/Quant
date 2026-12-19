"""Replay cap, signal, and recovery neighbors around JM4 relative-weakness protection."""
import datetime as dt
import hashlib
import json
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm4_decline_guard as guard
from .jm4_decline_guard import BASE, COSTS, BTC, ETH, SOL, anchors, bollinger, drawdown, hourly, prior, sizing


SOURCE = guard.ROOT / '20261127T042844_476599Z'
PICK = 'relative_half'


def specifications():
    return {
        PICK: (.5, .5, .04, .06, 2, '两腿限半倍'),
        'cap025': (.25, .25, .04, .06, 2, '两腿限 0.25 倍'),
        'cap035': (.35, .35, .04, .06, 2, '两腿限 0.35 倍'),
        'cap065': (.65, .65, .04, .06, 2, '两腿限 0.65 倍'),
        'cap075': (.75, .75, .04, .06, 2, '两腿限 0.75 倍'),
        'relative_3_5': (.5, .5, .03, .05, 2, '相对跌幅 3%／5%'),
        'relative_5_7': (.5, .5, .05, .07, 2, '相对跌幅 5%／7%'),
        'recovery3': (.5, .5, .04, .06, 3, '连续 3 天解除'),
        'recovery4': (.5, .5, .04, .06, 4, '连续 4 天解除'),
        'eth_only': (.5, None, .04, .06, 2, '仅 ETH 限半倍'),
        'sol_only': (None, .5, .04, .06, 2, '仅 SOL 限半倍'),
        'eth025': (.25, .5, .04, .06, 2, 'ETH 限 0.25 倍、SOL 半倍'),
        'sol025': (.5, .25, .04, .06, 2, 'ETH 限半倍、SOL 0.25 倍'),
        'eth075': (.75, .5, .04, .06, 2, 'ETH 限 0.75 倍、SOL 半倍'),
        'sol075': (.5, .75, .04, .06, 2, 'ETH 限半倍、SOL 0.75 倍'),
    }


def relative_readings(prices, symbol, threshold):
    btc = prices[BTC]
    own = prices[symbol]
    trend = guard.price_features(own, guard.EMA[symbol])
    other = SOL if symbol == ETH else ETH
    gate = set(guard.price_features(btc, guard.EMA[BTC])) & set(guard.price_features(prices[other], guard.EMA[other]))
    days = list(own)
    length = guard.RELATIVE[symbol][0]
    out = {}
    for i, day in enumerate(days[length:], length):
        then = days[i - length]
        if day in gate and day in trend and then in btc:
            rate = own[day] / own[then] / (btc[day] / btc[then]) - 1
            out[day] = (own[day], {'relative': trend[day][0] and rate <= -threshold})
    return out


def run(folder):
    data = json.loads((SOURCE / 'results.json').read_bytes())
    source_hashes = data['evidence_sha256']
    if any(prior.sha(SOURCE / n) != source_hashes[n] for n in ('protocol.json', 'targets.json')):
        raise ValueError('Archived input differs')
    protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    code = protocol['code_sha256']
    if any(prior.sha(Path(__file__).with_name(n)) != digest for n, digest in code.items()):
        raise ValueError('Archived implementation has changed')
    frozen = json.loads((SOURCE / 'targets.json').read_bytes())
    base = frozen[BASE]
    if prior.sha(prior.btc.SPOT) != protocol['btc_spot_sha256']:
        raise ValueError('Frozen BTC tape changed')
    tape = list(anchors.tape(json.loads(prior.btc.SPOT.read_bytes())))
    cycle = anchors.cycle_with_line(tape, anchors.levels(tape)[sizing.QUANTILE])
    normal = {d for d in base if cycle[d]['target'] == 'normal' and cycle[d]['reason'] != 'floor'}
    four, funding = prior.inputs.load_market()
    market, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('Frozen market evidence has changed')
    prices = {s: {d: close for d, close, *_ in bollinger.daily_bars(s, bars)} for s, bars in four.items()}
    prices[BTC] = {day.isoformat(): close for day, _, close, *_ in tape}
    plans, names = {BASE: base}, {BASE: guard.BASES[BASE]}
    for name, (eth_cap, sol_cap, eth_cut, sol_cut, clear, label) in specifications().items():
        caps = {ETH: {}, SOL: {}}
        for symbol, cap, level in ((ETH, eth_cap, eth_cut), (SOL, sol_cap, sol_cut)):
            if cap is None:
                continue
            weights = cap * prior.WEIGHT
            allowed = {d for d in normal if base[d][symbol] > weights}
            limited = guard.trend_limits(relative_readings(prices, symbol, level), allowed, 'relative', clear)
            caps[symbol] = dict.fromkeys(limited, weights)
        plans[name] = guard.top_exit.apply_caps(base, caps)
        names[name] = label
    if plans[PICK] != frozen[PICK] or plans['sol_only'] != frozen['relative_sol_half']:
        raise ValueError('Independent construction did not reproduce the original caps')
    for month in ('2024-12', '2025-02'):
        key = f'restore_{month}'
        plans[key] = {d: base[d] if d.startswith(month) else row for d, row in plans[PICK].items()}
        names[key] = f'恢复 {month} 的原目标'
    protocol.update(refinement_source=SOURCE.name, refinement_parameters=specifications(),
                    restore_months=['2024-12', '2025-02'], source_evidence_sha256=source_hashes,
                    code_sha256={**code, Path(__file__).name: prior.sha(__file__)})
    folder.mkdir(parents=True, exist_ok=False)
    evidence = {}
    for filename, payload in (('protocol.json', protocol), ('targets.json', plans)):
        atomic_write(folder / filename, canonical(payload))
        evidence[filename] = prior.sha(folder / filename)
    daily = hourly.daily_anchors(four)
    evaluation, training = {}, {c: {} for c in COSTS}
    cutoff = protocol['training_end']
    for w, dates in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, dates)
        bars = {s: [row for row in rows if start <= row[0] < end] for s, rows in market.items()}
        evaluation[w] = {}
        for c, slip in protocol['slippage'].items():
            stats = evaluation[w][c] = {}
            for name, plan in plans.items():
                account, _ = hourly.book.replay(bars, plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                                                maintenance=protocol['maintenance'], drift=protocol['drift'],
                                                drop=protocol['joint_hourly_drop'], **daily)
                encoded = canonical(account)
                digest = hashlib.sha256(encoded).hexdigest()
                filename = f'{w}_{c}_{name}.json'
                if name in (BASE, PICK, 'sol_only'):
                    old = 'relative_sol_half' if name == 'sol_only' else name
                    if digest != source_hashes[f'{w}_{c}_{old}.json']:
                        raise ValueError(f'Baseline failed to reproduce: {filename}')
                ledger = account['ledger']
                row = stats[name] = hourly.four_hour.risk_metrics(account, start, end)
                if w == 'full' and account['status'] == 'complete':
                    first = prior.btc.date_at(start + prior.book.DAY)
                    training[c][name] = prior.measure(ledger, first, cutoff)
                    row['left_interval'] = drawdown.fixed_interval(ledger, *protocol['left_interval'])
                atomic_write(folder / filename, encoded)
                evidence[filename] = digest
    final = dict(evaluation=evaluation, training=training, evidence_sha256=evidence)
    atomic_write(folder / 'results.json', canonical(final))
    lines = ['# JM4 相对弱势保护敏感性', '',
             '| 方案 | 全期 Calmar 主／压力 | 全期回撤 主／压力 | 2024 年起 Calmar 主／压力 | 2024 年前 Calmar 主／压力 |',
             '|---|---:|---:|---:|---:|']
    for name, label in names.items():
        fields = [label]
        for w, metric, fmt in (('full', 'calmar', '.3f'), ('full', 'drawdown', '.2%'), ('since2024', 'calmar', '.3f')):
            fields.append('／'.join(format(evaluation[w][c][name]['metrics'][metric], fmt) for c in COSTS))
        fields.append('／'.join(f'{training[c][name]["calmar"]:.3f}' for c in COSTS))
        lines.append('| ' + ' | '.join(fields) + ' |')
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(guard.ROOT / ('sensitivity_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')))
