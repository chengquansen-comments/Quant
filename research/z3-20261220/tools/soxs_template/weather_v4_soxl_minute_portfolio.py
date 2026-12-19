"""Replay native SOXL stop fills inside the V4 portfolio and its sleeve transfers."""
from datetime import date, datetime
import inspect
import math
from pathlib import Path

import numpy as np

from tools.data_center.storage import UTC, atomic_write
from . import weather_v4_soxl_minute_stop_audit as audit
from .weather_v4_soxl_exit_study import BASELINE, first, switch, v4
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant

MINUTE = audit.trades.MINUTE
NATIVE = first.V3.full.FIRST
SIZE = .25
DELAYS = (1, 3)


def scan(bars, start, end, threshold, delay, pending=None, *, include_end_fill=False):
    """Use completed marks for the trigger and the first subsequent traded minute for execution."""
    triggered = pending
    for stamp in range(start, end, MINUTE):
        quote = bars[stamp]
        if triggered is None and quote['mark_high'] >= threshold:
            triggered = stamp
        if triggered is not None and stamp >= triggered + delay*MINUTE and quote['trades'] > 0:
            return triggered, stamp
    if (include_end_fill and triggered is not None and end >= triggered + delay*MINUTE
            and bars[end]['trades'] > 0):
        return triggered, end
    return triggered, None


def native_credit(events, quantity, fill_time=None):
    positions = [quantity*amount for stamp, amount in events if fill_time is None or stamp < fill_time]
    return math.fsum(positions), math.fsum(min(0., amount) for amount in positions)


