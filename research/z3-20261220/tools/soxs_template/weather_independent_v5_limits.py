"""V5 research replay with V3 two-stage limits on top of the V4 capitalization rules."""
from collections import defaultdict
import math
import sys
import numpy as np

from . import weather_independent_v4 as v4, weather_v3_limit_liquidity as limit
from .weather_v2_long_search import local_variant


VERSION = 'soxs-soxl-independent-shared-soxx-low38-v5-attack125-cap170-two-stage-limits'
ACTIVE = v4.ACTIVE.with_name('active_independent_v5_limits.json')
ROOT, FIRST = limit.ROOT, limit.FIRST
LEG_NAMES = ('short','long')
GAUGES = limit.lab.GAUGES
LAYOUT = tuple((leg,g) for leg in LEG_NAMES for g in GAUGES)
PARAMETERS = dict(parent_id=v4.VERSION,parent_parameters=v4.PARAMETERS,opening_gross_cap=1.70,
    rules=dict(source='v3_both_previous', first_offset=.005, second_anchor='previous_regular_close',
        lifetime='previous_regular_close_through_current_regular_close',
        matching='strict_trade_minute_cross', same_minute_funding='settle_before_fill',
        rebalance='joint_open_or_wait', sizing='fixed_prior_close_in_sleeve_units'),
    overlay='v4_opening_capital_and_gross_limit')


def load_bundle():
    sealed = v4.v3.load_bundle()
    bars,trade_hashes,anchors = limit.lab.price_source.load_trade_bars(sealed)
    bundle,bars,extra = limit.continuous.extension.extend(sealed,bars)
    minutes,minute_hashes = limit.continuous.source.load_continuous(bundle)
    fixed = limit.lab.Execution(bars,anchors,0)
    marks = limit.continuous.kline.marks(bundle)
    return {**bundle,'v5_limits':(minutes,fixed,marks), 'v5_hashes':{**trade_hashes,**extra,**minute_hashes}}


def scenario_inputs(bundle, scenario):
    return v4.scenario_inputs(bundle,scenario)


def union_book(days,sleeves,positions,short,orders,fees,fixed,marks):
    pre_days = {o['date'] for o in orders if any(f['phase']=='pre' for f in o['fills'])}
    statuses = short['native_status']
    blocked = {d:([not statuses[g][d]['close_new_allowed'] for g in GAUGES],
                  [bool(statuses[g][d]['pending'] and statuses[g][d]['pending']['quantity']>0) for g in GAUGES])
               for d in days}
    deploy = {d:[False]*len(GAUGES) for d in days}
    for o in orders:
        if o['leg']=='short' and o['at_open'] and o['filled_quantity']<0:
            deploy[o['date']][GAUGES.index(o['gauge'])] = True
    trace = {}
    allocate = local_variant(limit.lab.paired_portfolio,
        '            filled = filled and all(at_open for _,_,_,_,at_open in requests)',
        '            filled = day not in pre_days and filled and all(at_open for _,_,_,_,at_open in requests)',
        {'pre_days':pre_days})
    # Keep the frozen allocator's fills and expose the capital units in both opening phases.
    previous_units = tuple(limit.lab.TARGETS)

    def profile(frame,event,call):
        nonlocal previous_units
        if event!='c_call' or frame.f_code is not allocate.__code__ or call.__name__!='append':
            return
        values = frame.f_locals
        if call.__self__ is not values['book']:
            return
        day = values['day']
        reserves, units = tuple(values['reserves']),tuple(values['units'])
        self_open = values['opening']
        trace[day] = dict(before_open=values['previous_equity'], prior_units=previous_units,
                after_group=math.fsum(u*x+c for u,x,c in zip(units,self_open,reserves,strict=True)),
                units=units,reserves=reserves)
        previous_units = units

    old_hook = sys.getprofile()
    sys.setprofile(profile)
    try:
        book = allocate(days,sleeves,positions,blocked,deploy,fees,fixed,marks)
    finally:
        sys.setprofile(old_hook)
    assert list(trace)==list(days)
    assert all(not e['filled'] for e in book['transfers'] if e['date'] in pre_days)
    return book,trace


