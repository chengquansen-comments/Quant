"""Combine V6 reduction signals and diagnose their native execution."""

from bisect import bisect_left
from datetime import datetime
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import gzip
import json
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_v6_four_hour_top as four
from .current_independent_monitor import load_active
from .d1_parameter_study import bound
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


STUDY = 'weather_v6_independent_top'
SOURCE = 'weather_v6_four_hour_top_20261126T150001_419302Z'
v6, prior = four.v6, four.prior
CAPS = {'soxx_div': .90, 'break_volume': .75}
SEMI = ('SOXL', 'SOXS')
OFFSETS = (.001, .0025, .005)
DELAY = 60_000
TICK = Decimal('.01')
MAKER_CUT = .10


def caps_at_open(days, changes, cap):
    active, state = {}, False
    for day in days:
        if day in changes:
            if changes[day] not in ('cut', 'restore'):
                raise ValueError('Unexpected change in an independent control')
            state = changes[day] == 'cut'
        if state:
            active[day] = cap
    return active


def divergence_times(evidence, end):
    raw = {}
    for name in sorted(p for p in evidence if '/inputs/soxx_sip_' in p.replace('\\', '/')):
        archive = json.loads(gzip.decompress(Path(name).read_bytes()))
        for page in archive['pages']:
            for row in page['bars']['SOXX']:
                stamp = int(datetime.fromisoformat(row['t'].replace('Z', '+00:00')).timestamp()*1000)
                if stamp in raw:
                    raise ValueError('Duplicate SOXX half-hour bar')
                raw[stamp] = dict(open=row['o'], high=row['h'], low=row['l'], close=row['c'], volume=row['v'])
    bars, days = four.sip_four_hours(raw, end)
    flags = four.four_hour_flags(bars, use_volume=True)
    return {day: next(t for t in stamps if flags.get(t, {}).get('div'))
            for day, stamps in days.items() if any(flags.get(t, {}).get('div') for t in stamps)}


def quotes(orders, rows, native_start, short):
    by_day = {}
    for order in orders:
        if order['date'] < native_start:
            continue
        sleeve = v6.V5.LAYOUT.index((order['leg'], order['gauge']))
        seed = short['seeds'][order['gauge']] if order['leg']=='short' else 1.
        for fill in order['fills']:
            group = rows[order['date']]
            scale = (group['prior_units'] if fill['phase']=='pre' else group['units'])[sleeve]/seed
            by_day.setdefault(order['date'], []).append((fill['minute'], order['asset'], scale*fill['signed_quantity'],
                                                       fill['phase'], fill['at_open']))
    return by_day


def signal_inventory(rows, trades, day, stamp, closing, scale):
    row = rows[day]
    if stamp >= closing:
        return {a: q*scale for a, q in row['close_signed_quantity'].items()}
    qty = {a: q for a, q in row['post_open_signed_quantity'].items()}
    for tick, asset, delta, phase, opening in trades.get(day, []):
        if phase!='pre' and not opening:
            qty[asset] = qty.get(asset, 0.)+delta
    for asset in SEMI:
        if not math.isclose(qty.get(asset, 0.), row['close_signed_quantity'].get(asset, 0.), abs_tol=1e-11):
            raise ValueError(f'Unable to reconcile intraday inventory for {day}/{asset}')
    for tick, asset, delta, phase, opening in trades.get(day, []):
        if phase!='pre' and not opening and tick>=stamp:
            qty[asset] -= delta
    return {a: q*scale for a, q in qty.items()}


def passive_quote(reference, buy, offset):
    raw = Decimal(str(reference))*(1+Decimal(str(-offset if buy else offset)))
    return float(raw.quantize(TICK, rounding=ROUND_FLOOR if buy else ROUND_CEILING))