def simulate_sleeve(days, previous, original, no_long_soxl, release, feed, clock, delay, costs):
    prices, trades, funding, distributions = feed
    calendar, bars, funding_events = clock
    slip, fee, borrow = costs
    units, cash, quantity, entry_price, entry_value = 1., 0., 0., 0., 0.
    blocked = close_stop = live_stop = False
    pending = None
    rows, fills = dict(original), []

    def cover(day, signal_day, reason, raw_price, stamp=None, trigger=None):
        price = raw_price*(1+slip)
        fee_paid = quantity*price*fee
        pnl = cash-(quantity*price+fee_paid)
        trade = dict(date=day, signal_date=signal_day, side='cover', quantity=quantity,
                     price=price, fee=fee_paid, pnl=pnl, pnl_on_entry=pnl/entry_value, reason=reason)
        if stamp is not None:
            trade.update(timestamp=stamp, trigger=trigger)
        fills.append(trade)
        return pnl, trade

    for day in days:
        prior = previous[day]
        row, bar = original[day], prices[day]
        opening, high, close = (bar[k] for k in ('open','high','close'))
        idle = row['asset'] is None and no_long_soxl[day]
        if not idle:
            blocked = False
        night_fill = None
        if quantity and live_stop:
            start, finish = calendar[prior][1], calendar[day][0]
            pending, night_time = scan(bars,start,finish,entry_price*(1+audit.LIMIT),delay,pending,
                                       include_end_fill=True)
            cash += native_credit(funding_events[day][0],quantity,night_time)[0]
            if night_time is not None:
                pnl, night_fill = cover(day,prior,'minute_stop',bars[night_time]['open'],night_time,pending)
                units += pnl/row['before_open']
                cash = quantity = 0.
                pending = None
                close_stop = live_stop = False
                blocked = idle
        elif quantity:
            if day in funding:
                cash += quantity*funding[day][0]
            else:
                elapsed = (date.fromisoformat(day)-date.fromisoformat(prior)).days
                cash -= quantity*(prices[prior]['close']*borrow*elapsed/365.25+distributions.get(day,0.))
        opening_equity = units*row['before_open']+cash-quantity*opening
        pre_notional = units*row['pre_notional']+quantity*opening
        if quantity and (close_stop or not idle):
            pnl, _ = cover(day,prior,'stop' if close_stop else 'v4_position',trades.get(day,opening))
            units += pnl/row['before_open']
            cash = quantity = 0.
            pending = None
            close_stop = live_stop = False
            blocked = idle
        if not quantity and idle and not blocked:
            budget = min(SIZE*units*row['nav'],release[day]*units)
            if budget > 1e-12:
                entry_price = trades.get(day,opening)*(1-slip)
                quantity = budget/max(opening,entry_price)
                entry_value = quantity*entry_price
                trade_fee = entry_value*fee
                cash += entry_value-trade_fee
                live_stop = day >= NATIVE and delay is not None
                fills.append(dict(date=day,signal_date=prior,side='short',quantity=quantity,price=entry_price,
                                  fee=trade_fee,entry_notional=entry_value,released=release[day]*units))
        regular_fill = None
        if quantity and live_stop:
            start, finish = calendar[day]
            pending, execution = scan(bars,start,finish,entry_price*(1+audit.LIMIT),delay,pending)
            if execution is not None:
                credit, adverse_funding = native_credit(funding_events[day][1],quantity,execution)
                after_open = units*row['nav']+cash-quantity*opening
                adverse_price = max(bars[t]['mark_high'] for t in range(start,execution+MINUTE,MINUTE))
                adverse_equity = units*row['low_nav']+cash+adverse_funding-quantity*adverse_price
                cash += credit
                pnl, regular_fill = cover(day,prior,'minute_stop',bars[execution]['open'],execution,pending)
                post_open_position = ('SOXL',-quantity)
                units += pnl/row['nav']
                cash = quantity = 0.
                pending = None
                close_stop = live_stop = False
                blocked = True
        if regular_fill is not None:
            nav = units*row['nav']
            result = dict(row,nav=nav,low_nav=min(adverse_equity,nav),before_open=opening_equity,
                          pre_notional=pre_notional,asset=None,quantity=0.,fund_during=0.,
                          after_open_equity=after_open,post_open_position=post_open_position)
        elif quantity:
            credit = quantity*funding.get(day,(0.,0.))[1]
            nav = units*row['nav']+cash+credit-quantity*close
            low = units*row['low_nav']+cash+min(0.,credit)-quantity*high
            cash += credit
            result = dict(row,nav=nav,low_nav=low,before_open=opening_equity,pre_notional=pre_notional,
                          asset='SOXL',quantity=-quantity,fund_during=-credit)
            close_stop = not live_stop and close/entry_price >= 1+audit.LIMIT
        else:
            result = dict(row,nav=units*row['nav'],low_nav=units*row['low_nav'],before_open=opening_equity,
                          pre_notional=pre_notional,quantity=units*row['quantity'],
                          fund_during=units*row['fund_during'])
        if night_fill is not None:
            result['overnight_cover'] = night_fill
        if min(result['nav'],result['low_nav'],opening_equity,units)<=0:
            raise ValueError(f'Nonpositive SOXL sleeve equity {day}')
        rows[day] = result
    return rows, fills


def market_inventory():
    """Use separate opening and closing inventories in the existing V3 portfolio trace."""
    original = first.exposure.market_rows
    source = inspect.getsource(original)
    changed = source
    for before, after in (
        ('pre, post, after_trades = [], [], []','pre, post, closed, after_trades = [], [], [], []'),
        ("post.append(('SOXS', final))","post.append(('SOXS', final))\n            closed.append(('SOXS', final))"),
        ('pre.append(long_position(before, s))','pre.append(long_position(None if shadow.get("overnight_cover") else before, s))'),
        ('            post.append((asset, quantity))','            closed.append((asset, quantity))\n'
         '            post.append(shadow.get("post_open_position", (asset, quantity)))'),
        ('            after_trades.append(equity)\n        for sleeve',
         '            after_trades.append(shadow.get("after_open_equity", equity))\n        for sleeve'),
        ("exposure(post, new, marks, day, 'close')","exposure(closed, new, marks, day, 'close')"),
    ):
        assert changed.count(before)==1,before
        changed = changed.replace(before,after)
    return local_variant(original,source,changed)