def marked_inventory(sleeves,positions,short,long,orders,trace,book,marks):
    grouped = defaultdict(list)
    for o in orders:
        grouped[o['date'],o['leg'],o['gauge']].append(o)
    actual = {}
    for ledger in book['ledger']:
        day = ledger['date']
        row = trace[day]
        pre,post,closed = [],[],[]
        incremental_equities = []
        for i,(leg,gauge) in enumerate(LAYOUT):
            end_asset,end_qty,_ = positions[i][day]
            if leg=='short':
                before_asset = 'SOXS'
                before_qty = -sleeves[i][day]['pre_notional']/marks['SOXS'][day]['open']
                seed = short['seeds'][gauge]
            else:
                reading = long['new_long'][gauge]['ledger'][day]
                before_asset,before_qty = reading['open_asset'],reading['open_signed_quantity']
                seed = 1.
            pre.append((before_asset,before_qty))
            opening_positions = defaultdict(float)
            if before_asset and before_qty:
                opening_positions[before_asset] = before_qty
            change_nav = 0.
            for order in grouped[day,leg,gauge]:
                for fill in order['fills']:
                    if fill['at_open'] and fill['phase']!='pre':
                        asset = order['asset']
                        quantity = fill['signed_quantity']/seed
                        opening_positions[asset] += quantity
                        change_nav += quantity*(marks[asset][day]['open']-fill['price'])-fill['fee']/seed
            opened = [(a,q) for a,q in opening_positions.items() if abs(q)>1e-12]
            if len(opened)>1:
                raise ValueError(f'Multiple opening positions in one V5 sleeve {day}')
            post.append(opened[0] if opened else (None,0.))
            closed.append((end_asset,end_qty))
            incremental_equities.append(change_nav*row['units'][i])
        assets = v4.exposures.ASSETS
        open_gross,_,opening_qty = v4.exposures.exposure(pre,row['prior_units'],marks,day,'open')
        group_gross,_,_ = v4.exposures.exposure(pre,row['units'],marks,day,'open')
        post_gross,_,post_qty = v4.exposures.exposure(post,row['units'],marks,day,'open')
        close_gross,signed,close_qty = v4.exposures.exposure(closed,row['units'],marks,day,'close')
        # Each sleeve can carry its opening quantity or its sole fill's closing quantity.
        upper = math.fsum(unit*max(
            abs(q0)*marks[a][day]['high'] if a0==a else 0.,
            abs(q1)*marks[a][day]['high'] if a1==a else 0.)
            for unit,(a0,q0),(a1,q1) in zip(row['units'],post,closed,strict=True) for a in assets)
        after_open = row['after_group']+math.fsum(incremental_equities)
        actual[day] = dict(**ledger,**row,after_open=after_open,gross_open=open_gross,
                           group_gross=group_gross,gross_post_open=post_gross,gross_close=close_gross,
                           session_gross_upper_notional=upper,
                           open_signed_quantity=opening_qty,post_open_signed_quantity=post_qty,
                           close_signed_quantity=close_qty,close_signed_notional=signed,closed=closed)
    return actual


