"""Selected V7 revision with weekly long maintenance and a two-point outer band."""

from types import SimpleNamespace

from . import weather_independent_v7 as original
from . import weather_v7_rebalance_frequency as frequency
from .weather_v2_long_search import local_variant


VERSION = 'soxs-soxl-independent-shared-soxx-low38-v7-weekly-maintenance-outer2pp'
ACTIVE = original.ACTIVE.with_name('active_independent_v7_low_frequency.json')
ROOT, v6 = original.ROOT, original.v6
v5 = v6.V5
RULE = frequency.Rule(ordinary_clock='weekly', outer_drift=.02)
SOURCE = 'weather_v7_rebalance_frequency_refine_20261129T015824_169284Z'
CASE = 'long_weekly_outer_2pp'
PARAMETERS = {**original.PARAMETERS, 'parent_id':original.VERSION,
              'frequency':dict(long_same_target_increase='first_regular_open_of_week',
                               unchanged_outer_target_tolerance=RULE.outer_drift,
                               minimum_outer_target_for_tolerance=1.)}
load_bundle = original.load_bundle
scenario_inputs = original.scenario_inputs


def planned_retry(bundle):
    openings, prior = frequency.clocks([*bundle['sample'],bundle['v6_next_session']])
    partial = v5.limit.long_leg

    def retry(day, previous, cash, quantity, asset, last, targets, market, execution, fee, residual):
        wanted = partial.retry(day,previous,cash,quantity,asset,last,targets,market,execution,fee,residual)
        if (wanted is None or residual or wanted[0] != asset or wanted[1]*quantity <= 0.
                or targets[previous][:3] != targets[prior.get(previous,previous)][:3]
                or day in openings[RULE.ordinary_clock]):
            return wanted
        return None

    return retry


def replay(bundle, inputs):
    partial = v5.limit.long_leg
    sleeve = local_variant(partial.sleeve, 'funding_before_open=pre, funding_cashflow=during)',
                           'funding_before_open=pre, funding_cashflow=during, pending_residual=residual)',
                           {'retry':planned_retry(bundle)})
    long_replay = local_variant(partial.prior.long_replay, 's: sleeve(', 's: weekly_sleeve(', {'weekly_sleeve':sleeve})
    limit = SimpleNamespace(**{**vars(v5.limit),'long_leg':SimpleNamespace(long_replay=long_replay)})
    base = v6.tail.build_replay(bundle['v6_estimates'],v6.POLICY,bundle['v6_calendar'])
    engine = frequency.with_globals(base,limit=limit)
    _, reference, market, orders, plans, short, long = engine(bundle,inputs)
    adjusted, reduced, overlay = original.portfolio_targets(bundle,plans,short)
    terms = v5.v4.PARAMETERS['costs'][inputs['v4_scenario']]
    book = frequency.outer_path(RULE)(bundle['sample'],market,adjusted,gross_cap=PARAMETERS['opening_gross_cap'],
                                      trade_fee=terms['external_trade_fee'],borrow_rate=terms['external_borrow'])
    return (book,reference,market,orders,adjusted,short,long), reduced, overlay


def fixed_replay(bundle, inputs):
    return replay(bundle,inputs)[0][0]


def snapshot(bundle, replayed, overlay):
    state = original.snapshot(bundle,replayed,overlay)
    book, _, market, _, _, _, long = replayed
    day, following = bundle['end'], bundle['v6_next_session']
    _, fixed, marks = bundle['v5_limits']
    exchange = v5.limit.continuous.Continuous(fixed,{},('passive',False,'off'))
    fee = v5.v4.v3.v2.base.SPOT_FEE+v5.v4.v3.v2.base.SCENARIOS['main'][1]
    signals = {d:bundle['signals'][d] for d in bundle['sample']}
    retry = planned_retry(bundle)
    row, current = market[day], book['ledger'][-1]
    for i, sleeve in enumerate(state['sleeves']):
        if sleeve['leg']!='long':
            continue
        gauge = sleeve['gauge']
        latest = long['new_long'][gauge]['ledger'][day]
        targets = v5.limit.long_leg.prior.decisions(gauge,signals)
        asset, quantity = row['closed'][i]
        wanted = retry(following,day,latest['cash'],quantity,asset,latest,targets,marks,exchange,fee,
                       latest['pending_residual'])
        intent = dict(action='无')
        if wanted:
            route, change, *_ = wanted
            side = 'buy' if change>0 else 'sell'
            quote = state['first_quotes_by_asset'][route][side]
            signed = change*current['units']*row['units'][i]
            intent = dict(action=f'{"买入" if change>0 else "卖出"} {route}USDT',
                          limit_order=dict(asset=route+'USDT',signed_quantity=signed,
                            notional_weight=abs(signed)*quote['reference']/current['nav'], **quote))
        sleeve['next_open'] = intent
    state['overlay']['same_target_drift_tolerance'] = RULE.outer_drift
    return {**state,'strategy_id':VERSION,'parameters':PARAMETERS}
