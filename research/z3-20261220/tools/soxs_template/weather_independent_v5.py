"""User-selected V5 research champion with a minute stop on the SOXL short switch."""
import math

from . import weather_independent_v4 as v4, weather_v4_soxl_minute_portfolio as minute


VERSION = 'soxs-soxl-independent-shared-soxx-low38-v5-soxl-switch25-stop12m1'
ACTIVE = v4.ACTIVE.with_name('active_independent_v5.json')
ROOT = minute.first.ROOT
WINDOW_END = '2026-11-20'
STOP = minute.audit.LIMIT
SIZE = minute.SIZE
DELAY = 1
COSTS = {
    name: dict(
        outer=dict(trade_fee=terms['external_trade_fee'], borrow_rate=terms['external_borrow']),
        proxy_dividends=terms['underlying'][0],
        soxl=[terms['underlying'][1], v4.v3.v2.base.SHORT_FEE, .10 if name=='stress' else .05])
    for name, terms in v4.PARAMETERS['costs'].items()
}
PARAMETERS = dict(parent_id=v4.VERSION, parent_parameters=v4.PARAMETERS,
    entry='own_long_sleeve_soxs_cover_to_cash_at_regular_open',
    maximum_sleeve_fraction=SIZE, maximum_released_nominal_fraction=1.,
    stop_fraction=STOP, stop_delay_minutes=DELAY, trigger='continuous_completed_minute_mark_high',
    fill='first_traded_minute_at_or_after_latency',
    native_from=minute.NATIVE, native_mode='new_entries_only',
    proxy_stop='closing_mark_next_regular_open', costs=COSTS)
FUNDING = ROOT/'research'/minute.first.overnight.COHORT/'inputs'/'binance'/'SOXLUSDT_funding.json'


def load_bundle():
    bundle = v4.load_bundle()
    if bundle['end'] != WINDOW_END:
        raise ValueError('Unexpected V5 frozen replay end date')
    clock, _ = minute.load_clock(bundle,FUNDING)
    return {**bundle,'v5_clock':clock}


def scenario_inputs(bundle, scenario):
    return v4.scenario_inputs(bundle,scenario)


def _configuration(bundle, inputs):
    days = bundle['sample']
    base = minute.first.exposure.market_rows(bundle,inputs)
    targets = v4.rules.targets(days,base,bundle,inputs)[v4.PARAMETERS['rule']]
    flags = minute.first.market_signals(bundle)
    plans = minute.switch.opportunities(days,bundle['previous'],inputs['new_long'],flags,'any',0)
    costs = COSTS[inputs['v4_scenario']]
    feed = ({**bundle['etf_soxl'],**bundle['native_marks']['SOXL']},
            bundle['native_trades']['SOXL'],bundle['native_funding']['SOXL'],
            bundle['etf_dividends']['SOXL'] if costs['proxy_dividends'] else {})
    return plans,targets,feed,costs


def replay(bundle, inputs):
    plans,targets,feed,costs = _configuration(bundle,inputs)
    return minute.replay(bundle,inputs,plans,targets,feed,bundle['v5_clock'],DELAY,costs)


def fixed_replay(bundle, inputs):
    return replay(bundle,inputs)[0]


