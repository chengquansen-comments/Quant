"""Replay V7-style single-leg cuts and low reversals on frozen JM6."""
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
from statistics import fmean, median, pstdev
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm6
from .jm6 import COSTS, hourly, jm5, prior, three


ROOT = jm6.ROOT / 'jm6_v7'
BASE, CORE = 'jm6', 'since2022'
SYMBOLS = (jm5.ETH, jm5.SOL)
BULL, LOW = ('normal', 'spot_only'), ('floor', 'deep')
FAMILIES = ('cut', 'fixed', 'rsi')


class Cut(NamedTuple):
    near: float = .92
    volume: float = 1.30
    cap: float = .75
    days: int = 5


class Low(NamedTuple):
    adx: int = 25
    rsi: int = 40
    cap: float = 2.
    days: int = 5
    extension: int | None = None


def specifications(symbol):
    eth = symbol == jm5.ETH
    broad = .88 if eth else .86
    strict, relaxed = Cut(), Cut(near=broad, volume=1.15)
    cuts = {
        'v7': strict, 'near': strict._replace(near=broad), 'volume': strict._replace(volume=1.15),
        'relaxed': relaxed, 'one': relaxed._replace(cap=1.), 'half': relaxed._replace(cap=.5),
        'short': relaxed._replace(days=3),
    }
    fixed = {f'cap{cap:g}': Low(cap=cap) for cap in (1.25, 1.5, 1.75, 2.)}
    rsi = {name: p._replace(days=10, extension=4) for name, p in fixed.items()}
    loose = Low(27 if eth else 28, 43 if eth else 42, 1.75)
    fixed['looser'] = loose
    rsi['looser'] = loose._replace(days=10, extension=4)
    rsi['rsi6'] = Low(cap=1.75, days=10, extension=6)
    return {'cut': cuts, 'fixed': fixed, 'rsi': rsi}


def break_features(daily):
    closes, log_closes, dollar = [], [], []
    out, previous_z = {}, None
    for i, (d, close, _, _, volume) in enumerate(daily):
        log_closes.append(math.log(close))
        if i < 9:
            closes.append(close)
            dollar.append(close * volume)
            continue
        sample = log_closes[-10:]
        sd = pstdev(sample)
        z = (sample[-1] - fmean(sample)) / sd if sd else 0.
        if i >= 20:
            near = close / max(row[2] for row in daily[i-20:i])
            ratio = close * volume / median(dollar[-20:])
            mean = fmean([*closes[-9:], close])
            breakdown = close < min(closes[-5:]) and close < mean and z < -1 and previous_z - z >= .15
            out[d] = near, ratio, breakdown, close > mean and close > closes[-10]
        closes.append(close)
        dollar.append(close * volume)
        previous_z = z
    return out


def cap_breaks(base, states, features, rule):
    cap = rule.cap * prior.WEIGHT
    active, previous = None, False
    result, events = {}, []
    for i, (d, gross) in enumerate(base.items()):
        near, ratio, breaks, rises = features.get(d, (0., 0., False, False))
        signal = near >= rule.near and ratio >= rule.volume and breaks
        if states[d] not in BULL or gross <= cap:
            active = None
        elif active is not None:
            if i - active >= rule.days or rises:
                active = None
        elif signal and not previous:
            active = i
            events.append(d)
        result[d] = min(gross, cap) if active is not None else gross
        previous = signal
    return result, events


def extend_low(base, active, entries, readings, rule):
    result, started, used = base.copy(), None, []
    goal = prior.WEIGHT * rule.cap
    for i, (d, raw) in enumerate(base.items()):
        if d not in active or raw <= 0:
            started = None
            continue
        if d in entries:
            started = i, readings[d].rsi
            used.append(d)
        if started is None:
            continue
        age = i - started[0]
        loses_extension = age >= 5 and rule.extension is not None and readings[d].rsi - started[1] < rule.extension
        if age >= rule.days or loses_extension:
            started = None
            continue
        result[d] = max(raw, goal)
    return result, used


