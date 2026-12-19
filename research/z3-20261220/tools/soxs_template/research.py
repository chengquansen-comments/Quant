"""Small preregistered SOXS parameter study; never changes the daily strategy."""
import copy
import datetime as dt
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path

from tools.data_center.storage import Store, UTC, atomic_write, canonical, load_bars
from tools.data_center.alpaca import latest_session
from tools.data_center.sources import upstream
from . import engine
from .monitor import DATA, ROOT, market_audit, Evidence


def decider(parameters):
    # Each experiment owns its module globals; the live monitor's RULES never change.
    spec = importlib.util.spec_from_file_location('soxs_research_private', engine.__file__)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.RULES = {**copy.deepcopy(engine.RULES), **parameters}
    return module.decide_week


def simulate(bars, week_ends, parameters=None, *, borrow=0., extra_slippage=0., restore=True,
             exposure_trigger=None, cap_frequency='daily', shock_trigger=None, shock_cut=.1,
             trend_risk=True, warmup_weeks=8, zero_equity_intraday=False,
             risk_control=None, trade_start=None):
    if not 0 <= borrow <= 1 or not 0 <= extra_slippage < 1:
        raise ValueError('INVALID_COST_SCENARIO')
    decide = decider(parameters or {})
    rules = {**engine.RULES, **(parameters or {})}
    if warmup_weeks < 1 or (trend_risk and warmup_weeks < 8):
        raise ValueError('INVALID_WARMUP')
    if exposure_trigger is not None and (not math.isfinite(exposure_trigger)
            or exposure_trigger < rules['base_target'] or cap_frequency not in ('daily', 'weekly')):
        raise ValueError('INVALID_EXPOSURE_TRIGGER')
    if shock_trigger is not None and (not 0 < shock_trigger < 1 or not 0 < shock_cut <= 1):
        raise ValueError('INVALID_SHOCK_RULE')
    cash, shares = rules['initial_equity'], 0.
    state, pending, weekly = engine.initial_state(), None, []
    ledger, fills, previous = [], [], None
    last_shock = -5
    for index, bar in enumerate(bars):
        day, price = bar['date'], bar['close']
        if not all(math.isfinite(bar[k]) and bar[k] > 0 for k in ('open', 'close')):
            raise ValueError('INVALID_PRICE')
        if previous and day <= previous['date']:
            raise ValueError('DUPLICATE_OR_UNSORTED_DAYS')
        charge = 0.
        if previous:
            days = (dt.date.fromisoformat(day) - dt.date.fromisoformat(previous['date'])).days
            charge = shares * previous['close'] * borrow * days / 365.25
            cash -= charge
        fee = 0.
        if zero_equity_intraday and cash - shares * bar['open'] <= 0:
            ledger.append(dict(date=day, cash=cash, short_shares=shares, close=bar['open'],
                source_close=price, nav=cash - shares * bar['open'], exposure=None,
                fee=0., borrow_charge=charge, event='OPEN_GAP_NONPOSITIVE'))
            return dict(status='INSOLVENT', ledger=ledger, fills=fills, pending=None)
        if pending:
            qty = pending['quantity']
            if qty < -shares - 1e-9:
                raise ValueError('COVER_EXCEEDS_INVENTORY')
            slip = extra_slippage + (rules['restore_slippage'] if pending['reason'] == 'RESTORE' else 0)
            execution = bar['open'] * (1 - slip if qty > 0 else 1 + slip)
            fee = abs(qty) * execution * rules['fee_rate']
            cash += qty * execution - fee
            shares = max(0., shares + qty)
            fills.append({**pending, 'execution_date': day, 'execution_price': execution, 'fee': fee})
            pending = None
        nav = cash - shares * price
        if zero_equity_intraday:
            high = bar.get('high')
            if not isinstance(high, (int, float)) or not math.isfinite(high) or high < max(bar['open'], price):
                raise ValueError('HIGH_REQUIRED_FOR_ZERO_EQUITY_GATE')
            open_nav = cash - shares * bar['open']
            if open_nav <= 0 or cash - shares * high <= 0:
                mark = bar['open'] if open_nav <= 0 else cash / shares
                failed_nav = open_nav if open_nav <= 0 else 0.
                ledger.append(dict(date=day, cash=cash, short_shares=shares, close=mark,
                    source_close=price, nav=failed_nav, exposure=None, fee=fee, borrow_charge=charge,
                    event='OPEN_GAP_NONPOSITIVE' if open_nav <= 0 else 'INTRADAY_EQUITY_ZERO'))
                return dict(status='INSOLVENT', ledger=ledger, fills=fills, pending=None)
        if nav > 0 and day in week_ends:
            weekly.append(price)
            if len(weekly) >= warmup_weeks and (trade_start is None or day>=trade_start):
                if trend_risk:
                    intent = decide(weekly, shares, nav, state)
                else:
                    qty = max(0., rules['base_target'] * nav / price - shares)
                    intent = dict(quantity=qty, reason='REFILL' if qty else 'HOLD', signal_close=price, state=state)
                state = intent['state']
                if not restore:
                    state['restore_pending'] = False
                if intent['quantity'] != 0:
                    pending = {k: v for k, v in intent.items() if k != 'state'}
                    pending['signal_date'] = day
        if nav > 0 and exposure_trigger is not None and (cap_frequency == 'daily' or day in week_ends):
            allowed_delta = exposure_trigger * nav / price - shares
            intended = pending['quantity'] if pending else 0.
            if intended > allowed_delta:
                reason = 'RESTORE' if allowed_delta > 0 and pending and pending['reason'] == 'RESTORE' else 'EXPOSURE_PROTECTION'
                pending = dict(quantity=allowed_delta, reason=reason, signal_close=price,
                               signal_date=day) if allowed_delta != 0 else None
        if (nav > 0 and shares > 0 and previous and shock_trigger is not None
                and index - last_shock >= 5 and price / previous['close'] - 1 >= shock_trigger - 1e-12):
            cover = -shares * shock_cut
            if not pending or pending['quantity'] > cover:
                pending = dict(quantity=cover, reason='DAILY_SHOCK_PROTECTION', signal_close=price, signal_date=day)
            last_shock = index
        if risk_control is not None and nav>0 and (trade_start is None or day>=trade_start):
            pending=risk_control(day,price,shares,nav,pending,state)
        row = dict(date=day, cash=cash, short_shares=shares, close=price, nav=nav,
                   exposure=shares * price / nav if nav > 0 else None, fee=fee, borrow_charge=charge)
        if zero_equity_intraday:
            row['intraday_low_nav'] = cash - shares * high
        ledger.append(row)
        if nav <= 0:
            return dict(status='INSOLVENT', ledger=ledger, fills=fills, pending=None)
        previous = bar
    return dict(status='PASS_PRICE_PROXY', ledger=ledger, fills=fills, pending=pending)


