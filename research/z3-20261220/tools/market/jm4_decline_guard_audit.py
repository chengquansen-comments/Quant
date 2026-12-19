"""Validate the leading relative-weakness guard against a looser neighbor and restored episodes."""
import datetime as dt
import hashlib
import json
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm4_decline_guard_sensitivity as study
from . import jm4_left_exit_robustness as episodes
from .jm4_decline_guard_sensitivity import BASE, BTC, COSTS, ETH, SOL, anchors, bollinger, drawdown, hourly, prior, sizing


SOURCE = study.guard.ROOT / 'sensitivity_20261127T043114_801810Z'
PICK = 'relative_3_5'


def run(folder):
    archive = json.loads((SOURCE / 'results.json').read_bytes())['evidence_sha256']
    for n in ('protocol.json', 'targets.json', *(f'full_{c}_{name}.json' for c in COSTS for name in (BASE, PICK))):
        if prior.sha(SOURCE / n) != archive[n]:
            raise ValueError(f'Archived evidence differs: {n}')
    protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    code = protocol['code_sha256']
    if any(prior.sha(Path(__file__).with_name(n)) != digest for n, digest in code.items()):
        raise ValueError('Archived implementation has changed')
    targets = json.loads((SOURCE / 'targets.json').read_bytes())
    base, pick = (targets[n] for n in (BASE, PICK))
    plans = {BASE: base, PICK: pick}
    restore = {f'restore_{month}': [d for d in base if d.startswith(month)] for month in ('2024-12', '2025-02')}
    spans = episodes.changed_episodes(base, pick)
    contributions = {}
    for c in COSTS:
        nav = {n: {r['date']: r['nav'] for r in json.loads((SOURCE / f'full_{c}_{n}.json').read_bytes())['ledger']}
               for n in (BASE, PICK)}
        ranked = []
        for days in spans:
            first = days[0]
            final = (dt.date.fromisoformat(days[-1]) + dt.timedelta(days=1)).isoformat()
            if first in nav[BASE] and final in nav[BASE]:
                diff = math.log(nav[PICK][final] / nav[PICK][first]) - math.log(nav[BASE][final] / nav[BASE][first])
                ranked.append((diff, days))
        contribution, days = max(ranked)
        restore[f'restore_best_{c}'] = days
        contributions[c] = contribution
    for n, days in restore.items():
        plans[n] = {**pick, **{d: base[d] for d in days}}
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
    caps = {}
    for symbol, threshold in ((ETH, .02), (SOL, .04)):
        allowed = {d for d in normal if base[d][symbol] > .25}
        flags = study.relative_readings(prices, symbol, threshold)
        caps[symbol] = dict.fromkeys(study.guard.trend_limits(flags, allowed, 'relative', 2), .25)
    plans['relative_2_4'] = study.guard.top_exit.apply_caps(base, caps)
    files = (Path(__file__), Path(episodes.__file__))
    protocol.update(audit_source=SOURCE.name, audit_source_evidence_sha256=archive, restored_days=restore,
                    episode_log_return_advantage=contributions, original_protection_episodes=len(spans),
                    additional_thresholds={ETH: .02, SOL: .04},
                    code_sha256={**code, **{f.name: prior.sha(f) for f in files}})
    folder.mkdir(parents=True, exist_ok=False)
    evidence = {}
    for filename, payload in (('protocol.json', protocol), ('targets.json', plans)):
        atomic_write(folder / filename, canonical(payload))
        evidence[filename] = prior.sha(folder / filename)
    evaluation = {}
    anchors_ = hourly.daily_anchors(four)
    for window, dates in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, dates)
        bars = {s: [r for r in rows if start <= r[0] < end] for s, rows in market.items()}
        evaluation[window] = {}
        for cost, slip in protocol['slippage'].items():
            results = evaluation[window][cost] = {}
            for name, plan in plans.items():
                account, _ = hourly.book.replay(bars, plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                                                maintenance=protocol['maintenance'], drift=protocol['drift'],
                                                drop=protocol['joint_hourly_drop'], **anchors_)
                filename = f'{window}_{cost}_{name}.json'
                encoded = canonical(account)
                digest = hashlib.sha256(encoded).hexdigest()
                if name in (BASE, PICK) and digest != archive[filename]:
                    raise ValueError(f'Baseline failed to reproduce: {filename}')
                row = results[name] = hourly.four_hour.risk_metrics(account, start, end)
                if window == 'full' and account['status'] == 'complete':
                    row['left_interval'] = drawdown.fixed_interval(account['ledger'], *protocol['left_interval'])
                atomic_write(folder / filename, encoded)
                evidence[filename] = digest
    atomic_write(folder / 'results.json', canonical(dict(evaluation=evaluation, evidence_sha256=evidence)))
    labels = {BASE: '左侧 RSI 背离清仓', PICK: '相对跌幅 3%／5%', 'relative_2_4': '相对跌幅 2%／4%',
              **{n: f'恢复 {days[0]} 至 {days[-1]} 的原目标' for n, days in restore.items()}}
    lines = ['# JM4 相对弱势首选的事件消融', '',
             '| 方案 | 全期 Calmar 主／压力 | 全期回撤 主／压力 | 2024 年起 Calmar 主／压力 |',
             '|---|---:|---:|---:|']
    for name, label in labels.items():
        fields = [label]
        for w, metric, fmt in (('full', 'calmar', '.3f'), ('full', 'drawdown', '.2%'), ('since2024', 'calmar', '.3f')):
            fields.append('／'.join(format(evaluation[w][c][name]['metrics'][metric], fmt) for c in COSTS))
        lines.append('| ' + ' | '.join(fields) + ' |')
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(study.guard.ROOT / ('audit_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')))
