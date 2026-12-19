"""Replay single-leg risk reductions and weak standby sizing on frozen JM2."""
import datetime as dt
import json
from pathlib import Path
from statistics import fmean
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import eth_sol_bollinger as bollinger
from . import eth_sol_hourly_guard as hourly
from . import jm1
from . import jm2


prior = hourly.prior
ROOT = prior.ROOT.parent / 'jm2_drawdown'
ETH, SOL = hourly.book.SYMBOLS
WEIGHT = .5
ATTACK, STANDBY = 3. * WEIGHT, 1.4 * WEIGHT
RETREAT, WEAK_STANDBY = 2. * WEIGHT, 1. * WEIGHT
ATR_WINDOW, ATR_MULTIPLE = 14, 2.
TREND_WINDOW, CONFIRM_DAYS = 50, 2


class Case(NamedTuple):
    title: str
    retreat_symbols: tuple[str, ...] = ()
    weak_standby: bool = False
    atr_multiple: float = ATR_MULTIPLE
    entry_cap: bool = False


CASES = {
    'jm2': Case('JM2 原版'),
    'eth_retreat': Case('仅 ETH 单腿提前退档', (ETH,)),
    'sol_retreat': Case('仅 SOL 单腿提前退档', (SOL,)),
    'both_retreat': Case('两币各自单腿提前退档', (ETH, SOL)),
    'weak_standby': Case('弱势待机降档', weak_standby=True),
    'sol_and_weak': Case('SOL 单腿提前退档＋弱势待机', (SOL,), True),
    'combined': Case('两币单腿提前退档＋弱势待机', (ETH, SOL), True),
    'sol_1atr': Case('SOL 单腿回落 1 倍 ATR 退档', (SOL,), atr_multiple=1.),
    'sol_1p5atr': Case('SOL 单腿回落 1.5 倍 ATR 退档', (SOL,), atr_multiple=1.5),
    'sol_entry_cap': Case('SOL 单腿进场即限 2 倍', (SOL,), entry_cap=True),
}


class Signal(NamedTuple):
    close: float
    atr: float | None
    weak: bool
    breakout: bool


def daily_features(bars):
    boll = bollinger.features(bars, jm1.PARAMETERS['bollinger_days'])
    threshold = jm1.PARAMETERS['entry_stddevs']
    closes, ranges = [], []
    previous_z = None
    atr = None
    above = below = 0
    weak = False
    signals = {}
    for day, close, high, low, _ in bars:
        if closes:
            last = closes[-1]
            ranges.append(max(high - low, abs(high - last), abs(low - last)))
            if atr is not None:
                atr += (ranges[-1] - atr) / ATR_WINDOW
            elif len(ranges) == ATR_WINDOW:
                atr = fmean(ranges)
        closes.append(close)
        if len(closes) >= TREND_WINDOW:
            trend = fmean(closes[-TREND_WINDOW:])
            above = above + 1 if close > trend else 0
            below = below + 1 if close < trend else 0
            if below == CONFIRM_DAYS:
                weak = True
            elif above == CONFIRM_DAYS:
                weak = False
        z, _, confirmed, _ = boll.get(day, (0., 0., False, False))
        breakout = confirmed and z > threshold and (previous_z is None or previous_z <= threshold)
        signals[day] = Signal(close, atr, weak, breakout)
        previous_z = z
    return signals