def metrics(result, week_ends, start=None, end=None):
    rows = result['ledger']
    selected = [r for r in rows if (start is None or r['date'] >= start) and (end is None or r['date'] <= end)]
    if not selected or result['status'] == 'INSOLVENT':
        return {'status': 'INVALID_OR_INSOLVENT'}
    earlier = [r for r in rows if r['date'] < selected[0]['date']]
    initial = earlier[-1]['nav'] if earlier else engine.RULES['initial_equity']
    start_day = earlier[-1]['date'] if earlier else selected[0]['date']
    span = (dt.date.fromisoformat(selected[-1]['date']) - dt.date.fromisoformat(start_day)).days
    if initial <= 0 or span <= 0:
        return {'status': 'INVALID_WINDOW'}
    growth = selected[-1]['nav'] / initial
    cagr = math.expm1(math.log(growth) * 365.25 / span)
    peak, dd, week_previous, weekly_returns = initial, 0., initial, []
    for row in selected:
        peak = max(peak, row['nav'])
        dd = min(dd, row['nav'] / peak - 1)
        if row['date'] in week_ends:
            weekly_returns.append(row['nav'] / week_previous - 1)
            week_previous = row['nav']
    worst = sorted(weekly_returns)[:max(1, math.ceil(len(weekly_returns) * .05))]
    return dict(status='PASS_PRICE_PROXY', start=selected[0]['date'], end=selected[-1]['date'],
                cagr=cagr, total_return=growth - 1, max_drawdown=dd,
                calmar=cagr / abs(dd) if dd else None,
                weekly_es5=sum(worst) / len(worst) if worst else None,
                rms_exposure=math.sqrt(sum(r['exposure'] ** 2 for r in selected) / len(selected)),
                max_exposure=max(r['exposure'] for r in selected),
                fees=sum(r['fee'] for r in selected), borrow_charges=sum(r['borrow_charge'] for r in selected))