def replay(bundle, inputs):
    days = bundle['sample']
    scenario = inputs['v4_scenario']
    minutes,fixed,marks = bundle['v5_limits']
    exchange = limit.Exchange(fixed,minutes,limit.CASES['base'],FIRST,{})
    short = limit.short_leg.short_replay(bundle,scenario,exchange)
    long = limit.long_leg.long_replay(bundle,scenario,exchange)
    sleeves,positions = limit.lab.pack(short,long)
    orders = [dict(o,leg='short',gauge=g) for g in GAUGES for o in short['execution_orders'][g]]
    orders += [o for o in long['execution_orders'] if o['gauge'] in GAUGES]
    fees = v4.v3.v2.base.SCENARIOS[scenario][1]
    fees = [v4.v3.v2.base.SHORT_FEE+fees]*2+[v4.v3.v2.base.SPOT_FEE+fees]*2
    reference,trace = union_book(days,sleeves,positions,short,orders,fees,fixed,marks)
    market = marked_inventory(sleeves,positions,short,long,orders,trace,reference,marks)
    # The short sleeve compatibility view contains decisions retrospectively changed by opening outcomes.
    # V4's permission is calculated solely from decisions known at the close.
    statuses = {g:{d:{**r,'new_allowed':r['close_new_allowed']} for d,r in short['native_status'][g].items()}
                for g in GAUGES}
    causal = {**inputs,'native_status':statuses,'new_long':long['new_long']}
    plans = v4.rules.targets(days,market,bundle,causal)[v4.PARAMETERS['rule']]
    costs = v4.PARAMETERS['costs'][scenario]
    book = capped_replay(days,market,plans,gross_cap=PARAMETERS['opening_gross_cap'],
        trade_fee=costs['external_trade_fee'],borrow_rate=costs['external_borrow'])
    return book,reference,market,orders,plans,short,long


def fixed_replay(bundle,inputs):
    return replay(bundle,inputs)[0]


capped_replay = local_variant(v4.account.replay,
    'denominator = max(gross, post_gross + gross_cap * (opening - post))',
    "denominator = max(gross, post_gross + gross_cap * (opening - post),\n"
    "                          row['group_gross'] + gross_cap * (opening - row['after_group']))")


def limit_prices(anchor,quantity):
    side = math.copysign(1.,quantity)
    quantize = limit.continuous.stage.bounded_price
    return quantize(anchor,anchor*(1-side*PARAMETERS['rules']['first_offset']),side),quantize(anchor,anchor,side)


def snapshot(bundle, replayed):
    book,_,market,_,plans,short,long = replayed
    day = bundle['sample'][-1]
    current,row = book['ledger'][-1],market[day]
    _,fixed,marks = bundle['v5_limits']
    exchange = limit.continuous.Continuous(fixed,{},('passive',False,'off'))
    sleeves = []
    for i,(leg,gauge) in enumerate(LAYOUT):
        asset,signed = row['closed'][i]
        units_per_nav = current['units']*row['units'][i]/current['nav']
        notional = signed*marks[asset][day]['close'] if asset else 0.
        if leg=='short':
            pending = short['native_status'][gauge][day]['pending']
            order = ('SOXS',-pending['quantity']/short['seeds'][gauge]) if pending else None
        else:
            latest = long['new_long'][gauge]['ledger'][day]
            desired = limit.long_leg.prior.decisions(gauge,{d:bundle['signals'][d] for d in bundle['sample']})
            request = limit.long_leg.prior.order('next',day,latest['cash'],signed,asset,latest,
                desired,marks,exchange,v4.v3.v2.base.SPOT_FEE+v4.v3.v2.base.SCENARIOS['main'][1])
            order = request[:2] if request else None
        intent = dict(action='无')
        if order:
            target,qty = order
            anchor = fixed.limit_price(target,qty,day)
            first,second = limit_prices(anchor,qty)
            intent = dict(action=f'{"买入" if qty>0 else "卖出"} {target}USDT',
                limit_order=dict(asset=target+'USDT',signed_quantity=qty*current['units']*row['units'][i],
                    reference=anchor,first=first,second=second,notional_weight=abs(qty)*anchor*units_per_nav))
        sleeves.append(dict(leg=leg,gauge=gauge,asset=asset+'USDT' if asset and signed else '现金',
            capital_weight=row['sleeve_nav'][i]*current['units']/current['nav'],
            reserve_weight=row['reserves'][i]*current['units']/current['nav'],
            notional_weight=notional*units_per_nav,next_open=intent))
    gross = math.fsum(abs(s['notional_weight']) for s in sleeves)
    cash = current['cash']/current['nav']
    assert math.isclose(gross,current['gross_close'],abs_tol=1e-12)
    assert math.isclose(cash+math.fsum(s['capital_weight'] for s in sleeves),1.,abs_tol=1e-12)
    return dict(strategy_id=VERSION,parameters=PARAMETERS,as_of=day,sleeves=sleeves,
        short_capital_weight=math.fsum(s['capital_weight'] for s in sleeves if s['leg']=='short'),
        short_notional_weight=-math.fsum(min(s['notional_weight'],0.) for s in sleeves),
        long_notional_weight=math.fsum(max(s['notional_weight'],0.) for s in sleeves),
        overlay=dict(next_open_multiple=plans[day],open_gross_cap=PARAMETERS['opening_gross_cap'],
                     gross_weight=gross,cash_weight=cash),
        execution=dict(order_clock='前收盘后发第一口，未成交在次常规盘开盘换第二口，当日常规盘收盘失效'))


