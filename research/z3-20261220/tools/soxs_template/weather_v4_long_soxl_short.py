"""Compare a temporary SOXL short in the V4 long sleeves and two SOXS-cover entry variants."""
from datetime import date, datetime
from itertools import product
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_independent_v4 as v4
from . import weather_v3_capped_account as cap, weather_v3_capped_overnight as overnight
from . import weather_v3_capped_scores as scoring, weather_v3_leverage_inputs as exposure
from . import weather_v3_capped_range_audit as range_audit
from . import weather_v3_timed_leverage as v3_study
from .backtest_catalog import read_json
from .current_independent_monitor import load_active
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


V3 = v4.v3
ROOT = V3.v2.three.ROOT
GAUGES = ('SOXX', 'XSD', 'SMH')
SLEEVES = V3.parent.two.GAUGES
MODES = ('idle', 'own_cover', 'main_cover')
GATES = ('bear10', 'bear10_confirm2', 'break20')
SIZES = (.10, .25, .40)
STOPS = ('none', 'trail15', 'fixed12')
HARD_LIMIT = v4.PARAMETERS['gross_audit_limit']


def market_signals(bundle):
    prices = {a: [bundle['market'][a][d]['close'] for d in bundle['days']] for a in GAUGES}
    flags = {}
    last_bear = False
    for i, day in enumerate(bundle['days']):
        if i < 199:
            continue
        bear, weak, breakdown = set(), set(), False
        for asset, path in prices.items():
            close = path[i]
            drop = close / max(path[i-19:i+1])
            if close < math.fsum(path[i-199:i+1])/200 and drop <= .90:
                bear.add(asset)
            if close < math.fsum(path[i-49:i+1])/50 and drop <= .92:
                weak.add(asset)
            if asset == 'SOXX':
                breakdown = close < min(path[i-20:i])
        bear = len(bear) >= 2 and 'SOXX' in bear
        weak = len(weak) >= 2 and 'SOXX' in weak
        flags[day] = dict(bear10=(bear, bear), bear10_confirm2=(bear and last_bear, bear),
                          break20=(weak and breakdown, weak), any=(True, True))
        last_bear = bear
    return flags


def grid():
    return {f'{mode}_{gate}_{round(size*100)}_{stop}': (mode, gate, size, stop)
            for mode, gate, size, stop in product(MODES, GATES, SIZES, STOPS)} | {
            f'{mode}_untimed': (mode, 'any', .25, 'trail15') for mode in MODES[1:]}


def main_cover_budgets(days, bundle, inputs, market):
    """Released notional of a matching original short sleeve per unit of the original long sleeve."""
    result = {}
    first = V3.full.FIRST
    for i, sleeve in enumerate(SLEEVES):
        native, seed_native = exposure.normalized_account(inputs['accounts'][sleeve], days[0])
        proxy, seed_proxy = exposure.normalized_account(inputs['short'][sleeve], days[0])
        released = {}
        for day in days:
            parts = market[day]['units_after_transfers']
            prior = bundle['previous'][day]
            if day >= first:
                row = native[day]
                size = (row['pre_notional']-row['post_notional'])/seed_native
            else:
                units = proxy[prior]['short_shares']-proxy[day]['short_shares']
                size = units*bundle['etf_soxs'][day]['open']/seed_proxy
            released[day] = max(0., size)*parts[i]/parts[i+2] if parts[i+2] else 0.
        result[sleeve] = released
    return result


