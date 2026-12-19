"""Test Bollinger reversals only while JM4's quantile floor is active."""
import datetime as dt
import json
from pathlib import Path
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import eth_sol_bollinger as bollinger
from . import eth_sol_cycle_roll as prior
from . import eth_sol_hourly_guard as hourly
from . import eth_sol_bollinger_reversal as reversal
from . import eth_sol_bollinger_reversal_tune as timing
from . import jm2
from . import jm4
from . import jm3_floor_anchors as anchors
from . import jm3_quantile_floor_sizing as sizing


ROOT = prior.ROOT.parent / 'jm4_floor_reversal'
BASELINES = {'jm3': 'jm3', 'fixed_one': 'q25', 'jm4': jm4.CASE}
NAMES = {'jm3': 'JM3 原版', 'fixed_one': '分位保底固定一倍', 'jm4': 'JM4 原版',
         'strict_both': '严格门槛，双侧反转叠加', 'relaxed_both': '宽松门槛，双侧反转叠加',
         'wide_both': '更宽门槛，双侧反转叠加', 'relaxed_low': '仅低位确认后加仓',
         'relaxed_high': '仅高位确认后减至半倍', 'relaxed_high_light': '仅高位确认后减至 0.75 倍',
         'relaxed_attack_two': '双侧反转，低位上限二倍',
         'cash_low': '固定现金等待低位反转', 'half_low': '固定半倍底仓加低位反转',
         'btc_both': 'BTC 共同反转信号叠加',
         'wide_low': '更宽门槛，仅低位加仓', 'wide_high': '更宽门槛，仅高位减仓',
         'adx_28': '双侧反转，ADX 门槛 28', 'adx_32': '双侧反转，ADX 门槛 32'}


class Case(NamedTuple):
    adx: int = 25
    low_rsi: int = 40
    high_rsi: int = 60
    low_gear: float | None = 1.5
    high_gear: float | None = .5
    floor_base: float | None = None
    btc_source: bool = False


CASES = {
    'strict_both': Case(20, 35, 65), 'relaxed_both': Case(), 'wide_both': Case(30, 45, 55),
    'relaxed_low': Case(high_gear=None), 'relaxed_high': Case(low_gear=None),
    'relaxed_high_light': Case(low_gear=None, high_gear=.75), 'relaxed_attack_two': Case(low_gear=2.),
    'cash_low': Case(high_gear=None, floor_base=0.), 'half_low': Case(high_gear=None, floor_base=.5),
    'btc_both': Case(btc_source=True), 'wide_low': Case(30, 45, 55, high_gear=None),
    'wide_high': Case(30, 45, 55, low_gear=None),
    'adx_28': Case(28, 45, 55), 'adx_32': Case(32, 45, 55),
}


def side_rules(case, decisions, readings, side):
    gear = case.low_gear if side == 'low' else case.high_gear
    if gear is None:
        return {s: {} for s in prior.SYMBOLS}, {}
    rsi = case.low_rsi if side == 'low' else case.high_rsi
    params = timing.Params(case.adx, rsi, 1, gear)
    if case.btc_source:
        days, entries = timing.active_dates(decisions, readings['BTCUSDT'], side, params)
        targets = {s: dict.fromkeys(days, prior.WEIGHT * gear) for s in prior.SYMBOLS}
        return targets, {'BTCUSDT': entries}
    return timing.generate(decisions, {s: readings[s] for s in prior.SYMBOLS}, side, params)


def target_plan(base, floor_days, low, high, fallback):
    plan = {}
    for day, weights in base.items():
        if day not in floor_days:
            plan[day] = weights
            continue
        weights = weights if fallback is None else dict.fromkeys(prior.SYMBOLS, prior.WEIGHT * fallback)
        row = {}
        for s, target in weights.items():
            if day in low[s]:
                target = max(target, low[s][day])
            if day in high[s]:
                target = min(target, high[s][day])
            row[s] = target
        plan[day] = row
    return plan


def report(protocol, data):
    lines = ['# JM4 保底档反转回测', '',
             '在既有分位保底状态内，用已完成日线触轨、RSI 与 ADX 判定反转，下一日向中轨回移时确认。'
             '覆盖版仅在对应方向加或减一条腿。纯反转从现金或半倍开始。', '',
             '首轮后补测同一宽门槛的高低侧消融及 ADX 28、32 邻档。补测使用同一已见历史。', '',
             '训练截至 2024 年初，按两成本相对 JM4 的最小 Calmar 增量排序。'
             '2024 年起独立起算，属于已见历史。', '',
             '| 方案 | 训练最小 ΔCalmar | 全期 Calmar 主／压力 | 2024 年起 Calmar 主／压力 |',
             '|---|---:|---:|---:|']
    evaluation, gains = data['evaluation'], data['training_min_deltas']
    order = [*BASELINES, *data['training_rank']]
    order.extend(n for n in CASES if n not in data['training_rank'])
    for name in order:
        row = [NAMES[name], f'{gains[name]:+.3f}' if name in gains else '—']
        for w in evaluation:
            pair = [evaluation[w][c][name].get('metrics') for c in ('main', 'stress')]
            row.append('／'.join(f'{p["calmar"]:.3f}' if p else '触线' for p in pair))
        lines.append('| ' + ' | '.join(row) + ' |')
    for label, costs in evaluation.items():
        left, right = protocol['windows'][label]
        lines.extend(['', f'## {left} 至 {right} UTC', '',
                      '| 方案 | 每边滑点 | 年化 | 最大回撤 | 夏普率 | 保底日均名义 | 低位／高位确认次数 |',
                      '|---|---:|---:|---:|---:|---:|---:|'])
        for cost, cases in costs.items():
            for name in order:
                r = cases[name]
                m = r.get('metrics')
                values = [f'{m["cagr"]:.2%}', f'{m["drawdown"]:.2%}', f'{m["sharpe"]:.3f}'] if m else [
                    f'触线中止（{prior.utc_time(r["margin_event"]["timestamp"])}）', '—', '—']
                fields = [NAMES[name], f'{protocol["slippage"][cost]:.2%}', *values,
                          f'{r["average_floor_gross"]:.3f}', f'{r["low_entries"]}／{r["high_entries"]}']
                lines.append('| ' + ' | '.join(fields) + ' |')
    return '\n'.join(lines) + '\n'


