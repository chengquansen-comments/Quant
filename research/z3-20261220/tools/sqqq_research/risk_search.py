"""Finite train-Calmar search over QQQ guard families, followed by a local grid."""
import itertools
import json
import math
from .study import (OUTPUT, load_inputs, risk_flags, full_week_endpoints,
                    simulate, metrics, metric_summary, canonical, atomic_write, survives)

RULES = ('NONE', 'MA50', 'MA100', 'W01_03', 'W01_05', 'W02_06', 'W02_08',
         'W02_10', 'W02_12', 'D20_04', 'D20_06', 'VOL20_30', 'VOL20_40')
GUARDS = [('NONE', True, h) for h in (0, 1, 2)] + [
    (rule, year, h) for rule in RULES[1:] for year in (False, True) for h in (0, 1, 2)]


def schedule(flags, rule, year, hold, cap, lag=False):
    if rule not in RULES or not 0 <= cap <= 1 or hold not in (0, 1, 2):
        raise ValueError('INVALID_GUARD')
    result, last = {}, -10000
    for i, day in enumerate(sorted(flags)):
        f = flags[day]
        fast = False
        if f['ready']:
            if rule in ('W02_10', 'W02_12'):
                fast = f['twoweek_return'] <= -int(rule[-2:])/100
            else:
                fast = bool(f['fast'].get(rule, False))
        triggered = f['ready'] and (fast or (year and f['yearline']))
        if triggered:
            last = i
        result[day] = {'cap': cap if i-last <= hold else None,
                       'label': f'{rule}_YEAR{year}_HOLD{hold}', 'known_at_close': day}
    if lag:
        days = sorted(result)
        result = {d: ({'cap': None, 'label': 'WARMUP'} if i == 0 else result[days[i-1]])
                  for i, d in enumerate(days)}
    return result


def evaluate(bars, flags, params, borrow=5., fees=3.6, lag=False):
    target, cap, rule, year, hold = params
    guard = schedule(flags, rule, year, hold, cap, lag)
    path, audit, ledger, _, _ = simulate(bars, target=target, borrow_pct=borrow,
                                        trade_bps=fees, guard_schedule=guard)
    return {'parameters': list(params), 'full': metric_summary(path),
            'train': metrics(path, '2016-01-01', '2023-12-31'),
            'test_seen_history': metrics(path, '2024-01-01', '2026-10-14'),
            'audit': audit, 'trades': len(ledger)}


def train_key(row):
    t = row['train']
    valid = survives(row) and t and t['terminal_wealth'] > 0 and t['calmar'] is not None and math.isfinite(t['calmar'])
    return (-(t['calmar']) if valid else math.inf,
            -t['mdd'] if valid else math.inf, tuple(row['parameters']))