def eligible(candidate, baseline):
    return (candidate['status'] == baseline['status'] == 'PASS_PRICE_PROXY'
            and candidate['cagr'] >= .9 * baseline['cagr']
            and candidate['max_drawdown'] >= baseline['max_drawdown'] + .05
            and candidate['calmar'] is not None and baseline['calmar'] is not None
            and candidate['calmar'] > baseline['calmar'])


def candidates():
    result = []
    for target, threshold, scale, restore in itertools.product((.4, .5, .625), (.2, .25), (1, 2, 4), (False, True)):
        params = dict(base_target=target, two_week_risk=threshold,
                      early_cuts=[v * scale for v in engine.RULES['early_cuts']],
                      late_cuts=[v * scale for v in engine.RULES['late_cuts']])
        result.append(dict(id=f'b{target:g}_t{threshold:g}_cut{scale}_restore{int(restore)}',
                           parameters=params, restore=restore))
    return result


def run(cap_study=False, shock_study=False):
    now = dt.datetime.now(UTC)
    as_of = int(now.timestamp() * 1000)
    output = ROOT / 'research' / now.strftime('%Y%m%dT%H%M%S_%fZ')
    output.mkdir(parents=True)
    source_hash = hashlib.sha256(Path(engine.__file__).read_bytes()).hexdigest()
    rules_before = copy.deepcopy(engine.RULES)
    grid = [dict(id=f'exposure{cap:g}_{frequency}', parameters={}, restore=True,
                 exposure_trigger=cap, cap_frequency=frequency)
            for cap, frequency in itertools.product((1., 1.5, 2.), ('daily', 'weekly'))] if cap_study else candidates()
    if shock_study:
        grid = [dict(id=f'shock{trigger:g}_cut{cut:g}', parameters={}, restore=True,
                     shock_trigger=trigger, shock_cut=cut)
                for trigger, cut in itertools.product((.15, .20, .25), (.05, .10, .15))]
    protocol = dict(created_at=now.isoformat(), train_end='2020-12-31', validation_start='2021-01-01',
                    validation_end='2022-12-31', holdout_start='2023-01-01', candidates=grid,
                    selection='CAGR >= 90% rebuilt reference AND MDD improves >= 5pp AND Calmar improves; rank by Calmar',
                    reference_role='LEGACY_REBUILT_TREND_RISK_REFERENCE_NOT_PURE_WEEKLY_BASELINE',
                    hard_gate='OPEN_AND_INTRADAY_HIGH_NAV_STRICTLY_POSITIVE_IN_ALL_NEW_RUNS',
                    costs='borrow 0/5/10% annual ACT/365.25 x extra adverse one-way slippage 0/10bp',
                    engine_sha256=source_hash,
                    research_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), original_rules=rules_before,
                    study='EXPLORATORY_DAILY_SHOCK_9' if shock_study else 'EXPLORATORY_EXPOSURE_PROTECTION_6' if cap_study else 'PARAMETER_GRID_36',
                    evidence_class='RETROSPECTIVE_CHRONOLOGICAL_HOLDOUT_NOT_FUTURE_OOS')
    atomic_write(output / 'protocol.json', canonical(protocol))
    store = Store(DATA, read_only=True)
    try:
        audit = market_audit(store, as_of, latest_session(now), False, Evidence(DATA))
        if audit['status'] != 'PASS':
            raise ValueError('MARKET_GATE_BLOCKED')
        original = audit['reconstructed_strategy']
        if original['status'] != 'PASS_TEMPLATE_REPLAY':
            raise ValueError('BASELINE_ACCOUNT_INVALID')
        rows = load_bars(store, 'alpaca', 'us_equity', 'SOXS', original['start'], original['end'],
                         adjustment='split', as_of=as_of)
    finally:
        store.close()
    bars = [dict(date=r['session'], open=r['open'], close=r['close'], high=r['high']) for r in rows]
    indicator = upstream('soxs_monitor_indicators')
    dates = [dt.date.fromisoformat(b['date']) for b in bars]
    week_ends = {d.isoformat() for d, _ in indicator.weeks_from_dates(dates, dict(zip(dates, [b['close'] for b in bars])))}
    baseline = dict(id='REBUILT_REFERENCE', parameters={}, restore=True)
    def replay_candidate(candidate, sample, borrow=0., slip=0.):
        return simulate(sample, week_ends, candidate['parameters'], borrow=borrow,
                        extra_slippage=slip, restore=candidate['restore'],
                        zero_equity_intraday=True,
                        exposure_trigger=candidate.get('exposure_trigger'),
                        cap_frequency=candidate.get('cap_frequency', 'daily'),
                        shock_trigger=candidate.get('shock_trigger'), shock_cut=candidate.get('shock_cut', .1))
    base_all = replay_candidate(baseline, bars)
    assert len(base_all['ledger']) == len(original['ledger'])
    assert all(all(a[k] == b[k] for k in ('cash', 'short_shares', 'nav'))
               for a, b in zip(base_all['ledger'], original['ledger'])), 'ZERO_COST_BASELINE_PARITY_FAILED'
    assert base_all['fills'] == original['fills'], 'BASELINE_FILL_PARITY_FAILED'
    assert base_all['pending'] == original['pending'], 'BASELINE_PENDING_PARITY_FAILED'
    train = [b for b in bars if b['date'] <= '2020-12-31']
    baseline_train = metrics(replay_candidate(baseline, train), week_ends)
    training = [{**c, 'metrics': metrics(replay_candidate(c, train), week_ends)} for c in grid]
    qualified = sorted([c for c in training if eligible(c['metrics'], baseline_train)],
                       key=lambda c: c['metrics']['calmar'], reverse=True)[:3]
    atomic_write(output / 'training_shortlist.json', canonical(dict(baseline=baseline_train, all=training, shortlist=qualified)))
    validation_bars = [b for b in bars if b['date'] <= '2022-12-31']
    baseline_validation = metrics(replay_candidate(baseline, validation_bars), week_ends, '2021-01-01')
    validation = [{**c, 'validation': metrics(replay_candidate(c, validation_bars), week_ends, '2021-01-01')}
                  for c in qualified]
    passed = sorted([c for c in validation if eligible(c['validation'], baseline_validation)],
                    key=lambda c: c['validation']['calmar'], reverse=True)
    selected = passed[0] if passed else baseline
    atomic_write(output / 'selection_locked_before_holdout.json', canonical(dict(
        selected=selected, validation=validation, baseline_validation=baseline_validation)))
    challenger = replay_candidate(selected, bars)
    comparisons = {}
    for window, start, end in (('full', None, None), ('train', None, '2020-12-31'),
                               ('validation', '2021-01-01', '2022-12-31'), ('holdout', '2023-01-01', None)):
        comparisons[window] = dict(baseline=metrics(base_all, week_ends, start, end),
                                   selected=metrics(challenger, week_ends, start, end))
    stress = []
    for borrow, slip in itertools.product((0., .05, .10), (0., .001)):
        base = replay_candidate(baseline, bars, borrow, slip)
        chosen = replay_candidate(selected, bars, borrow, slip)
        stress.append(dict(borrow=borrow, extra_slippage=slip,
                           baseline=metrics(base, week_ends), selected=metrics(chosen, week_ends),
                           holdout_baseline=metrics(base, week_ends, '2023-01-01'),
                           holdout_selected=metrics(chosen, week_ends, '2023-01-01')))
    years = sorted({b['date'][:4] for b in bars})
    annual = {year: dict(baseline=metrics(base_all, week_ends, year + '-01-01', year + '-12-31'),
                         selected=metrics(challenger, week_ends, year + '-01-01', year + '-12-31')) for year in years}
    exploratory = []
    if cap_study:
        # Descriptive tradeoffs after selection is locked; these cannot change the selected strategy.
        for candidate in grid:
            trial = replay_candidate(candidate, bars)
            costs = [dict(borrow=rate, extra_slippage=.001,
                          metrics=metrics(replay_candidate(candidate, bars, rate, .001), week_ends))
                     for rate in (.05, .10)]
            exploratory.append(dict(candidate=candidate, full=metrics(trial, week_ends),
                                    validation=metrics(trial, week_ends, '2021-01-01', '2022-12-31'),
                                    holdout=metrics(trial, week_ends, '2023-01-01'), costs=costs,
                                    purpose='POST_LOCK_DESCRIPTIVE_FRONTIER_NOT_SELECTION_OR_FUTURE_OOS'))
    assert engine.RULES == rules_before
    assert hashlib.sha256(Path(engine.__file__).read_bytes()).hexdigest() == source_hash
    heldout_pass = eligible(comparisons['holdout']['selected'], comparisons['holdout']['baseline'])
    status = 'NO_VALIDATED_CHALLENGER' if selected['id'] == 'REBUILT_REFERENCE' else (
        'RETROSPECTIVE_HOLDOUT_PASS_RESEARCH_ONLY' if heldout_pass else 'CHALLENGER_FAILED_HOLDOUT')
    report = dict(status=status, selected=selected, comparisons=comparisons, cost_stress=stress, annual=annual,
                  trained_candidates=len(training), training_qualified=len(qualified), validation=validation,
                  exploratory_frontier=exploratory,
                  training_top=sorted(training, key=lambda c: c['metrics'].get('calmar') or -999, reverse=True)[:6],
                  protocol=protocol, source_rows_sha256=original['source_rows_sha256'],
                  source_audit={s: a for s, a in audit['symbols'].items()}, baseline_parity='PASS_ALL_DAYS_FILLS_PENDING',
                  daily_strategy_changed=False, orders_enabled=False, output=str(output),
                  exclusions=['Distributions', 'Real borrow availability/rates/recalls', 'Margin liquidation',
                              'Historical PIT', 'Original frozen engine parity', 'Genuine future OOS'])
    atomic_write(output / 'results.json', canonical(report))
    atomic_write(output / 'baseline_account.json', canonical(base_all))
    atomic_write(output / 'selected_account.json', canonical(challenger))
    atomic_write(output / 'report.md', render(report).encode())
    atomic_write(ROOT / 'research/latest.json', canonical({'report': str(output / 'results.json')}))
    print(json.dumps(dict(status=status, selected=selected['id'], report=str(output / 'report.md'),
                          comparisons=comparisons), ensure_ascii=False))
    return report


