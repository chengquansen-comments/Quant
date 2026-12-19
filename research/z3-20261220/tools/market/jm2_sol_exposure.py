"""Check SOL-only caps, delayed leverage and episode sensitivity on frozen JM2."""
import datetime as dt
import json
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from . import eth_sol_bollinger as bollinger
from . import eth_sol_cycle_roll as prior
from . import eth_sol_hourly_guard as hourly
from . import jm2
from . import jm2_drawdown as drawdown


SOURCE = drawdown.ROOT / '20261126T233931_784275Z'
ROOT = prior.ROOT.parent / 'jm2_sol_exposure'
CAPS = (1.5, 1.75, 2., 2.25, 2.5, 2.75)
DELAY_DAYS = (1, 2, 3)
LABELS = {'jm2': 'JM2 原版', 'atr1': 'SOL 回落一倍 ATR 退档',
          **{f'cap_{x:g}': f'SOL 全段限 {x:g} 倍' for x in CAPS},
          **{f'delay_{n}': f'SOL 前 {n} 天用 2 倍，再回 3 倍' for n in DELAY_DAYS}}


def episodes(base):
    current, last_day = None, None
    result = {}
    for day, weights in base.items():
        eligible = weights[drawdown.ETH] == drawdown.STANDBY and weights[drawdown.SOL] == drawdown.ATTACK
        if not eligible:
            current, last_day = None, None
            continue
        date = dt.date.fromisoformat(day)
        if current is None or (date - last_day).days != 1:
            current = []
            result[day] = current
        current.append(day)
        last_day = date
    return result


def cap_plan(base, groups, gear, *, first_days=None, omit=None):
    selected = {day for start, group in groups.items() if start != omit for day in group[:first_days]}
    return {day: {**row, drawdown.SOL: gear * drawdown.WEIGHT} if day in selected else row
            for day, row in base.items()}


def report(protocol, data):
    selection = data['selection']
    lines = ['# JM2 的 SOL 单腿限额与持仓阶段', '',
             'SOL 单独进攻时比较全段限额和仅前 1 至 3 天用 2 倍。'
             '每段从进入连续单腿进攻的第一日开始计数。两腿同时进攻按 JM2 日线目标和小时保护执行。', '',
             '2024 年以前只有三个连续单腿进攻阶段。参数按两种成本相对 JM2 的最小训练 Calmar 增量排序。'
             '2024 年以后独立起算，作为已看历史的复核。', '',
             '| 训练排序 | 最小 Calmar 增量 | 训练主／压力 Calmar |',
             '|---|---:|---:|']
    for name, delta in selection['ranking']:
        calmar = '／'.join(f'{data["training"][c][name]["calmar"]:.3f}' for c in ('main', 'stress'))
        lines.append(f'| {LABELS[name]} | {delta:+.3f} | {calmar} |')
    for label, costs in data['evaluation'].items():
        left, right = protocol['windows'][label]
        lines.extend(['', f'## {left} 至 {right} UTC', '',
                      '| 方案 | 每边滑点 | 年化 | 最大回撤 | Calmar | 夏普率 | SOL 限额天数 |',
                      '|---|---:|---:|---:|---:|---:|---:|'])
        for cost, cases in costs.items():
            for name, case in cases.items():
                m = case.get('metrics')
                if m is None:
                    hit = prior.utc_time(case['margin_event']['timestamp'])
                    values = [f'触线中止（{hit}）', '—', '—', '—']
                else:
                    values = [f'{m["cagr"]:.2%}', f'{m["drawdown"]:.2%}', f'{m["calmar"]:.3f}', f'{m["sharpe"]:.3f}']
                fields = [LABELS[name], f'{protocol["slippage"][cost]:.2%}', *values, str(case['sol_changed_days'])]
                lines.append('| ' + ' | '.join(fields) + ' |')
    lines.extend(['', '## 2 倍限额逐段复核', '',
                  '每行仅恢复指定阶段的 SOL 3 倍原档。',
                  '', '| 恢复原档的阶段 | 长回撤区间主／压力回撤 | 全期主／压力 Calmar | 2024 年起主／压力 Calmar |',
                  '|---|---:|---:|---:|'])
    for start, scenarios in data['leave_one_episode'].items():
        dd = '／'.join(f'{scenarios["full"][c]["fixed_interval"]["drawdown"]:.2%}' for c in ('main', 'stress'))
        measures = ['／'.join(f'{scenarios[w][c]["metrics"]["calmar"]:.3f}' for c in ('main', 'stress'))
                    for w in ('full', 'since2024')]
        lines.append('| ' + ' | '.join([start, dd, *measures]) + ' |')
    lines.append('')
    return '\n'.join(lines) + '\n'