def session_bounds(bundle, market):
    return local_variant(first.cap.add_range_bounds,'for s, q in quantities.items())',
                         '''for s, q in row['post_open_signed_quantity' if field=='open' else
                                             'close_signed_quantity'].items())''')(bundle,market)


def replay(bundle, inputs, plans, targets, feed, clock, delay, costs):
    days, longs = bundle['sample'], inputs['new_long']
    no_long_soxl = {d:all(longs[g]['ledger'][d]['asset']!='SOXL' for g in first.SLEEVES) for d in days}
    variants, fills = {}, {}
    for gauge in first.SLEEVES:
        rows, fills[gauge] = simulate_sleeve(days,bundle['previous'],longs[gauge]['ledger'],no_long_soxl,
                                             plans[gauge],feed,clock,delay,costs['soxl'])
        variants[gauge] = {**longs[gauge],'ledger':rows}
    alt = {**inputs,'new_long':{**longs,**variants}}
    market = session_bounds(bundle,market_inventory()(bundle,alt))
    night_fills = {}
    for day in days:
        for i,gauge in enumerate(first.SLEEVES,2):
            event = variants[gauge]['ledger'][day].get('overnight_cover')
            if event is not None:
                quantity = event['quantity']*market[day]['units_open'][i]
                night_fills.setdefault(day,[]).append((event['timestamp'],quantity,event['price'],
                                                       event['fee']/event['quantity']))
    book = first.cap.replay(days,market,targets,gross_cap=v4.PARAMETERS['open_gross_cap'],**costs['outer'])
    return book,market,fills,night_fills


def overnight_exit_bound(night, prior, current, close_quantities, open_quantities, exits):
    """Reconcile cash and remaining inventory through a night with buybacks."""
    units, n = prior['units'], night['minutes']
    equity = prior['nav']-current['borrow_cost']
    low_nav = np.full(n,equity)
    gross, flows, debits = np.zeros(n),np.zeros(n),np.zeros(n)
    for asset, base_qty in close_quantities.items():
        qty = units*base_qty
        covers = [(ts,units*q,price+fee) for ts,q,price,fee in exits] if asset=='SOXL' else []
        if not math.isclose(base_qty+math.fsum(q for _,q,_,_ in exits if asset=='SOXL'),
                            open_quantities[asset],abs_tol=1e-11,rel_tol=1e-10):
            raise ValueError(f'Overnight inventory mismatch {asset}')
        high = night['marks'][asset][:,2]
        adverse = night['marks'][asset][:,1] if qty > 0 else high
        closing = night['close_marks'][asset]
        opening = night['open_marks'][asset]
        low_nav += qty*(adverse-closing)
        gross += abs(qty)*high
        equity += qty*(opening-closing)
        for stamp, shares, paid in covers:
            i = (stamp-night['start'])//MINUTE
            if not 0<=i<=n or qty>=0:
                raise ValueError('Invalid overnight SOXL cover')
            if i<n:
                low_nav[i] += min(0.,shares*(adverse[i]-paid))
                low_nav[i+1:] += shares*(adverse[i+1:]-paid)
                gross[i+1:] -= shares*high[i+1:]
            equity += shares*(opening-paid)
        for stamp, amount in night['funding'][asset]:
            settled_qty = qty+math.fsum(shares for ts,shares,_ in covers if ts<=stamp)
            i = (stamp-night['start'])//MINUTE
            flow = -settled_qty*amount
            flows[i] += flow
            debits[i] += min(0.,flow)
            equity += flow
    error = abs(equity/current['before_open']-1.)
    low_nav += np.cumsum(flows)-flows+debits
    if error>1e-9 or np.any(low_nav<=0):
        raise ValueError(f'Overnight SOXL net asset value reconciliation {error}')
    bounds = gross/low_nav
    i = int(np.argmax(bounds))
    return float(bounds[i]),audit.utc(night['start']+i*MINUTE),error