def sleeve_replay(days, previous, original, no_long_soxl, release, gauge, specification, signals, feed, costs):
    mode, gate, size, stop = specification
    prices, trades, funding, distributions = feed
    slip, fee, borrow = costs
    units, cash, quantity, anchor, entry_value = 1., 0., 0., 0., 0.
    blocked = pending_stop = False
    rows, fills = dict(original), []
    for day in days:
        prior = previous[day]
        row, bar = original[day], prices[day]
        opening, high, close = (bar[k] for k in ('open','high','close'))
        if quantity:
            if day in funding:
                cash += quantity*funding[day][0]
            else:
                elapsed = (date.fromisoformat(day)-date.fromisoformat(prior)).days
                cash -= quantity*(prices[prior]['close']*borrow*elapsed/365.25+distributions.get(day, 0.))
        opening_equity = units*row['before_open']+cash-quantity*opening
        pre_notional = units*row['pre_notional']+quantity*opening
        entry, hold = signals[prior][gate]
        idle = row['asset'] is None and no_long_soxl[day]
        if not (idle and hold):
            blocked = False
        if quantity and (pending_stop or not (idle and hold)):
            fill_price = trades.get(day, opening)*(1+slip)
            trade_fee = quantity*fill_price*fee
            cash -= quantity*fill_price+trade_fee
            fills.append(dict(date=day, signal_date=prior, side='cover', quantity=quantity, price=fill_price,
                fee=trade_fee, pnl=cash, pnl_on_entry=cash/entry_value,
                reason='stop' if pending_stop else 'v4_position' if not idle else 'signal_cleared'))
            units += cash/row['before_open']
            cash, quantity = 0., 0.
            blocked = idle and hold
        if not quantity and idle and entry and not blocked:
            # Cover entries must come from an original trade observable at this open.
            released = (row['pre_notional'] if original.get(prior, {}).get('asset') == gauge else 0.
                       ) if mode == 'own_cover' else release[day]
            budget = size*units*row['nav']  # No original position after opening, so this NAV is already known.
            if mode != 'idle':
                budget = min(budget, released*units)
            if budget > 1e-12:
                fill_price = trades.get(day, opening)*(1-slip)
                quantity = budget/max(opening, fill_price)
                entry_value = quantity*fill_price
                trade_fee = entry_value*fee
                cash += entry_value-trade_fee
                anchor = fill_price
                fills.append(dict(date=day, signal_date=prior, side='short', quantity=quantity, price=fill_price,
                                  fee=trade_fee, entry_notional=entry_value, released=released*units))
        if quantity:
            credit = quantity*funding.get(day, (0.,0.))[1]
            nav = units*row['nav']+cash+credit-quantity*close
            low = units*row['low_nav']+cash+min(0., credit)-quantity*high
            cash += credit
            result = dict(row, nav=nav, low_nav=low, before_open=opening_equity, pre_notional=pre_notional,
                          asset='SOXL', quantity=-quantity, fund_during=-credit)
            if stop == 'trail15':
                anchor = min(anchor, close)
            pending_stop = stop != 'none' and close/anchor >= (1.15 if stop == 'trail15' else 1.12)
        else:
            result = dict(row, nav=units*row['nav'], low_nav=units*row['low_nav'], before_open=opening_equity,
                          pre_notional=pre_notional, quantity=units*row['quantity'],
                          fund_during=units*row['fund_during'])
            pending_stop = False
        if min(result['nav'], result['low_nav'], opening_equity, units) <= 0:
            raise ValueError(f'SOXL_SLEEVE_EQUITY:{gauge}:{day}')
        rows[day] = result
    return rows, fills, dict(open_quantity=quantity, stop_pending=pending_stop, wait_after_exit=blocked)


def replay(bundle, inputs, base_targets, signals, specification, release, feed, costs):
    days = bundle['sample']
    longs = inputs['new_long']
    no_long_soxl = {d:all(longs[g]['ledger'][d]['asset'] != 'SOXL' for g in SLEEVES) for d in days}
    variants, fills, latest = {}, {}, {}
    for g in SLEEVES:
        rows, fills[g], latest[g] = sleeve_replay(days,bundle['previous'],longs[g]['ledger'],
            no_long_soxl,release[g],g,specification,signals,feed,costs['soxl'])
        variants[g] = {**longs[g],'ledger':rows}
    alternate = {**inputs, 'new_long':{**longs, **variants}}
    market = cap.add_range_bounds(bundle,exposure.market_rows(bundle,alternate))
    book = cap.replay(days, market, base_targets, gross_cap=v4.PARAMETERS['open_gross_cap'], **costs['outer'])
    return book, market, fills, latest


