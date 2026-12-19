"""Tune leverage inside the BTC cycle's normal state using completed daily bars."""
import datetime as dt
import itertools
import json
from pathlib import Path
from statistics import fmean, pstdev

from tools.data_center.storage import UTC, atomic_write, canonical
from . import eth_sol_cycle_roll as prior
from . import eth_sol_replace_1p4x as parent


PARENT = parent.ROOT / '20261126T163808_159391Z'
ROOT = prior.ROOT.parent / 'eth_sol_bollinger'
BASELINES = {'cycle_reference': '园园原版 1.4 倍', 'cycle_2x_3x': '原 2／3 倍'}
SIZING = {  # Above middle band, below middle band, optional ATR budget.
    'strict': (2., 2., None),
    'middle': (2., 1.4, None),
    'confirmed': (1.4, 1.4, None),
    'atr12': (2., 1.4, .12),
    'atr20': (2., 1.4, .20),
}
TRAIN_TAIL_FIRST_CLOSE = '2021-07-02'
PDF_SHA256 = '205adb4e971454e1cdcc5207c9aa2882121599a2c47771eac1d5fb978825d704'


def daily_bars(symbol, rows):
    highs = {int(row[0]): float(row[2])
             for _, _, path, _ in prior.inputs._pages(symbol, 'markPriceKlines')
             for row in json.loads(path.read_bytes())}
    day = []
    for row in rows:
        day.append(row)
        close_time = row[0] + prior.book.STEP
        if close_time % prior.book.DAY == prior.book.OFFSET:
            if len(day) != 6:
                raise ValueError(f'Incomplete daily bar for {symbol} at {close_time}')
            yield (prior.btc.date_at(close_time), row[5], max(highs[r[0]] for r in day),
                   min(r[4] for r in day), sum(r[2] for r in day))
            day.clear()


def features(daily, window):
    closes, volumes, ranges, widths, squeezes = [], [], [], [], []
    fast = slow = None
    out = {}
    for i, (day, close, high, low, volume) in enumerate(daily):
        previous = closes[-1] if closes else close
        ranges.append(max(high - low, abs(high - previous), abs(low - previous)))
        closes.append(close)
        fast = close if fast is None else fast + (close - fast) * 2 / 13
        slow = close if slow is None else slow + (close - slow) * 2 / 27
        volume_ok = len(volumes) >= 20 and volume > 1.2 * fmean(volumes[-20:])
        volumes.append(volume)
        if len(closes) < window:
            continue
        middle = fmean(closes[-window:])
        sigma = pstdev(closes[-window:], middle)
        z = (close - middle) / sigma if sigma else 0.
        width = 4 * sigma / middle
        expansion = bool(widths and width > widths[-1] and volume_ok and fast > slow)
        recent = [w for j, w in squeezes[-20:] if i - j <= 20]
        squeeze_breakout = expansion and bool(recent) and width >= 1.5 * min(recent)
        if len(widths) >= 120 and width <= sorted(widths[-120:])[11]:
            squeezes.append((i, width))
        widths.append(width)
        out[day] = (z, 2 * fmean(ranges[-14:]) / close, expansion, squeeze_breakout)
    return out


def make_targets(decisions, reference, values, entry_z, confirmation, sizing):
    above, below, budget = SIZING[sizing]
    active = dict.fromkeys(prior.SYMBOLS, False)
    targets = {}
    for day, state in decisions.items():
        if state['cycle'] != 'normal':
            active = dict.fromkeys(prior.SYMBOLS, False)
            targets[day] = reference[day]
            continue
        weights = {}
        for s in prior.SYMBOLS:
            z, atr_distance, expansion, squeeze = values[s].get(day, (0., 0., False, False))
            allowed = {'breakout': True, 'expansion': expansion, 'squeeze': squeeze}[confirmation]
            if z <= 0:
                active[s] = False
            elif z > entry_z and allowed:
                active[s] = True
            leverage = 3. if active[s] else (above if z > 0 else below)
            if budget is not None and atr_distance > 0:
                leverage = min(leverage, max(1., budget / atr_distance))
            weights[s] = prior.WEIGHT * leverage
        targets[day] = weights
    return targets


def to_stamp(clock):
    return int(dt.datetime.fromisoformat(clock).replace(tzinfo=UTC).timestamp() * 1000)