def overnight_check(nights, market, book, exits):
    summary = first.overnight.audit({d:n for d,n in nights.items() if d not in exits},market,book)
    rows = {r['date']:r for r in book['ledger']}
    for day, covers in exits.items():
        night = nights[day]
        prev = night['previous']
        peak, stamp, error = overnight_exit_bound(night,rows[prev],rows[day],
            market[prev]['close_signed_quantity'],market[day]['open_signed_quantity'],covers)
        summary['max_open_reconcile_fraction'] = max(summary['max_open_reconcile_fraction'],error)
        summary['days'] += 1
        summary['minutes'] += night['minutes']
        summary['weekends'] += int((date.fromisoformat(day)-date.fromisoformat(prev)).days>=3)
        summary['days_over'] += int(peak>first.HARD_LIMIT+1e-10)
        if peak>summary['peak']:
            summary.update(peak=peak,date=day,peak_utc=stamp)
    return summary


def load_clock(bundle, funding_path):
    calendar = first.overnight.schedule(first.overnight.PREVIOUS,bundle['end'])
    quotes, evidence = audit.minute_quotes(NATIVE,bundle['end'])
    start, finish = calendar[NATIVE][0],calendar[bundle['end']][1]
    for time in range(start,finish,MINUTE):
        if time not in quotes or 'mark_high' not in quotes[time]:
            raise ValueError(f'Missing continuous SOXL minute {audit.utc(time)}')
    rows = read_json(funding_path)
    stream = [(r['funding_time'],float(r['rate'])*float(r['settlement_mark'])) for r in rows]
    if any(r['symbol']!='SOXLUSDT' for r in rows) or [t for t,_ in stream]!=sorted({t for t,_ in stream}):
        raise ValueError('Invalid SOXL funding stream')
    buckets = {}
    prev = first.overnight.PREVIOUS
    for day,(opening,closing) in list(calendar.items())[1:]:
        if not math.isclose(quotes[opening]['open'],bundle['native_trades']['SOXL'][day],rel_tol=1e-12):
            raise ValueError(f'Mismatched SOXL open {day}')
        high = max(quotes[t]['mark_high'] for t in range(opening,closing,MINUTE))
        if high!=bundle['native_marks']['SOXL'][day]['high']:
            raise ValueError(f'Mismatched SOXL daily mark high {day}')
        gifts = ([r for r in stream if calendar[prev][1]<=r[0]<opening],
                 [r for r in stream if opening<=r[0]<closing])
        official = bundle['native_funding']['SOXL'][day]
        if not all(math.isclose(math.fsum(a for _,a in sl),b,abs_tol=1e-12)
                   for sl,b in zip(gifts,official,strict=True)):
            raise ValueError(f'Mismatched SOXL funding {day}')
        buckets[day] = gifts
        prev = day
    return (calendar,quotes,buckets),evidence


def check():
    normal = {'mark_high':10.,'trades':1}
    marks = {i*MINUTE:dict(normal) for i in range(5)}
    marks[MINUTE]['mark_high'] = 12.
    marks[MINUTE*2]['trades'] = 0
    triggered,execution = scan(marks,0,MINUTE*3,11.2,1)
    assert (triggered,execution)==(MINUTE,None)
    assert scan(marks,MINUTE*3,MINUTE*5,11.2,1,triggered)==(MINUTE,3*MINUTE)
    assert scan(marks,0,MINUTE*3,11.2,1,include_end_fill=True)==(MINUTE,3*MINUTE)
    assert native_credit([(MINUTE,.2),(2*MINUTE,-.1),(3*MINUTE,.4)],2.,3*MINUTE)==(.2,-.2)
    night = dict(minutes=3,start=0,close_marks={'SOXL':10.},open_marks={'SOXL':15.},
                 marks={'SOXL':np.array([[10.,9.,11.,11.],[11.,10.,14.,13.],[13.,12.,15.,15.]])},
                 funding={'SOXL':[(0,1.),(MINUTE,8.)]})
    prior = dict(nav=100.,units=1.)
    current = dict(before_open=97.,borrow_cost=1.)
    peak, stamp, error = overnight_exit_bound(night,prior,current,{'SOXL':-1.},{'SOXL':0.},
                                                [(MINUTE,1.,12.,1.)])
    assert peak>0 and stamp==audit.utc(MINUTE) and math.isclose(error,0.,abs_tol=1e-12)