def run(folder):
    official = json.loads(jm6.REGISTRATION.read_bytes())
    for n, h in official['evidence'].items():
        if prior.sha(jm6.ROOT / n) != h:
            raise ValueError(f'Frozen JM6 evidence changed: {n}')
    if any(prior.sha(Path(__file__).with_name(n)) != h for n, h in official['code_sha256'].items()):
        raise ValueError('Frozen JM6 implementation changed')
    source = json.loads((jm6.SOURCE / 'results.json').read_bytes())
    protocol = json.loads((jm6.SOURCE / 'protocol.json').read_bytes())
    base = json.loads((jm6.SOURCE / 'targets.json').read_bytes())[jm6.CASE]
    states = json.loads((jm6.INTEGRATED / 'states.json').read_bytes())['integrated']
    four, funding = prior.inputs.load_market()
    market, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('Frozen ETH and SOL data changed')
    daily = {s: list(jm6.bollinger.daily_bars(s, rows)) for s, rows in four.items()}
    cases = {s: specifications(s) for s in SYMBOLS}
    plans, single, flags = {BASE: base}, {}, {}
    legs = {s: {d: row[s] for d, row in base.items()} for s in SYMBOLS}
    for s in SYMBOLS:
        breaks = break_features(daily[s])
        readings = jm5.left.reversal.features(daily[s])
        cutoff = protocol['windows'][CORE][0][:10]
        if (break_features([row for row in daily[s] if row[0] < cutoff]) != {d: r for d, r in breaks.items() if d < cutoff}
                or jm5.left.reversal.features([row for row in daily[s] if row[0] < cutoff]) !=
                {d: r for d, r in readings.items() if d < cutoff}):
            raise ValueError('A feature uses later data')
        allowed = {d: {'cycle': 'normal' if states[d] in LOW and equity > 0 else 'cash'} for d, equity in legs[s].items()}
        confirmations = {}
        short_name = s.removesuffix('USDT').lower()
        for family, profiles in cases[s].items():
            for n, p in profiles.items():
                case = f'{short_name}_{family}_{n}'
                if family == 'cut':
                    plan, events = cap_breaks(legs[s], states, breaks, p)
                else:
                    key = (p.adx, p.rsi)
                    if key not in confirmations:
                        params = jm5.top_exit.timing.Params(p.adx, p.rsi, 1, p.cap)
                        confirmations[key] = jm5.top_exit.timing.active_dates(allowed, readings, 'low', params)
                    active, chosen = confirmations[key]
                    plan, events = extend_low(legs[s], active, chosen, readings, p)
                single[case] = plan
                flags[case] = events
                plans[case] = {d: {**row, s: plan[d]} for d, row in base.items()}
    protocol.update(jm6_registration_sha256=prior.sha(jm6.REGISTRATION), scoring=CORE,
                    cases={s: {f: {n: p._asdict() for n, p in fields.items()} for f, fields in rules.items()} for s, rules in cases.items()},
                    rank='select the stronger positive minimum core Calmar gain per asset and family; retain controls',
                    benchmark_run=jm6.SOURCE.name, windows_seen=True, code_sha256={
                        **official['code_sha256'], Path(__file__).name: prior.sha(__file__)})
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    replay_args = dict(seed=protocol['seed_usdt'], fee=protocol['fee'], maintenance=protocol['maintenance'],
                       drift=protocol['drift'], drop=protocol['joint_hourly_drop'], **hourly.daily_anchors(four))

    def replay(window, dates, batch, save=False):
        start, stop = map(jm6.bollinger.to_stamp, dates)
        rows = {s: [r for r in bars if start <= r[0] < stop] for s, bars in market.items()}
        result = {}
        for c, slip in protocol['slippage'].items():
            stats = result[c] = {}
            for n, target in batch.items():
                account, _ = hourly.book.replay(rows, target, slip, **replay_args)
                stats[n] = three.shared.account_stats(account, start, stop)
                if save:
                    payload = canonical(account)
                    if n == BASE and payload != (jm6.SOURCE / f'{window}_{c}_{jm6.CASE}.json').read_bytes():
                        raise ValueError(f'Frozen JM6 account differences: {window}/{c}')
                    atomic_write(folder / f'{window}_{c}_{n}.json', payload)
        return result

    core_dates = protocol['windows'][CORE]
    training = replay(CORE, core_dates, plans)

    def gain(book, n):
        return min(three.calmar(book, n, c) - three.calmar(book, BASE, c) for c in COSTS) if (
            all('metrics' in book[c][n] for c in COSTS)) else -math.inf

    picks = {family: {} for family in FAMILIES}
    for s in SYMBOLS:
        short = s.removesuffix('USDT').lower()
        for f in FAMILIES:
            names = [f'{short}_{f}_{n}' for n in cases[s][f]]
            winner = max(names, key=lambda n: gain(training, n))
            picks[f][s] = winner if gain(training, winner) > 1e-10 else None

    def overlay(choice):
        target = {}
        for d, row in base.items():
            target[d] = {}
            for s, selected in choice.items():
                next_target = row[s]
                for n in selected:
                    if n and single[n][d] != row[s]:
                        next_target = single[n][d]
                if not row[s] and next_target > 0:
                    raise ValueError('An overlay would reopen a cleared leg')
                target[d][s] = next_target
        return target

    groups = {
        'v7_cut': {s: [f'{s.removesuffix("USDT").lower()}_cut_v7'] for s in SYMBOLS},
        'v7_fixed': {s: [f'{s.removesuffix("USDT").lower()}_fixed_cap2'] for s in SYMBOLS},
        'v7_rsi': {s: [f'{s.removesuffix("USDT").lower()}_rsi_cap2'] for s in SYMBOLS},
    }
    groups.update({f'tuned_{f}': {s: [picks[f][s]] for s in SYMBOLS} for f in FAMILIES})
    groups.update({f'cut_and_{f}': {s: [picks['cut'][s], picks[f][s]] for s in SYMBOLS} for f in ('fixed', 'rsi')})
    batch = {BASE: base, **{n: overlay(p) for n, p in groups.items()}}
    results = {w: replay(w, dates, batch, True) for w, dates in protocol['windows'].items()}
    tuned = ('tuned_cut', 'tuned_fixed', 'tuned_rsi', 'cut_and_fixed', 'cut_and_rsi')
    best = max((BASE, *tuned), key=lambda n: gain(results[CORE], n))
    episodes, audit = {}, {}
    if batch[best] != base:
        accounts = {n: {c: json.loads((folder / f'{CORE}_{c}_{n}.json').read_bytes()) for c in COSTS} for n in (BASE, best)}
        subset = {d: row for d, row in base.items() if d >= core_dates[0][:10]}
        stages = jm5.strongest_spans(subset, {d: batch[best][d] for d in subset}, accounts[BASE], accounts[best])
        episodes = {f'omit_{i}': block for i, block in enumerate(dict.fromkeys(stages.values()), 1)}
        audit = replay('audit', core_dates, {n: {**batch[best], **{d: base[d] for d in block}}
                                            for n, block in episodes.items()}, True)
    activity = {n: {s: {direction: [d for d, row in plan.items() if d >= core_dates[0][:10] and
                                   cmp(row[s], base[d][s])] for direction, cmp in (
                                       ('down', lambda b, a: b < a), ('up', lambda b, a: b > a))}
                    for s in SYMBOLS} for n, plan in batch.items()}
    atomic_write(folder / 'targets.json', canonical(batch))
    atomic_write(folder / 'events.json', canonical(flags))
    result = dict(best=best, selection=picks, controls=groups, evaluation=results, screening=training,
                  activity_since2022=activity, audit=audit, restored=episodes,
                  evidence_sha256={p.name: prior.sha(p) for p in folder.glob('*.json')})
    atomic_write(folder / 'results.json', canonical(result))
    titles = {BASE: 'JM6', 'v7_cut': 'V7 原式减仓', 'v7_fixed': 'V7 固定 5 日加档', 'v7_rsi': 'V7 RSI 续持',
              'tuned_cut': '分腿调参减仓', 'tuned_fixed': '分腿调参固定 5 日', 'tuned_rsi': '分腿调参 RSI 续持',
              'cut_and_fixed': '减仓＋固定 5 日', 'cut_and_rsi': '减仓＋RSI 续持'}
    lines = ['# JM6 借鉴 V7 的单腿减仓与低位续持', '', f'核心首选 {titles[best]}。全部窗口均为已见历史。', '',
             '| 方案 | 2022 年起 Calmar 主／压力 | 2022 年起回撤 主／压力 | 全期 Calmar 主／压力 | 2025 年起 Calmar 主／压力 |',
             '|---|---:|---:|---:|---:|']
    for n in batch:
        line = [titles[n]]
        for w, k, fmt in ((CORE, 'calmar', '.3f'), (CORE, 'drawdown', '.2%'), ('full', 'calmar', '.3f'),
                          ('since2025', 'calmar', '.3f')):
            rows = [results[w][c][n].get('metrics', {}) for c in COSTS]
            line.append('／'.join(format(row[k], fmt) if k in row else '触线' for row in rows))
        lines.append('| ' + ' | '.join(line) + ' |')
    lines += ['', '## 恢复核心最大贡献段', '']
    for n, ds in episodes.items():
        after = '／'.join(f'{three.calmar(audit, n, c):.3f}' for c in COSTS)
        lines.append(f'- {ds[0]} 至 {ds[-1]} 恢复 JM6 原仓位后，核心 Calmar {after}。')
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