def maker_fill(tape, stamp, opening, limit, buy):
    start = bisect_left(tape, stamp+DELAY, key=lambda r:r['time'])
    if start<len(tape) and tape[start]['time']<opening and tape[start]['trades']:
        first = tape[start]['open']
        if (first<=limit if buy else first>=limit):
            return None, True
    for bar in tape[start:]:
        if bar['time']>=opening:
            break
        if bar['trades'] and (bar['low']<limit if buy else bar['high']>limit):
            return bar['time'], False
    return None, False


def maker_diagnostic(bundle, book, rows, orders, short, reference, times, fee):
    minutes, _, _ = bundle['v5_limits']
    calendar, previous = bundle['v6_calendar'], bundle['previous']
    original = {r['date']: r for r in book['ledger']}
    transactions = quotes(orders, rows, v6.V5.FIRST, short)
    lo, hi = reference['windows']['native']
    results, conflicts, no_inventory = [], [], []
    warning_days = [d for d in reference['warning_dates']['sip_div'] if lo<=d<=hi]
    for day in warning_days:
        signal_day = previous[day]
        stamp = times[signal_day]
        if signal_day not in calendar or signal_day < lo:
            continue
        opening, closing = calendar[day][0], calendar[signal_day][1]
        holdings = signal_inventory(rows, transactions, signal_day, stamp, closing, original[signal_day]['units'])
        for asset in SEMI:
            quantity = holdings.get(asset, 0.)*MAKER_CUT
            if abs(quantity)<1e-12:
                no_inventory.append((day, asset))
                continue
            if any(a==asset and stamp<=t<opening for date in (signal_day, day)
                   for t,a,*_ in transactions.get(date, [])):
                conflicts.append((day, asset))
                continue
            market = minutes[asset]
            tape = market[signal_day]['regular']+market[day]['pre']
            funding = market[signal_day]['funding']+market[day]['funding']
            past = next(r for r in reversed(tape) if r['time']<stamp and r['trades'])
            at_open = next(r for r in market[day]['regular'] if r['trades'])
            buy = quantity<0
            open_price = at_open['open']
            value = abs(quantity)*open_price/original[signal_day]['nav']
            for offset in OFFSETS:
                limit = passive_quote(past['close'], buy, offset)
                filled, rejected = maker_fill(tape, stamp, opening, limit, buy)
                # Quantity is the inventory removed. Short funding has the opposite sign.
                settle = math.fsum(amount for t,amount in funding if filled is not None and filled<t<at_open['time'])
                benefit = (quantity*(limit-open_price+settle)-abs(quantity)*(limit-open_price)*fee) if filled is not None else 0.
                results.append(dict(day=day, asset=asset, signal=stamp, submitted=stamp+DELAY, opening=opening,
                    offset=offset, limit=limit, filled=filled, rejected_proxy=rejected, order_notional=value,
                    unfilled_notional=value if filled is None else 0.,
                    pnl_delta=benefit/original[signal_day]['nav']))
    summary = []
    for offset in OFFSETS:
        trials = [r for r in results if r['offset']==offset]
        done = [r for r in trials if r['filled'] is not None]
        summary.append(dict(offset=offset, orders=len(trials), fills=len(done), rejected=sum(r['rejected_proxy'] for r in trials),
            early_notional=math.fsum(r['order_notional'] for r in done),
            pending_notional=math.fsum(r['unfilled_notional'] for r in trials),
            sum_pnl_delta=math.fsum(r['pnl_delta'] for r in done),
            seconds_early=[(r['opening']-r['filled'])/1000 for r in done]))
    return dict(trials=results, summary=summary, conflicts=conflicts, no_inventory=no_inventory, warnings=warning_days)