def exposure_check(ledger, market, marks):
    max_gross, unresolved, refined = 0., [], {}
    for r in ledger:
        upper, day = r['gross_intraday_upper'], r['date']
        if upper > HARD_LIMIT and day < V3.full.FIRST:
            bars = {a:{k:series[day][k] for k in ('open','high','low','close')} for a,series in marks.items()}
            result = range_audit.corner_bounds(r,market[day],bars)
            refined[day] = result['upper']
            upper = min(upper,result['upper'])
        worst = max(upper,r['gross_open_before'],r['gross_open'],r['gross_post_open'],r['gross_close'])
        max_gross = max(max_gross,worst)
        if worst > HARD_LIMIT+1e-10:
            unresolved.append(day)
    return dict(max_gross_upper=max_gross, unresolved=unresolved, refined=refined)


def activity(fills, start, end):
    all_fills = [f for events in fills.values() for f in events if start <= f['date'] <= end]
    starts = [f for f in all_fills if f['side']=='short']
    exits = [f for f in all_fills if f['side']=='cover']
    return dict(entry_days=sorted({f['date'] for f in starts}), entries=len(starts), closed=len(exits),
                stops=sum(f['reason']=='stop' for f in exits), worst_closed=min(
                    (f['pnl_on_entry'] for f in exits), default=None),
                closed_win_rate=sum(f['pnl']>0 for f in exits)/len(exits) if exits else None)


def check():
    days = ['2026-01-02','2026-01-05','2026-01-06','2026-01-07']
    previous = dict(zip(days[1:],days))
    g = SLEEVES[0]
    base = dict(nav=1.,low_nav=1.,before_open=1.,pre_notional=0.,asset=None,quantity=0.,fund_during=0.)
    original = {d:dict(base) for d in days}
    original[days[0]].update(asset=g,quantity=.01)
    original[days[1]]['pre_notional'] = .10
    signal = {d:{'any':(True,True)} for d in days}
    prices = {d:dict(open=a,high=max(a,b),close=b) for d,a,b in zip(days,(10.,10.,8.,11.),(10.,8.,10.,11.))}
    args = previous,original,dict.fromkeys(days,True),dict.fromkeys(days,0.),g,('own_cover','any',.40,'trail15'),signal,(
        prices,{}, {}, {}),(0.,0.,0.)
    rows, fills, _ = sleeve_replay(days[1:],*args)
    assert rows[days[1]]['quantity'] == -.01 and math.isclose(rows[days[1]]['nav'],1.02)
    assert [f['date'] for f in fills] == [days[1],days[-1]] and fills[-1]['reason']=='stop'
    assert math.isclose(rows[days[-1]]['nav'],.99)
    assert sleeve_replay(days[1:3],*args)[0][days[2]] == rows[days[2]]