def overnight_risk(replayed,nights):
    book,_,market,orders,_,short,_ = replayed
    actual = {r['date']:r for r in book['ledger']}
    by_day = defaultdict(list)
    for order in orders:
        if order['date']<FIRST:
            continue
        for fill in order['fills']:
            if fill['phase']=='pre':
                by_day[order['date']].append((order,fill))
    peak, max_error, days = 0.,0.,0
    for day,window in nights.items():
        previous = window['previous']
        if day==FIRST:
            continue
        days += 1
        preceding = actual[previous]
        before_open = actual[day]
        outer = preceding['units']
        inventory = {a:qty*outer for a,qty in market[previous]['close_signed_quantity'].items()}
        cash = preceding['nav'] - before_open['borrow_cost'] - math.fsum(
            q*window['close_marks'][a] for a,q in inventory.items())
        timeline = defaultdict(list)
        start, length = window['start'],window['minutes']
        for asset, payments in window['funding'].items():
            for stamp,amount in payments:
                timeline[(stamp-start)//60_000].append((0,asset,amount,0.))
        for order,fill in by_day[day]:
            leg,gauge = order['leg'],order['gauge']
            seed = short['seeds'][gauge] if leg=='short' else 1.
            inner = market[day]['prior_units'][LAYOUT.index((leg,gauge))]
            scale = outer*inner/seed
            quantity = scale*fill['signed_quantity']
            cost = quantity*fill['price']+scale*fill['fee']
            timeline[(fill['minute']-start)//60_000].append((1,order['asset'],quantity,cost))

        def ratio(left,right):
            if left==right:
                return 0.
            equity = np.full(right-left,cash)
            notional = np.zeros(right-left)
            for asset,qty in inventory.items():
                values = window['marks'][asset][left:right]
                equity += qty*values[:,1 if qty>=0. else 2]
                notional += abs(qty)*values[:,2]
            if np.any(equity<=0):
                raise ValueError(f'Unresolved V5 overnight solvency {day}')
            return float(np.max(notional/equity))

        left = 0
        for slot,actions in sorted(timeline.items()):
            if not 0<=slot<length:
                raise ValueError(f'V5 trade outside the close-to-open window {day}')
            peak = max(peak,ratio(left,slot+1))
            for kind,asset,qty,cost in sorted(actions,key=lambda r:r[0]):
                if kind==0:
                    cash -= inventory[asset]*qty
                else:
                    inventory[asset] += qty
                    cash -= cost
                peak = max(peak,ratio(slot,slot+1))
            left = slot+1
        peak = max(peak,ratio(left,length))
        equity = cash+math.fsum(q*window['open_marks'][a] for a,q in inventory.items())
        err = abs(equity/before_open['before_open']-1.)
        max_error = max(max_error,err)
        for asset,q in inventory.items():
            assert math.isclose(q,outer*market[day]['open_signed_quantity'][asset],rel_tol=1e-10,abs_tol=1e-11)
        if err>1e-9:
            raise ValueError(f'V5 overnight equity failed to reconcile {day} {err}')
    return dict(peak=peak,days=days,max_equity_error=max_error)