def semi_diagnostic(bundle, baseline, clipped, rows, dates, fee):
    """Hold the extra SPY through each capped session at identical opening semi reduction."""
    minutes, _, marks = bundle['v5_limits']
    original = {r['date']:r for r in baseline['ledger']}
    alternative = {r['date']:r for r in clipped['ledger']}
    paired = []
    for day in dates:
        base, cut = original[day], alternative[day]
        before_target = base['capital_multiple_open']
        after_target = cut['capital_multiple_open']
        units = max(0.,before_target-after_target)*base['after_open']/rows[day]['before_open']
        q = units*rows[day]['open_signed_quantity'].get('SPY',0.)
        if abs(q)<1e-12:
            continue
        opening, close = bundle['v6_calendar'][day]
        mark = marks['SPY'][day]
        funding = math.fsum(rate for t,rate in minutes['SPY'][day]['funding'] if opening<=t<close)
        pnl = q*(mark['close']-mark['open']-funding)
        saved_fee = abs(q)*(mark['open']+mark['close'])*fee
        semi_cut = units*math.fsum(abs(rows[day]['open_signed_quantity'].get(a,0.))*marks[a][day]['open'] for a in SEMI)
        paired.append(dict(day=day, spy_retained=q*mark['open']/base['after_open'],
            semi_cut=semi_cut/base['after_open'], gross_delta=pnl/base['after_open'],
            net_delta=(pnl+saved_fee)/base['after_open']))
    return dict(rows=paired, capped_days=len(dates), sessions_with_spy=len(paired),
                sum_gross_delta=math.fsum(r['gross_delta'] for r in paired),
                sum_net_delta=math.fsum(r['net_delta'] for r in paired))


def run():
    root = v6.V5.ROOT
    _, protocol, reference, evidence = bound(root, SOURCE)
    active, _, path = load_active(v6.ACTIVE, version=v6.VERSION)
    if protocol['baseline_sha256']!=sha(path):
        raise ValueError('Active V6 differs from the frozen four-hour study')
    evidence[str(Path(__file__).resolve())] = sha(__file__)
    verify_hashes(evidence)
    windows, costs = protocol['windows'], protocol['costs']
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder, 'protocol.json', dict(strategy_id=STUDY, baseline=v6.VERSION, source_run=SOURCE,
        baseline_sha256=sha(path), windows=windows, costs=costs, initial_equity=protocol['initial_equity'],
        parameters=dict(caps=CAPS, maker_offsets=OFFSETS, maker_reduction_fraction=MAKER_CUT, latency_ms=DELAY,
                        price_tick=str(TICK), gross_cap=v6.V5.PARAMETERS['opening_gross_cap']),
        data_visibility=dict(as_of=active['through_date'], contract_from=v6.V5.FIRST, hashes=evidence,
            inputs='沿用已冻结的两个信号、各自的减仓生命周期及真实合约分钟行情。'),
        execution='四小时顶背离和日线放量破位独立生效。两者并存取较低倍数。'
                  '真实合约 Maker 诊断按 SOXX 背离确认时半导体原库存减一成，以最后已结束的成交分钟收盘报价。'
                  '延后一分开始匹配。提交分钟首笔价可即时成交时视为被拒，严格越价按限价成交。未成交部分用共同开盘基准。'
                  '与原仓变化冲突的标的逐笔列出。假定越价可足额成交。'
                  '保留 SPY 按合约减仓日等量减少半导体开盘名义做单日归因。对照假定开盘减 SPY 且收盘恢复，比较价差、资金费和双边费用。',
        scoring='组合用原 V6 四成本复利账本，单独核对2024起窗口和真实合约回撤。'
                '两项执行研究报告同一事件下的收益差和费用，作为单日或开盘前诊断。'))
    digest = sha(folder/'protocol.json')
    print('RUN', folder, flush=True)
    try:
        bundle = v6.load_bundle()
        days, previous = bundle['sample'], bundle['previous']
        times = divergence_times(evidence, bundle['end'])
        classified = [d for i,d in enumerate(days) if previous[d] in times and (i==0 or previous[days[i-1]] not in times)]
        assert classified == reference['warning_dates']['sip_div']
        events = sorted(reference['event_study']['full']['sip_div']['lead_by_event'])
        # Use all threshold-crossing dates in the sealed preceding research, not just matched events.
        _, _, persistence, _ = bound(root, four.SOURCE)
        assert set(events)<=set(persistence['drawdown_dates'])
        events = persistence['drawdown_dates']
        data, maker, semi = {}, {}, {}
        for cost, terms in costs.items():
            base, _, rows, orders, plans, short, _ = v6.replay(bundle, v6.scenario_inputs(bundle,cost))
            known = reference['scenarios'][cost]
            assert prior.score_replay(base['ledger'], windows)==known['v6']['metrics']
            caps = {case:caps_at_open(days,known[case]['changes'],cap) for case,cap in CAPS.items()}
            combined = {day:min(calendar.get(day,1.) for calendar in caps.values())
                        for day in set().union(*(calendar.keys() for calendar in caps.values()))}
            data[cost] = {'v6':known['v6']}
            for case, limits in {**caps,'combined':combined}.items():
                targets,_ = four.previous.overlay(days,previous,plans,limits,{})
                book = v6.V5.capped_replay(days,rows,targets,gross_cap=v6.V5.PARAMETERS['opening_gross_cap'],
                    trade_fee=terms['external_trade_fee'],borrow_rate=terms['external_borrow'])
                if book['status']!='ok':
                    raise ValueError(f'Invalid replay {cost}/{case}')
                numbers = prior.score_replay(book['ledger'],windows)
                if case in CAPS:
                    assert numbers==known[case]['metrics']
                data[cost][case] = dict(metrics=numbers, coverage=four.previous.coverage(book['ledger'],base['ledger'],events,windows),
                                        costs=book['costs'])
            within = [d for d in sorted(combined) if windows['native'][0]<=d<=windows['native'][1]]
            maker[cost] = maker_diagnostic(bundle,base,rows,orders,short,reference,times,terms['external_trade_fee'])
            semi[cost] = semi_diagnostic(bundle,base,book,rows,within,terms['external_trade_fee'])
            print('DONE',cost,flush=True)
        publish(folder,digest,windows,data,maker,semi)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=digest,error=type(exc).__name__,detail=str(exc)))
        raise
    print('COMPLETE',folder,flush=True)