def score(results, baseline):
    gains = []
    for cost, windows in results.items():
        for window, stats in windows.items():
            if stats is None or stats['calmar'] is None:
                return None
            gains.append(stats['calmar'] - baseline[cost][window]['calmar'])
    return round(min(gains), 9)


def report(protocol, results):
    plan = protocol['selection']
    ranking = results['selection']
    lines = ['# ETH 与 SOL 布林带换档回测', '',
             '现金档与一倍防守沿用园园周期。牛市常态按各币已完成日线的布林带确定加仓。'
             '加仓后回到中轨就撤掉进攻仓。比较了原始突破、带宽扩张加放量与 MACD 确认，以及低分位收窄后的扩张。'
             'ATR 版本用 14 日真实波幅估算风险距离，再限制名义敞口。', '',
             f'训练结束于 {plan["train_end"]} UTC。按两个成本与两个训练切片里相对原 2／3 倍的最小 Calmar 增量排序。'
             f'本轮共测试 {len(ranking["candidates"])} 组，冻结各类首选后才回放完整历史与 2024 年起独立窗口。'
             'Calmar 为年化收益除以最大日收盘回撤。2024 年后的行情已用于前轮研究。', '',
             '| 训练优先 | 参数编号 | 最小 Calmar 增量 |',
             '|---|---|---:|']
    for label, name in ranking['picks'].items():
        lines.append(f'| {label} | {name} | {ranking["candidates"][name]["score"]:+.3f} |')
    for label, costs in results['evaluation'].items():
        first, last = protocol['windows'][label]
        lines.extend(['', f'## {first} 至 {last} UTC', '',
                      '| 规则 | 滑点 | 年化 | 最大收盘回撤 | Calmar | 累计收益 |',
                      '|---|---:|---:|---:|---:|---:|'])
        for cost, cases in costs.items():
            for name, result in cases.items():
                stats = result.get('metrics')
                if stats:
                    values = [f'{stats["cagr"]:.2%}', f'{stats["drawdown"]:.2%}', f'{stats["calmar"]:.3f}',
                              f'{stats["return_in_window"]:.2%}']
                else:
                    values = ['触线中止', '—', '—', prior.utc_time(result['margin_event']['timestamp'])]
                lines.append('| ' + ' | '.join([BASELINES.get(name, name), f'{protocol["slippage"][cost]:.2%}',
                                                *values]) + ' |')
    return '\n'.join(lines) + '\n'