def run(folder):
    frozen = jm2.verify_replay()
    if canonical(frozen) != jm2.REGISTRATION.read_bytes():
        raise ValueError('JM2 registration differs from its source')
    protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    saved = json.loads((SOURCE / 'targets.json').read_bytes())
    code = protocol['code_sha256']
    if any(prior.sha(Path(__file__).with_name(name)) != digest for name, digest in code.items()):
        raise ValueError('Source implementation differs from its frozen version')
    four, evidence = prior.inputs.load_market()
    market, hashes, _ = hourly.inputs.load_markets(four)
    if evidence != protocol['funding_input_sha256'] or hashes != protocol['hourly_input_sha256']:
        raise ValueError('Market input differs from the frozen source')
    base = saved['jm2']
    groups = episodes(base)
    plans = {'jm2': base, 'atr1': saved['sol_1atr']}
    plans.update({f'cap_{x:g}': cap_plan(base, groups, x) for x in CAPS})
    plans.update({f'delay_{n}': cap_plan(base, groups, 2., first_days=n) for n in DELAY_DAYS})
    if plans['cap_2'] != saved['sol_entry_cap']:
        raise ValueError('The original SOL cap targets did not reproduce')

    windows, slippage = protocol['windows'], protocol['slippage']
    left, right = windows['full']
    cutoff = windows['since2024'][0]
    train_first_close = prior.btc.date_at(bollinger.to_stamp(left) + hourly.book.DAY)
    protocol.update(parent_run=SOURCE.name, source_evidence={
        p: prior.sha(SOURCE / p) for p in ('protocol.json', 'targets.json', 'results.json')},
        code_sha256={**code, Path(__file__).name: prior.sha(__file__)},
        variants=LABELS, cap_gears=CAPS, staged_entry_days=DELAY_DAYS,
        episodes={d: dict(last=group[-1], days=len(group)) for d, group in groups.items()},
        selection='minimum Calmar delta against JM2 across both costs on history before 2024',
        training_window=[left, cutoff])
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    atomic_write(folder / 'targets.json', canonical(plans))
    anchors = hourly.daily_anchors(four)
    bounds = {w: tuple(map(bollinger.to_stamp, dates)) for w, dates in windows.items()}
    bars = {w: {s: [r for r in rows if start <= r[0] < end] for s, rows in market.items()}
            for w, (start, end) in bounds.items()}

    def simulate(window, cost, plan):
        account, _ = hourly.book.replay(
            bars[window], plan, slippage[cost], seed=protocol['seed_usdt'], fee=protocol['fee'],
            maintenance=protocol['maintenance'], drift=protocol['drift'],
            drop=jm2.PARAMETERS['joint_minimum_hourly_drop'], **anchors)
        start, end = bounds[window]
        summary = hourly.four_hour.risk_metrics(account, start, end)
        left_date, right_date = (d[:10] for d in windows[window])
        summary['sol_changed_days'] = drawdown.changed_days(base, plan, left_date, right_date)[drawdown.SOL]['retreat']
        if window == 'full' and account['status'] == 'complete':
            summary['fixed_interval'] = drawdown.fixed_interval(account['ledger'], *protocol['fixed_interval'])
        return account, summary

    # Stop at the split for selection, using exactly the same pre-split account path.
    split = bollinger.to_stamp(cutoff)
    bars['train'] = {s: [row for row in rows if row[0] < split] for s, rows in bars['full'].items()}
    training = {}
    for cost, slip in slippage.items():
        training[cost] = {}
        for name, plan in plans.items():
            account, _ = hourly.book.replay(
                bars['train'], plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                maintenance=protocol['maintenance'], drift=protocol['drift'],
                drop=jm2.PARAMETERS['joint_minimum_hourly_drop'], **anchors)
            if account['status'] == 'complete':
                training[cost][name] = prior.measure(account['ledger'], train_first_close, cutoff[:10])
    ranking = []
    for name in plans:
        if name != 'jm2' and all(name in training[c] and training[c][name]['calmar'] is not None for c in slippage):
            delta = min(training[c][name]['calmar'] - training[c]['jm2']['calmar'] for c in slippage)
            ranking.append((name, delta))
    ranking.sort(key=lambda row: (-row[1], row[0]))
    selection = dict(ranking=ranking, best=ranking[0][0] if ranking else None)
    atomic_write(folder / 'selection.json', canonical(dict(selection=selection, training=training)))

    evaluation = {}
    parent_cases = {'jm2': 'jm2', 'atr1': 'sol_1atr', 'cap_2': 'sol_entry_cap'}
    for w in windows:
        evaluation[w] = {}
        for cost in slippage:
            cases = evaluation[w][cost] = {}
            for name, plan in plans.items():
                account, case = simulate(w, cost, plan)
                data = canonical(account)
                if name in parent_cases:
                    archive = SOURCE / f'{w}_{cost}_{parent_cases[name]}.json'
                    if data != archive.read_bytes():
                        raise ValueError(f'Parent case does not reproduce in {name}/{w}/{cost}')
                if w == 'full' and name in training[cost] and account['status'] == 'complete':
                    if prior.measure(account['ledger'], train_first_close, cutoff[:10]) != training[cost][name]:
                        raise ValueError(f'Training prefix differs after appending newer bars: {name}/{cost}')
                cases[name] = case
                atomic_write(folder / f'{w}_{cost}_{name}.json', data)

    omit_results = {}
    for episode, dates in groups.items():
        plan = cap_plan(base, groups, 2., omit=episode)
        omit_results[episode] = {}
        for w in windows:
            affected = dates[-1] >= windows[w][0][:10]
            omit_results[episode][w] = {
                cost: simulate(w, cost, plan)[1] if affected else evaluation[w][cost]['cap_2'] for cost in slippage}
    result = dict(selection=selection, training=training, evaluation=evaluation, leave_one_episode=omit_results)
    atomic_write(folder / 'results.json', canonical(result))
    atomic_write(folder / 'report.md', report(protocol, result).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