def replay_with_snapshot(bundle, inputs):
    days = bundle['sample']
    day = days[-1]
    clock = bundle['v5_clock']
    plans,targets,feed,costs = _configuration(bundle,inputs)
    book,market,fills,night_fills = minute.replay(bundle,inputs,plans,targets,feed,clock,DELAY,costs)
    if book['status']!='ok':
        raise ValueError(f"V5 snapshot unavailable {book['failure']}")
    close, snapshot_market = book['ledger'][-1],market[day]
    base = v4.v3.fixed_replay(bundle,inputs)
    base_state = v4.v3.parent.snapshot(bundle,inputs,base)
    longs = inputs['new_long']
    no_long_soxl = {d:all(longs[g]['ledger'][d]['asset']!='SOXL' for g in minute.first.SLEEVES) for d in days}
    contract_marks = bundle['native_marks']
    sleeves = []
    for i,sleeve in enumerate(base_state['sleeves']):
        gauge = sleeve['gauge']
        unit_weight = snapshot_market['units_after_transfers'][i]*close['units']/close['nav']
        capital = snapshot_market['sleeve_nav'][i]*close['units']/close['nav']
        reserve = snapshot_market['reserves_after_transfers'][i]*close['units']/close['nav']
        intent = dict(sleeve['next_open'],scope='underlying_sleeve')
        held_stop = None
        if sleeve['leg']=='short':
            asset = 'SOXS'
            account,seed = minute.first.exposure.normalized_account(inputs['accounts'][gauge],days[0])
            quantity = -account[day]['post_notional']/seed/contract_marks[asset][day]['open']
            notional = quantity*contract_marks[asset][day]['close']*unit_weight
        else:
            rows,_ = minute.simulate_sleeve(days,bundle['previous'],longs[gauge]['ledger'],no_long_soxl,
                plans[gauge],feed,clock,DELAY,costs['soxl'])
            asset,quantity = minute.first.exposure.long_position(rows[day],gauge)
            notional = quantity*contract_marks[asset][day]['close']*unit_weight if asset else 0.
            if 'target_weight' in intent:
                intent['weight_basis'] = 'fraction_of_sleeve_opening_equity'
            if asset=='SOXL' and quantity<0:
                entry = fills[gauge][-1]
                if entry['side']!='short':
                    raise ValueError(f'Missing active SOXL entry for {gauge}')
                threshold = entry['price']*(1+STOP)
                active_native = entry['date']>=minute.NATIVE
                calendar,quotes,_ = clock
                pending = None
                if active_native:
                    pending,execution = minute.scan(quotes,calendar[entry['date']][0],
                        calendar[day][1],threshold,DELAY)
                    if execution is not None:
                        raise ValueError(f'Executed SOXL stop still held at close for {gauge}')
                held_stop = dict(trigger_price=threshold,trigger_time_utc=minute.audit.utc(pending),
                                 method='minute_mark' if active_native else 'closing_mark')
                intent['action'] = ('原长腿开盘恢复持仓时先回补 SOXLUSDT' if intent.get('target')
                                    else '继续持有 SOXLUSDT 空仓并执行止损')
            elif asset=='SOXS' and notional<0 and sleeve['next_open']['action'].startswith('回补'):
                intent.update(action='回补 SOXSUSDT，长份转现金后按条件开空 SOXLUSDT',
                              soxl_short_switch=dict(max_sleeve_fraction=SIZE,
                                  max_released_fraction=1., estimated_notional_weight=min(SIZE*capital,-notional)))
        sleeves.append({**sleeve,'asset':asset+'USDT' if asset else '现金','capital_weight':capital,
                        'reserve_weight':reserve,'notional_weight':notional,'next_open':intent,
                        **({'short_stop':held_stop} if held_stop is not None else {})})
    gross = math.fsum(abs(s['notional_weight']) for s in sleeves)
    external_cash = close['cash']/close['nav']
    if not (math.isclose(gross,close['gross_close'],abs_tol=1e-12) and
            math.isclose(math.fsum(s['capital_weight'] for s in sleeves)+external_cash,1.,abs_tol=1e-12)):
        raise ValueError('V5 snapshot capital or gross reconciliation')
    for asset,notional in snapshot_market['close_signed_notional'].items():
        actual = math.fsum(s['notional_weight'] for s in sleeves if s['asset']==asset+'USDT')
        if not math.isclose(actual,close['units']*notional/close['nav'],abs_tol=1e-12):
            raise ValueError(f'V5 snapshot inventory reconciliation {asset}')
    state = {**base_state,'strategy_id':VERSION,'parameters':PARAMETERS,'sleeves':sleeves,
        'short_capital_weight':math.fsum(s['capital_weight'] for s in sleeves if s['leg']=='short'),
        'short_notional_weight':-math.fsum(min(0.,s['notional_weight']) for s in sleeves),
        'long_notional_weight':math.fsum(max(0.,s['notional_weight']) for s in sleeves),
        'overlay':dict(next_open_multiple=targets[day],open_gross_cap=v4.PARAMETERS['open_gross_cap'],
            gross_weight=gross,cash_weight=external_cash,capital_multiple_close=close['capital_multiple_close'],
            weight_as_of='regular_close',cash_basis='external_cash_less_borrowing',
            next_open_multiple_basis='target_v3_capital_per_v5_nav_before_opening_cap')}
    return book,state,market,fills,night_fills