def target_plan(source, features, retreat_symbols, weak_standby, atr_multiple=ATR_MULTIPLE, entry_cap=False):
    peaks = dict.fromkeys((ETH, SOL))
    reduced = dict.fromkeys((ETH, SOL), False)
    plan = {}
    for day, raw in source.items():
        modified = raw.copy()
        is_single_attack = sorted(raw.values()) == [STANDBY, ATTACK]
        for s, target in raw.items():
            info = features[s][day]
            if target == ATTACK:
                if peaks[s] is None or info.breakout:
                    peaks[s] = info.close
                    reduced[s] = False
                else:
                    peaks[s] = max(peaks[s], info.close)
                    if (is_single_attack and s in retreat_symbols and info.atr is not None
                            and (peaks[s] - info.close) / info.close > atr_multiple * info.atr / info.close):
                        reduced[s] = True
                if is_single_attack and (reduced[s] or (entry_cap and s in retreat_symbols)):
                    modified[s] = RETREAT
            else:
                peaks[s], reduced[s] = None, False
                if target == STANDBY and weak_standby and info.weak:
                    modified[s] = WEAK_STANDBY
        plan[day] = modified
    return plan


def fixed_interval(ledger, left, right):
    values = [r['nav'] for r in ledger if left <= r['date'] <= right]
    peak, max_dd = values[0], 0.
    for value in values:
        peak = max(peak, value)
        max_dd = max(max_dd, 1 - value / peak)
    return dict(return_in_interval=values[-1] / values[0] - 1, drawdown=max_dd)


def changed_days(base, plan, left, right):
    counts = {s: dict(retreat=0, weak_standby=0) for s in (ETH, SOL)}
    for day, row in plan.items():
        if not left <= day < right:
            continue
        for s, target in row.items():
            if target < base[day][s]:
                kind = 'retreat' if base[day][s] == ATTACK else 'weak_standby'
                counts[s][kind] += 1
    return counts


def report(protocol, results):
    lines = ['# JM2 单腿提前退档与弱势待机降档回测', '',
             '单腿进攻从本币最高收盘回落超过两倍日 ATR 时减至 2 倍，下一个确认突破后恢复。'
             '弱势待机在连续两个收盘低于 50 日均线时降至 1 倍，连续两个收盘站回后恢复。'
             '以冻结的 JM2 为对照，使用相同小时保护、价格、费用和资金费。', '',
             '首轮 2 倍 ATR 的 SOL 规则在 2024 年后无仓位变化。补测 1 倍与 1.5 倍 ATR，'
             '以及 SOL 单腿进场即限 2 倍。补测结果属于同一历史行情的诊断。', '',
             '全期和 2024 年起窗口独立起算。夏普率用日收盘净值、零基准收益年化。', '']
    for window, costs in results.items():
        left, right = protocol['windows'][window]
        lines.extend([f'## {left} 至 {right} UTC', '',
                      '| 方案 | 每边滑点 | 年化收益 | 最大回撤 | Calmar | 夏普率 | 年化波动率 | 年化保留率 |',
                      '|---|---:|---:|---:|---:|---:|---:|---:|'])
        for cost, cases in costs.items():
            base = cases['jm2']['metrics']['cagr']
            for name, row in cases.items():
                m = row.get('metrics')
                if m:
                    values = [f'{m["cagr"]:.2%}', f'{m["drawdown"]:.2%}', f'{m["calmar"]:.3f}',
                              f'{m["sharpe"]:.3f}', f'{m["volatility"]:.2%}', f'{m["cagr"] / base:.2%}']
                else:
                    time = prior.utc_time(row['margin_event']['timestamp'])
                    values = [f'触线中止（{time} UTC）', '—', '—', '—', '—', '—']
                lines.append('| ' + ' | '.join([CASES[name].title, f'{protocol["slippage"][cost]:.2%}', *values]) + ' |')
        lines.append('')
    left, right = protocol['fixed_interval']
    lines.extend([f'## 固定长回撤区间 {left} 至 {right}', '',
                  '| 方案 | 主／压力累计收益 | 主／压力区间最大回撤 |',
                  '|---|---:|---:|'])
    for name, case in results['full']['main'].items():
        spans = [results['full'][c][name].get('fixed_interval') for c in ('main', 'stress')]
        values = ['／'.join(f'{m[key]:.2%}' if m else '—' for m in spans)
                  for key in ('return_in_interval', 'drawdown')]
        lines.append('| ' + ' | '.join([CASES[name].title, *values]) + ' |')
    return '\n'.join(lines) + '\n'