def run():
    from .register_weather_independent_v4 import STUDY, AUDIT

    record, _, path = load_active(v4.ACTIVE, version=v4.VERSION)
    registered = read_json(Path(record['snapshot']).with_name('protocol.json'))
    reference = read_json(Path(record['ledger']))
    bundle = v4.load_bundle()
    train_bundle = {**bundle,'sample':[d for d in bundle['sample'] if d <= v3_study.CUTOFF]}
    days = bundle['sample']
    signals = market_signals(bundle)
    assert [days[0],days[-1]] == [record['from_date'],record['through_date']]
    nights, night_hashes = overnight.load(bundle)
    models, windows = grid(), registered['windows']
    folder = ROOT/'research'/datetime.now(UTC).strftime('weather_v4_long_soxl_short_%Y%m%dT%H%M%S_%fZ')
    hashes = {**record['inputs'], **record['evidence'], **night_hashes,
              str(path):sha(path), str(Path(__file__).resolve()):sha(__file__)}
    costs = {s:dict(outer=dict(trade_fee=c['external_trade_fee'],borrow_rate=c['external_borrow']),
                   soxl=(c['underlying'][1],V3.v2.base.SHORT_FEE,.10 if s=='stress' else .05),
                   proxy_dividends=c['underlying'][0]) for s,c in registered['costs'].items()}
    save(folder,'protocol.json',dict(strategy_id=record['id']+'-long-soxl-short', baseline=record['id'],
        baseline_sha256=sha(path), parameters=dict(base=record['parameters'], grid=models, gauges=GAUGES,
            arm_bear=(200,20,.10), arm_break=(50,20,.08), stops=dict(fixed12=.12,trail15=.15)),
        source_runs=[STUDY,AUDIT], data_visibility=dict(as_of=days[-1],native_from=V3.full.FIRST,hashes=hashes),
        initial_equity=1., windows=windows, costs=costs,
        execution='前收盘信号、次开盘成交。SOXX及至少一尺低于各自MA200且较20日高点下跌10%，比较单日和连续两日确认；'
        '短期破位用MA50及8%回撤，且SOXX跌破前20收盘最低。仅原长份在开盘原单成交后为现金时才可入场；'
        '若任一原长份持有SOXL多仓，停止SOXL空仓；复归原装、信号解除或收盘止损均于下一开盘退出；止损后同轮不再入场。'
        '比较空闲直接择时、本长份实际回补SOXS、同尺主空份实际回补SOXS三路径。回补照常执行，新增名义不超过实际释放的SOXS名义'
        '（主空份按未改原组合的相对单位计）。单次持有数量不逐日重设；盈亏回到本长份复利。'
        '原V4择时倍数冻结，并将170%开盘上限施加于包含SOXL的组合。合约使用开盘成交、标记价及实际资金费，之前用实际ETF价格和借券成本代理。',
        scoring='2017–2023候选须四成本各至少10个独立入场日、全训练保守敞口上界不超200%。'
        '每类按四成本最小Calmar相较V4的增量排序，再按主成本增量和较小仓位；另记录四成本全胜且至少2个训练子段胜出的稳健者。'
        '冻结后回放2024年起及82个真实合约日，不重选；没有足够训练样本的组展示预定的单日10%确认、25%预算、15%移动止损。'
        '两组回补路径另报非技术择时对照。'))
    print('RUN',folder,flush=True)
    try:
        check()
        verify_hashes(hashes)
        marks = {'SOXS':bundle['etf_soxs'],'SOXL':bundle['etf_soxl'],'SPY':bundle['market']['SPY']}
        soxl_marks = {**marks['SOXL'],**bundle['native_marks']['SOXL']}
        market_by_scenario, train = {}, {}
        admissible = set(models)
        for s, terms in costs.items():
            inputs = v4.scenario_inputs(bundle,s)
            baseline_market = cap.add_range_bounds(bundle,exposure.market_rows(bundle,inputs))
            targets = v4.rules.targets(days,baseline_market,bundle,inputs)[v4.PARAMETERS['rule']]
            base = cap.replay(days,baseline_market,targets,gross_cap=v4.PARAMETERS['open_gross_cap'],**terms['outer'])
            assert v3_study.metrics(base['ledger'],windows) == record['scenarios'][s]
            if s == 'main':
                assert base == reference
            release = main_cover_budgets(days,bundle,inputs,baseline_market)
            feed = soxl_marks,bundle['native_trades']['SOXL'],bundle['native_funding']['SOXL'],(
                bundle['etf_dividends']['SOXL'] if terms['proxy_dividends'] else {})
            market_by_scenario[s] = inputs, targets, release, feed, terms, baseline_market, base
            train[s] = {'base':dict(metrics=scoring.training_metrics(base['ledger']))}
            for name, spec in models.items():
                book, market, fills, _ = replay(train_bundle,inputs,targets,signals,spec,release,feed,terms)
                if book['status'] != 'ok':
                    train[s][name] = dict(failure=book['failure'])
                    admissible.discard(name)
                    continue
                risk = exposure_check(book['ledger'],market,marks)
                active = activity(fills,*windows['train'])
                train[s][name] = dict(metrics=scoring.training_metrics(book['ledger']),risk=risk,activity=active)
                if len(active['entry_days'])<10 or risk['unresolved']:
                    admissible.discard(name)
            print('TRAIN',s,flush=True)
        diagnostics = {}
        for name in admissible:
            gains = {s:p[name]['metrics']['train']['calmar']-p['base']['metrics']['train']['calmar']
                     for s,p in train.items()}
            main = train['main']
            folds = sum(main[name]['metrics'][w]['calmar']>main['base']['metrics'][w]['calmar'] for w in scoring.FOLDS)
            diagnostics[name] = dict(by_cost=gains, worst=min(gains.values()), main=gains['main'],fold_wins=folds)
        ranked = sorted(diagnostics,key=lambda n:(-diagnostics[n]['worst'],-diagnostics[n]['main'],models[n][2],n))
        robust = [n for n in ranked if diagnostics[n]['worst']>0 and diagnostics[n]['fold_wins']>=2
                  and models[n][1]!='any']
        timed = {mode:next((n for n in ranked if models[n][0]==mode and models[n][1]!='any'),None) for mode in MODES}
        winners = dict(best=next((n for n in ranked if models[n][1]!='any'),None), robust=robust[:1], by_mode=timed)
        names = list(dict.fromkeys([*(timed[mode] or f'{mode}_bear10_25_trail15' for mode in MODES),
                                    *robust[:1],'own_cover_untimed','main_cover_untimed']))
        save(folder,'selection.json',dict(winners=winners,eligible=len(admissible),diagnostics=diagnostics))
        results, files = {}, {}
        for s,(inputs,targets,release,feed,terms,base_market,base) in market_by_scenario.items():
            results[s] = {}
            for name in ('base',*names):
                if name == 'base':
                    book, market, fills, latest = base, base_market, {}, {}
                else:
                    book, market, fills, latest = replay(bundle,inputs,targets,signals,models[name],release,feed,terms)
                    if book['status'] != 'ok':
                        results[s][name] = dict(failure=book['failure'])
                        continue
                    prefix = replay(train_bundle,inputs,targets,signals,models[name],release,feed,terms)[0]
                    assert prefix['ledger']==book['ledger'][:len(train_bundle['sample'])]
                ledger = book['ledger']
                result = dict(metrics=v3_study.metrics(ledger,windows),closed_market=overnight.audit(nights,market,book),
                    latest=latest, risk=exposure_check(ledger,market,marks),
                    activity={w:activity(fills,*windows[w]) for w in ('full','train','holdout','native','recent')})
                if name != 'base':
                    result['last_signal'] = dict(zip(('entry','hold'),signals[days[-1]][models[name][1]]))
                results[s][name]=result
                if s=='main' and name!='base':
                    file = folder/f'{name}_fills.json'
                    save(folder,file.name,fills)
                    files[file.name] = sha(file)
            print('VALIDATE',s,flush=True)
        write_report(folder,results,winners)
        save(folder,'results.json',dict(protocol_sha256=sha(folder/'protocol.json'), tested=len(models),
             scores=diagnostics, eligible=len(admissible), selection=winners,
             selection_sha256=sha(folder/'selection.json'), fills_hashes=files, results=results, training=train))
        print('COMPLETE',folder,flush=True)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=sha(folder/'protocol.json'),
                                             error=type(exc).__name__,detail=str(exc)))
        raise


def write_report(folder, results, winners):
    lines = ['# 半导体 V4 长腿择时做空 SOXL','',
             f"训练期最优 {winners['best']}。稳健首选 {winners['robust']}。", '',
             '|成本|方案|全期年化|全期回撤|全期 Calmar|2024 年起 Calmar|合约收益|合约回撤|合约入场日|',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for scenario, rows in results.items():
        for name, result in rows.items():
            if 'failure' in result:
                continue
            m, entries = result['metrics'],result['activity']['native']['entry_days']
            lines.append(f"|{scenario}|{name}|{m['full']['cagr']:.2%}|{m['full']['drawdown']:.2%}|"
                         f"{m['full']['calmar']:.3f}|{m['holdout']['calmar']:.3f}|"
                         f"{m['native']['return_in_window']:.2%}|{m['native']['drawdown']:.2%}|{len(entries)}|")
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode())


if __name__=='__main__':
    run()