def publish(folder,digest,windows,data,maker,semi):
    save(folder,'results.json',dict(strategy_id=STUDY,protocol_sha256=digest,baselines_verified=True,
        windows=windows,scenarios=data,maker=maker,semi_only=semi))
    names = ('原 V6','四小时顶背离','日线放量破位','独立触发组合')
    lines = ['# V6 独立逃顶组合与减仓执行', '',
             '|方案|全期年化|全期 Calmar|2024 年起 Calmar|合约收益|合约回撤|合约回撤日覆盖|',
             '|---|---:|---:|---:|---:|---:|---:|']
    for label,row in zip(names,data['main'].values(),strict=True):
        f,h,n = (row['metrics'][k] for k in ('full','holdout','native'))
        c = row['coverage']['native']
        lines.append(f'|{label}|{f["cagr"]:.2%}|{f["calmar"]:.2f}|{h["calmar"]:.2f}|'
                     f'{n["return_in_window"]:.2%}|{n["drawdown"]:.2%}|{len(c["covered_drawdowns"])}/{c["drawdowns_in_window"]}|')
    lines.extend(['', '|Maker 偏移|压力开盘前模拟成交|未成交名义比例|相对统一开盘处理的收益差|',
                  '|---|---:|---:|---:|'])
    for r in maker['stress']['summary']:
        total = r['early_notional']+r['pending_notional']
        pending = f'{r["pending_notional"]/total:.1%}' if total else '—'
        lines.append(f'|{r["offset"]:.2%}|{r["fills"]}/{r["orders"]}|{pending}|{r["sum_pnl_delta"]:+.3%}|')
    spy = semi['stress']
    lines.extend(['', f'压力合约窗中 {spy["capped_days"]} 个减仓日与 {spy["sessions_with_spy"]} 个含 SPY 的减仓日。'
                  f'保留 SPY 的单日归因收益差合计为 {spy["sum_net_delta"]:+.3%}。'])
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))


if __name__=='__main__':
    run()