def render(report):
    lines = ['# SOXS 重建版优化实验', '', '**状态：' + report['status'] + '**', '',
             '本旧式搜索以含趋势风控的重建版为参考，不是用户定义的纯补空baseline；纯基准请运行baseline_comparison。', '',
             '选择：' + report['selected']['id'] + '。现有日报规则未更改，自动交易关闭。', '',
             f"{report['trained_candidates']}组预先限定候选；训练至2020年底，2021—2022验证，锁定后检查2023起留出段。",
             '这是当前可见拆股价格的回顾性研究，不是真正未来OOS，也不等同于旧冻结引擎。', '',
             '| 时段 | 路径 | 年化 | 最大回撤 | Calmar | 最大敞口 | 周ES5% |',
             '|---|---|---:|---:|---:|---:|---:|']
    for window, pair in report['comparisons'].items():
        for label, m in pair.items():
            if m['status'] != 'PASS_PRICE_PROXY':
                lines.append(f'| {window} | {label} | 无效 | — | — | — | — |')
                continue
            calmar = f"{m['calmar']:.3f}" if m['calmar'] is not None else '—'
            es = f"{m['weekly_es5']:.2%}" if m['weekly_es5'] is not None else '—'
            lines.append(f"| {window} | {label} | {m['cagr']:.2%} | {m['max_drawdown']:.2%} | {calmar} | {m['max_exposure']:.2f}× | {es} |")
    lines += ['', '训练排名（只按训练段，未通过门槛不进入验证）：', '',
              '| 候选 | 年化 | 最大回撤 | Calmar | 通过训练门槛 |', '|---|---:|---:|---:|---|']
    for row in report['training_top']:
        m = row['metrics']
        if m['status'] == 'PASS_PRICE_PROXY':
            lines.append(f"| {row['id']} | {m['cagr']:.2%} | {m['max_drawdown']:.2%} | {m['calmar']:.3f} | {eligible(m, report['comparisons']['train']['baseline'])} |")
    if report['exploratory_frontier']:
        lines += ['', '回补保护的收益—回撤取舍（锁定后的描述性比较，不改变入选结果，不作为未来OOS）：', '',
                  '| 保护候选 | 全史年化 | 全史回撤 | Calmar | 2023起年化 / 回撤 | 5%借券+10bp年化 / 回撤 | 最大敞口 |',
                  '|---|---:|---:|---:|---|---|---:|']
        for row in report['exploratory_frontier']:
            m, h, c = row['full'], row['holdout'], row['costs'][0]['metrics']
            if all(x['status'] == 'PASS_PRICE_PROXY' for x in (m, h, c)):
                lines.append(f"| {row['candidate']['id']} | {m['cagr']:.2%} | {m['max_drawdown']:.2%} | {m['calmar']:.3f} | {h['cagr']:.2%} / {h['max_drawdown']:.2%} | {c['cagr']:.2%} / {c['max_drawdown']:.2%} | {m['max_exposure']:.2f}× |")
    lines += ['', '| 年借券费 | 额外单边滑点 | 基准年化 / 回撤 | 候选年化 / 回撤 |', '|---:|---:|---|---|']
    for row in report['cost_stress']:
        values = []
        for key in ('baseline', 'selected'):
            m = row[key]
            values.append(f"{m['cagr']:.2%} / {m['max_drawdown']:.2%}" if m['status'] == 'PASS_PRICE_PROXY' else '失效')
        lines.append(f"| {row['borrow']:.0%} | {row['extra_slippage'] * 10000:.0f}bp | " + ' | '.join(values) + ' |')
    lines += ['', '| 年份 | 基准收益 | 候选收益 | 基准回撤 | 候选回撤 |', '|---|---:|---:|---:|---:|']
    for year, pair in report['annual'].items():
        b, s = pair['baseline'], pair['selected']
        if b['status'] == s['status'] == 'PASS_PRICE_PROXY':
            lines.append(f"| {year} | {b['total_return']:.2%} | {s['total_return']:.2%} | {b['max_drawdown']:.2%} | {s['max_drawdown']:.2%} |")
    lines += ['', '初始权益、3.6bp单边费用和恢复额外25bp滑点沿用当前重建版；借券费按实际跨日天数逐日扣除后再决策。',
              '零新增成本已与现有重建版逐日现金、股数、NAV、成交及待执行意图核对一致。',
              '未计分配款、真实借券可得性、保证金和召回；旧版一致性与真正未来OOS均未验证。',
              '完整参数、训练排名、验证筛选、锁定记录、费用及代码/数据哈希见同目录JSON。', '']
    return '\n'.join(lines)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--exposure-study', action='store_true')
    group.add_argument('--shock-study', action='store_true')
    args = parser.parse_args()
    run(args.exposure_study, args.shock_study)