def run(folder):
    protocol = json.loads((PARENT / 'protocol.json').read_bytes())
    parent_results = json.loads((PARENT / 'results.json').read_bytes())
    saved_targets = json.loads((PARENT / 'targets.json').read_bytes())
    code = protocol['code_sha256']
    if any(prior.sha(Path(__file__).with_name(name)) != digest for name, digest in code.items()):
        raise ValueError('Parent code differs from its frozen version')
    market, evidence = prior.inputs.load_market()
    btc_input = prior.btc.SPOT
    if evidence != protocol['evidence'] or prior.sha(btc_input) != protocol['btc_spot_sha256']:
        raise ValueError('Market inputs differ from the frozen parent run')
    daily_spot = list(prior.btc.spot.bars(json.loads(btc_input.read_bytes())))
    window, old_targets, decisions, first, end = prior.prepare(market, prior.signals.cycle(daily_spot))
    targets = {name: saved_targets[name] for name in BASELINES}
    if (old_targets['cycle_reference'] != targets['cycle_reference']
            or [prior.utc_time(first), prior.utc_time(end)] != protocol['windows']['full']):
        raise ValueError('Reference signals or window differ from the frozen parent run')

    grid = {f'{n}日-{k}σ-{confirmation}-{sizing}': (n, k, confirmation, sizing)
            for n, k, confirmation, sizing in itertools.product(
                (20, 40), (1, 2), ('breakout', 'expansion', 'squeeze'), SIZING)}
    recent, _ = protocol['windows']['since2024']
    cutoff = to_stamp(recent)
    first_close = prior.btc.date_at(first + prior.book.DAY)
    train_days = (first_close, TRAIN_TAIL_FIRST_CLOSE)
    active_days = {left: sum(state['cycle'] == 'normal' for day, state in decisions.items()
                            if (dt.date.fromisoformat(left) - dt.timedelta(days=1)).isoformat()
                            <= day < recent[:10]) for left in train_days}
    if not all(active_days.values()):
        raise ValueError('Each selection window must include the cycle state under study')
    protocol['reference_2x_3x_gears'] = protocol.pop('normal_gears')['cycle_2x_3x']
    protocol.pop('strategies')
    protocol.update(baselines=BASELINES, parent_run=PARENT.name, parent_protocol_sha256=prior.sha(PARENT / 'protocol.json'),
                    parent_results_sha256=prior.sha(PARENT / 'results.json'),
                    parent_targets_sha256=prior.sha(PARENT / 'targets.json'), pdf_sha256=PDF_SHA256,
                    grid=grid, sizing=SIZING, selection={
                        'score': 'minimum Calmar increment vs cycle_2x_3x across both costs and training slices',
                        'train_end': recent, 'training_first_closes': train_days, 'active_days': active_days})
    code[Path(__file__).name] = prior.sha(Path(__file__))
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))

    def replay(rows, plan, slip):
        return prior.book.replay(rows, plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                                 maintenance=protocol['maintenance'], drift=protocol['drift'])

    training = {s: [r for r in rows if r[0] < cutoff] for s, rows in window.items()}
    slips = protocol['slippage']

    def train(plan):
        stats = {}
        for cost, slip in slips.items():
            account = replay(training, plan, slip)
            stats[cost] = {left: prior.measure(account['ledger'], left, recent[:10])
                           if account['status'] == 'complete' else None
                           for left in train_days}
        return stats

    training_reference = {name: train(plan) for name, plan in targets.items()}
    comparison = training_reference['cycle_2x_3x']
    daily = {s: list(daily_bars(s, rows)) for s, rows in market.items()}
    train_decisions = {d: v for d, v in decisions.items() if d < recent[:10]}
    train_values = {n: {s: features([r for r in rows if r[0] < recent[:10]], n) for s, rows in daily.items()}
                    for n in (20, 40)}
    candidates = {}
    for name, (n, entry, confirmation, sizing) in grid.items():
        plan = make_targets(train_decisions, targets['cycle_reference'], train_values[n], entry, confirmation, sizing)
        stats = train(plan)
        candidates[name] = dict(score=score(stats, comparison), training=stats)
    order = sorted((name for name in candidates if candidates[name]['score'] is not None),
                   key=lambda name: (-candidates[name]['score'], name))
    groups = {
        '训练综合首选': order,
        '仅用 2／3 倍首选': [name for name in order if grid[name][-1] == 'strict'],
        '带宽收窄首选': [name for name in order if grid[name][-2] == 'squeeze'],
    }
    picks = {label: names[0] for label, names in groups.items() if names}
    selection = dict(picks=picks, candidates=candidates, training_baselines=training_reference)
    atomic_write(folder / 'selection.json', canonical(selection))
    for name in dict.fromkeys(picks.values()):
        n, entry, confirmation, sizing = grid[name]
        values = {s: features(rows, n) for s, rows in daily.items()}
        plan = make_targets(decisions, targets['cycle_reference'], values, entry, confirmation, sizing)
        if train(plan) != candidates[name]['training']:
            raise ValueError(f'Training results changed after appending later prices: {name}')
        targets[name] = plan
    atomic_write(folder / 'targets.json', canonical(targets))
    evaluation = {}
    for label, (left, _) in protocol['windows'].items():
        start = to_stamp(left)
        rows = {s: [r for r in series if r[0] >= start] for s, series in window.items()}
        evaluation[label] = {}
        for cost, slip in slips.items():
            cases = evaluation[label][cost] = {}
            for name, plan in targets.items():
                account = replay(rows, plan, slip)
                cases[name] = prior.summary(account, start, end)
                if name in BASELINES and cases[name] != parent_results[label][cost][name]:
                    raise ValueError(f'Baseline failed to reproduce in {label}/{cost}/{name}')
                atomic_write(folder / f'{label}_{cost}_{name}.json', canonical(account))
    results = dict(selection=selection, evaluation=evaluation)
    atomic_write(folder / 'results.json', canonical(results))
    atomic_write(folder / 'report.md', report(protocol, results).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