def run(folder):
    frozen = jm4.verify_replay()
    if canonical(frozen) != jm4.REGISTRATION.read_bytes():
        raise ValueError('JM4 registration differs from its source')
    source = json.loads((jm4.SOURCE / 'protocol.json').read_bytes())
    saved = json.loads((jm4.SOURCE / 'target_weights.json').read_bytes())
    code = source['code_sha256']
    if any(prior.sha(Path(__file__).with_name(name)) != digest for name, digest in code.items()):
        raise ValueError('Frozen strategy code changed')
    if prior.sha(prior.btc.SPOT) != source['btc_spot_sha256']:
        raise ValueError('Frozen BTC input changed')
    spot = json.loads(prior.btc.SPOT.read_bytes())
    tape = list(anchors.tape(spot))
    state = anchors.cycle_with_line(tape, anchors.levels(tape)[sizing.QUANTILE])
    base = saved[jm4.CASE]
    floor_days = {d for d in base if state[d]['reason'] == 'floor'}
    decisions = {d: {'cycle': 'normal' if d in floor_days else 'cash'} for d in base}
    four, funding = prior.inputs.load_market()
    market, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != source['hourly_input_sha256'] or funding != source['funding_input_sha256']:
        raise ValueError('Frozen market evidence changed')
    readings = {s: reversal.features(list(bollinger.daily_bars(s, rows))) for s, rows in four.items()}
    readings['BTCUSDT'] = reversal.features(
        [(row[0].isoformat(), row[2], float(raw[2]), row[3], row[4])
         for row, raw in zip(tape, spot['klines'], strict=True)])
    plans = {name: saved[baseline] for name, baseline in BASELINES.items()}
    events = {}
    for name, case in CASES.items():
        low, lows = side_rules(case, decisions, readings, 'low')
        high, highs = side_rules(case, decisions, readings, 'high')
        plans[name] = target_plan(base, floor_days, low, high, case.floor_base)
        events[name] = {'low': lows, 'high': highs}
    cutoff = source['windows']['since2024'][0][:10]
    protocol = {k: source[k] for k in ('windows', 'seed_usdt', 'fee', 'slippage', 'maintenance', 'drift',
                                        'btc_spot_sha256', 'hourly_input_sha256', 'funding_input_sha256')}
    protocol.update(jm4_registration_sha256=prior.sha(jm4.REGISTRATION),
                    source_hashes={name: prior.sha(jm4.SOURCE / name)
                                   for name in ('protocol.json', 'target_weights.json', 'results.json')},
                    code_sha256={**code, Path(__file__).name: prior.sha(__file__),
                                 **{Path(m.__file__).name: prior.sha(m.__file__) for m in (reversal, timing)}},
                    cases={n: c._asdict() for n, c in CASES.items()}, names=NAMES, training_end=cutoff,
                    band_days=20, band_stddevs=2., adx_rsi_days=14, confirmation_days=1, floor_days=len(floor_days))
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    atomic_write(folder / 'targets.json', canonical(plans))
    atomic_write(folder / 'reversal_events.json', canonical(events))
    daily_anchors = hourly.daily_anchors(four)
    results, training = {}, {c: {} for c in protocol['slippage']}
    for w, (left, right) in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, (left, right))
        rows = {s: [r for r in bars if start <= r[0] < end] for s, bars in market.items()}
        results[w] = {}
        for c, slip in protocol['slippage'].items():
            outcomes = results[w][c] = {}
            for name, plan in plans.items():
                account, _ = hourly.book.replay(
                    rows, plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                    maintenance=protocol['maintenance'], drift=protocol['drift'],
                    drop=jm2.PARAMETERS['joint_minimum_hourly_drop'], **daily_anchors)
                data = canonical(account)
                if name in BASELINES and data != (jm4.SOURCE / f'{w}_{c}_{BASELINES[name]}.json').read_bytes():
                    raise ValueError(f'Baseline differs: {w}/{c}/{name}')
                ledger = account['ledger']
                stats = hourly.four_hour.risk_metrics(account, start, end)
                stats.update(sizing.floor_stats(ledger, plan, floor_days, left[:10], right[:10]))
                for side in ('low', 'high'):
                    stats[f'{side}_entries'] = sum(left[:10] <= d < right[:10]
                                                   for days in events.get(name, {}).get(side, {}).values() for d in days)
                outcomes[name] = stats
                if w == 'full':
                    first = prior.btc.date_at(start + prior.book.DAY)
                    training[c][name] = prior.measure(ledger, first, cutoff) if ledger[-1]['date'] >= cutoff else None
                atomic_write(folder / f'{w}_{c}_{name}.json', data)
    gains = {n: min(training[c][n]['calmar'] - training[c]['jm4']['calmar'] for c in training)
             for n in CASES if all(training[c][n] is not None for c in training)}
    result = dict(evaluation=results, training=training, training_min_deltas=gains,
                  training_rank=sorted(gains, key=lambda name: (-gains[name], name)))
    atomic_write(folder / 'results.json', canonical(result))
    atomic_write(folder / 'report.md', report(protocol, result).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