def run():
    root = first.ROOT
    prior_folder = root/'research'/audit.SOURCE
    binding = read_json(root/'backtest_catalog'/audit.SOURCE/'backtest_record.json')
    hashes = {str(prior_folder/k):v for k,v in binding['artifacts_sha256'].items()}
    verify_hashes(hashes)
    source, previous = (read_json(prior_folder/k) for k in ('protocol.json','results.json'))
    assert previous['protocol_sha256']==hashes[str(prior_folder/'protocol.json')]
    hashes.update(source['data_visibility']['hashes'])
    reference_file = prior_folder/f'{BASELINE}_fills.json'
    hashes[str(reference_file)] = previous['fills_hashes'][reference_file.name]
    record,_,record_path = first.load_active(v4.ACTIVE,version=v4.VERSION)
    assert sha(record_path)==source['baseline_sha256']
    verify_hashes(hashes)
    bundle = v4.load_bundle()
    night, audited_hashes = first.overnight.load(bundle)
    funding = root/'research'/first.overnight.COHORT/'inputs'/'binance'/'SOXLUSDT_funding.json'
    clock, minute_hashes = load_clock(bundle,funding)
    hashes.update(audited_hashes)
    hashes.update(minute_hashes)
    hashes[str(Path(__file__).resolve())] = sha(__file__)
    folder = root/'research'/datetime.now(UTC).strftime('weather_v4_soxl_minute_portfolio_%Y%m%dT%H%M%S_%fZ')
    days,windows,costs = bundle['sample'],source['windows'],source['costs']
    verify_hashes(hashes)
    save(folder,'protocol.json',dict(strategy_id=record['id']+'-soxl-minute-stop',baseline=record['id'],
        baseline_sha256=sha(record_path),source_run=audit.SOURCE,windows=windows,costs=costs,initial_equity=1.,
        data_visibility=dict(as_of=days[-1],native_from=NATIVE,hashes=hashes),
        parameters=dict(variants=['v4','close12','minute1','minute3'],size=SIZE,stop=audit.LIMIT,latencies=DELAYS,
                        open_cap=v4.PARAMETERS['open_gross_cap'],risk_audit=first.HARD_LIMIT),
        execution='原切换规则在SOXS回补开盘释放名义后配置，最多本长份25%。SOXL在实际合约段新开的空仓，用全天连续分钟标记高价'
        '达到固定12%触发。第1或第3分钟起用首个有实际成交的分钟开价以及原滑点和手续费。'
        '触发后保留待成交状态，途经隔夜、周末和节假日。原策略开盘需要恢复时仍可退出。'
        '资金费取成交前已发生金额。夜间成交在下一开盘纳入净值，常规盘成交计入当晚收盘。'
        '此前ETF代理和转换日继承的空单沿用原收盘止损。成交假定一笔足额，未建模盘口深度和部分成交。',
        scoring='固定三条切换规则及原V4，不调参数。逐日复算长份资金、四份组合调资和外层上限。'
                '全期与四成本真实82日等窗比较净收益、收盘与常规盘保守回撤和Calmar；'
                '真实合约闭市时段单列敞口审计。全期早期利率、代理行情与原报告相同。'))
    print('RUN',folder,flush=True)
    try:
        check()
        marks = {'SOXS':bundle['etf_soxs'],'SOXL':bundle['etf_soxl'],'SPY':bundle['market']['SPY']}
        soxl = {**marks['SOXL'],**bundle['native_marks']['SOXL']}
        flags = first.market_signals(bundle)
        result, files = {}, {}
        proxy_count = sum(d<NATIVE for d in days)
        for scenario,terms in costs.items():
            inputs = v4.scenario_inputs(bundle,scenario)
            base_market = first.exposure.market_rows(bundle,inputs)
            targets = v4.rules.targets(days,base_market,bundle,inputs)[v4.PARAMETERS['rule']]
            plans = switch.opportunities(days,bundle['previous'],inputs['new_long'],flags,'any',0)
            feed = soxl,bundle['native_trades']['SOXL'],bundle['native_funding']['SOXL'],(
                bundle['etf_dividends']['SOXL'] if terms['proxy_dividends'] else {})
            base = v4.fixed_replay(bundle,inputs)
            base_metrics = first.v3_study.metrics(base['ledger'],windows)
            assert base_metrics==record['scenarios'][scenario]
            profiles = result[scenario] = {'v4':dict(metrics=base_metrics)}
            control = None
            for delay in (None,*DELAYS):
                label = f'minute{delay}' if delay else 'close12'
                book,market,fills,night_fills = replay(bundle,inputs,plans,targets,feed,clock,delay,terms)
                if book['status']!='ok':
                    raise ValueError(f'V4 replay failed in {scenario} {label}')
                ledger = book['ledger']
                metrics = first.v3_study.metrics(ledger,windows)
                if delay is None:
                    assert metrics==previous['results'][scenario][BASELINE]['metrics']
                    control = ledger
                    if scenario=='main':
                        assert fills==read_json(reference_file)
                else:
                    assert ledger[:proxy_count]==control[:proxy_count]
                    if scenario=='main':
                        cut = {**bundle,'sample':[d for d in days if d<='2026-09-04']}
                        prefix = replay(cut,inputs,plans,targets,feed,clock,delay,terms)[0]['ledger']
                        assert prefix==ledger[:len(prefix)]
                minute_events = [dict(gauge=g,**event) for g,series in fills.items()
                                 for event in series if 'timestamp' in event]
                profiles[label] = dict(metrics=metrics,risk=first.exposure_check(ledger,market,marks),
                    overnight=overnight_check(night,market,book,night_fills),
                    native_sessions=len(days)-proxy_count,
                    native_entries=first.activity(fills,*windows['native']),
                    minute_fills=minute_events, overnight_fills=sum(len(v) for v in night_fills.values()))
                if scenario in ('main','stress'):
                    evidence = folder/f'{scenario}_{label}_ledger.json'
                    save(folder,evidence.name,dict(daily=ledger,fills=fills))
                    files[evidence.name] = sha(evidence)
            print('VERIFY',scenario,flush=True)
        lines = ['# 半导体 V4 全天候 SOXL 止损组合回放','',
                 '|成本|方案|真实合约收益|最大收盘回撤|Calmar|常规盘回撤保守上界|全期 Calmar|分钟回补笔数|',
                 '|---|---|---:|---:|---:|---:|---:|---:|']
        for scenario,profiles in result.items():
            for label,item in profiles.items():
                row = item['metrics']['native']
                lines.append(f"|{scenario}|{label}|{row['return_in_window']:.2%}|{row['drawdown']:.2%}|"
                             f"{row['calmar']:.3f}|{row['intraday_bound_drawdown']:.2%}|"
                             f"{item['metrics']['full']['calmar']:.3f}|{len(item.get('minute_fills',[]))}|")
        atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode())
        save(folder,'results.json',dict(protocol_sha256=sha(folder/'protocol.json'),results=result,ledger_hashes=files))
        print('COMPLETE',folder,flush=True)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=sha(folder/'protocol.json'),
                                             error=type(exc).__name__,detail=str(exc)))
        raise


if __name__=='__main__':
    run()