def run(folder):
    frozen = jm2.verify_replay()
    registry = jm2.REGISTRATION.read_bytes()
    if canonical(frozen) != registry:
        raise ValueError('JM2 registration differs from its source')
    source = json.loads((jm2.SOURCE / 'protocol.json').read_bytes())
    base = json.loads((jm1.SOURCE / 'targets.json').read_bytes())[jm1.CASE]
    four, evidence = prior.inputs.load_market()
    markets, hashes, differences = hourly.inputs.load_markets(four)
    if (evidence != source['funding_input_sha256'] or hashes != source['hourly_input_sha256']
            or canonical(differences) != (jm2.SOURCE / 'cross_frequency_differences.json').read_bytes()):
        raise ValueError('Market evidence differs from JM2')
    code = frozen['code_sha256']
    if any(prior.sha(Path(__file__).with_name(name)) != digest for name, digest in code.items()):
        raise ValueError('Frozen implementation differs from JM2')
    features = {s: daily_features(list(bollinger.daily_bars(s, rows))) for s, rows in four.items()}
    plans = {key: target_plan(base, features, case.retreat_symbols, case.weak_standby,
                             case.atr_multiple, case.entry_cap) for key, case in CASES.items()}
    if plans['jm2'] != base:
        raise ValueError('Baseline targets do not reproduce JM2')
    anchors = hourly.daily_anchors(four)
    interval = frozen['metrics']['full']['main']['metrics']['peak_trough']
    protocol = {k: source[k] for k in ('windows', 'seed_usdt', 'fee', 'slippage', 'maintenance', 'drift')}
    protocol.update(jm2_sha256=prior.sha(jm2.REGISTRATION), jm2_evidence=frozen['evidence'],
                    hourly_input_sha256=hashes, funding_input_sha256=evidence,
                    code_sha256={**code, Path(__file__).name: prior.sha(__file__)},
                    fixed_interval=interval, cases={k: v._asdict() for k, v in CASES.items()},
                    atr_days=ATR_WINDOW, atr_multiplier=ATR_MULTIPLE,
                    trend_days=TREND_WINDOW, confirm_days=CONFIRM_DAYS,
                    retreat_leverage=RETREAT / WEIGHT, weak_standby_leverage=WEAK_STANDBY / WEIGHT)
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    atomic_write(folder / 'targets.json', canonical(plans))

    results = {}
    for label, (left, right) in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, (left, right))
        market = {s: [r for r in rows if start <= r[0] < end] for s, rows in markets.items()}
        results[label] = {}
        for cost, slip in protocol['slippage'].items():
            cases = results[label][cost] = {}
            for name, plan in plans.items():
                account, diagnostics = hourly.book.replay(
                    market, plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                    maintenance=protocol['maintenance'], drift=protocol['drift'],
                    drop=jm2.PARAMETERS['joint_minimum_hourly_drop'], **anchors)
                data = canonical(account)
                if name == 'jm2' and data != (jm2.SOURCE / f'{label}_{cost}_{jm2.CASE}_anchored.json').read_bytes():
                    raise ValueError(f'JM2 account differs in {label}/{cost}')
                stats = hourly.four_hour.risk_metrics(account, start, end)
                stats['changed_days'] = changed_days(base, plan, left[:10], right[:10])
                stats['hourly_alert_count'] = len(diagnostics['alerts'])
                if account['status'] == 'complete' and label == 'full':
                    stats['fixed_interval'] = fixed_interval(account['ledger'], *interval)
                cases[name] = stats
                atomic_write(folder / f'{label}_{cost}_{name}.json', data)
                atomic_write(folder / f'{label}_{cost}_{name}_alerts.json', canonical(diagnostics['alerts']))
    atomic_write(folder / 'results.json', canonical(results))
    atomic_write(folder / 'report.md', report(protocol, results).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