def main():
    out = OUTPUT / 'risk_search_positive_nav'
    out.mkdir(parents=True, exist_ok=True)
    old = json.loads((OUTPUT / 'result.json').read_text(encoding='utf-8'))
    coarse = [(t, c, *g) for t in (.6, .8, 1.) for c in (.05, .15, .30) for g in GUARDS]
    plan = {'coarse': coarse, 'fine_targets': [i/40 for i in range(28, 41)],
            'fine_caps': [i/40 for i in range(2, 13)], 'top_distinct_guards': 3,
            'objective': 'POSITIVE_NAV_ALL_REPLAY_THEN_TRAIN_CALMAR',
            'full_history_survival_filter_uses_seen_test_data': True,
            'input_sha256': old['input_sha256'],
            'automatic_orders_enabled': False}
    atomic_write(out / 'plan.json', canonical(plan))
    bars, hashes = load_inputs()
    if hashes != old['input_sha256']:
        raise ValueError('INPUT_SNAPSHOT_CHANGED')
    flags = risk_flags(bars, full_week_endpoints(bars))
    rows = []
    for i, p in enumerate(coarse):
        rows.append(evaluate(bars, flags, p))
        if i % 100 == 0:
            print(f'coarse {i+1}/{len(coarse)}', flush=True)
    ordered = sorted(rows, key=train_key)
    guards = []
    for row in ordered:
        if math.isinf(train_key(row)[0]):
            continue
        g = row['parameters'][2:]
        if g not in guards:
            guards.append(g)
        if len(guards) == 3:
            break
    if not guards:
        raise ValueError('NO_TRAIN_SURVIVORS')
    fine = []
    for t, c, g in itertools.product(plan['fine_targets'], plan['fine_caps'], guards):
        fine.append(evaluate(bars, flags, (t, c, *g)))
    ranked = sorted((r for r in rows+fine if not math.isinf(train_key(r)[0])), key=train_key)
    rejected_stress = []
    scenarios = [('borrow10', {'borrow': 10.}), ('fee30bps', {'fees': 30.}),
                 ('lag1week', {'lag': True})]
    chosen = None
    for candidate in ranked:
        checks = {name: evaluate(bars, flags, candidate['parameters'], **cost)
                  for name, cost in scenarios}
        if all(survives(r) for r in checks.values()):
            chosen = candidate
            break
        rejected_stress.append({'parameters': candidate['parameters'],
                                'failed': [name for name, r in checks.items() if not survives(r)]})
    if chosen is None:
        atomic_write(out / 'candidate.json', canonical({'status': 'NO_SURVIVOR',
                     'automatic_orders_enabled': False}))
        raise ValueError('NO_POSITIVE_NAV_STRESS_SURVIVOR')
    comparisons = {'original_60_20': evaluate(bars, flags, (.6, .2, 'W02_08', True, 0)),
        'prior_90_20': evaluate(bars, flags, (.9, .2, 'W02_08', True, 0)), 'selected': chosen}
    stress = {name: {label: evaluate(bars, flags, r['parameters'], **cost)
                    for label, r in comparisons.items()}
              for name, cost in scenarios}
    p = chosen['parameters']
    neighbors = [r for r in fine if r['parameters'][2:] == p[2:]
                 and abs(r['parameters'][0]-p[0]) <= .025001
                 and abs(r['parameters'][1]-p[1]) <= .025001]
    result = {'plan': plan, 'comparisons': comparisons, 'stress': stress,
        'rejected_base_count': sum(not survives(r) for r in rows+fine),
        'rejected_stress_nominees': rejected_stress,
        'selected_positive_nav_all_tested_scenarios': all(survives(g['selected']) for g in stress.values()),
        'selected_guard_families': guards, 'candidates': rows+fine, 'neighbors': neighbors,
        'boundary': p[0] in (.6, .7, 1.) or p[1] in (.05, .30),
        'automatic_orders_enabled': False, 'champion_promoted': False,
        'independent_oos': False, 'economic_performance_verified': False}
    atomic_write(out / 'result.json', canonical(result))
    atomic_write(out / 'candidate.json', canonical({'parameters': p, 'selection': plan['objective'],
                 'automatic_orders_enabled': False, 'champion_promoted': False}))
    lines = ['# SQQQ 净值严格为正约束研究', '', f'粗网格{len(rows)}组，细网格{len(fine)}组。训练期截止2023年底；全历史存活是硬性准入，已使用后段存活信息。',
        f"基础回放归零淘汰{result['rejected_base_count']}组；压力归零淘汰提名{len(rejected_stress)}组。候选通过全部三项压力存活检查。",
        '全部历史已被观察；每日开盘净值价格代理，未计分配款、融券可得性及强平。', '',
        '| 方案 | 参数（常态、防守、规则、年线或、等待周） | 年化代理 | 回撤 | Calmar | 训练Calmar | 后段Calmar |',
        '|---|---|---:|---:|---:|---:|---:|']
    for label, r in comparisons.items():
        m = r['full']
        lines.append(f"| {label} | {r['parameters']} | {m['cagr']:.2%} | {m['mdd']:.2%} | {m['calmar']:.4f} | {r['train']['calmar']:.4f} | {r['test_seen_history']['calmar']:.4f} |")
    lines += ['', f"最优点处于搜索边界：{result['boundary']}。邻域点数：{len(neighbors)}。", '',
              '| 压力 | 方案 | 年化代理 | 回撤 | Calmar |', '|---|---|---:|---:|---:|']
    for name, group in stress.items():
        for label, r in group.items():
            m = r['full']
            lines.append(f"| {name} | {label} | {m['cagr']:.2%} | {m['mdd']:.2%} | {m['calmar']:.4f} |")
    lines += ['', '## 训练排名前十', '', '```json', json.dumps(ranked[:10], ensure_ascii=False, indent=2), '```',
              '', '全部候选及邻域数据见result.json。搜索点最高值不等于可上线冠军，禁止自动交易。']
    atomic_write(out / 'report.md', ('\n'.join(lines)+'\n').encode('utf-8'))
    print(json.dumps(comparisons, ensure_ascii=True), flush=True)


if __name__ == '__main__':
    main()
