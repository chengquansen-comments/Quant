"""Selected V4 research book: the two-gauge V3 with timed 1.25x capital and a 170% opening gross cap."""
import math

from . import weather_leg_reset3_champion as v3
from . import weather_v3_capped_account as account
from . import weather_v3_capped_rules as rules
from . import weather_v3_kline_extension as extension
from . import weather_v3_leverage_inputs as exposures
from . import weather_v3_limit_prices as prices


VERSION = 'soxs-soxl-independent-shared-soxx-low38-v4-attack125-cap170'
ACTIVE = v3.v2.REGISTRY / 'active_independent_v4.json'
PARAMETERS = {
    'parent_id': v3.VERSION,
    'parent_parameters': v3.PARAMETERS,
    'rule': 'attack_125',
    'base_multiple': 1.,
    'attack_multiple': 1.25,
    'min_attack_gross': .90,
    'attack_gate': 'v3_permission_no_pending_reduction',
    'open_gross_cap': 1.70,
    'gross_audit_limit': 2.,
    'execution': 'completed_close_to_next_regular_open_before_and_after_v3_orders',
    'gross_measure': 'sum_absolute_instrument_notionals_divided_by_portfolio_equity',
    'outer_cash_yield': 0.,
    'costs': {name: dict(underlying=list(terms),
                         external_borrow=.10 if name == 'stress' else .05,
                         external_trade_fee=.001 + terms[1])
              for name, terms in v3.v2.base.SCENARIOS.items()},
}


def load_bundle():
    sealed = v3.load_bundle()
    trade_bars, _, _ = prices.load_trade_bars(sealed)
    bundle, _, _ = extension.extend(sealed, trade_bars)
    return bundle


def scenario_inputs(bundle, scenario):
    return {**v3.scenario_inputs(bundle, scenario), 'v4_scenario': scenario}


def _replay(bundle, inputs):
    days = bundle['sample']
    base = v3.fixed_replay(bundle, inputs)
    market = account.add_range_bounds(bundle, exposures.market_rows(bundle, inputs, base))
    targets = rules.targets(days, market, bundle, inputs)[PARAMETERS['rule']]
    costs = PARAMETERS['costs'][inputs['v4_scenario']]
    book = account.replay(days, market, targets, gross_cap=PARAMETERS['open_gross_cap'],
                          trade_fee=costs['external_trade_fee'], borrow_rate=costs['external_borrow'])
    return book, base, market[days[-1]], targets[days[-1]]


def fixed_replay(bundle, inputs):
    book, _, _, _ = _replay(bundle, inputs)
    return book


def replay_with_snapshot(bundle, inputs):
    book, base, close_market, next_multiple = _replay(bundle, inputs)
    if book['status'] != 'ok':
        raise ValueError(f"V4_SNAPSHOT_UNAVAILABLE: {book['failure']}")
    state = v3.parent.snapshot(bundle, inputs, base)
    close = book['ledger'][-1]
    scale = close['capital_multiple_close']
    sleeves = []
    for sleeve in state['sleeves']:
        intent = dict(sleeve['next_open'], scope='underlying_sleeve')
        if 'target_weight' in intent:
            intent['weight_basis'] = 'fraction_of_sleeve_opening_equity'
        sleeves.append({**sleeve, **{key: sleeve[key]*scale for key in
                                     ('notional_weight', 'capital_weight', 'reserve_weight')},
                        'next_open': intent})
    gross = math.fsum(abs(s['notional_weight']) for s in sleeves)
    external_cash = close['cash']/close['nav']
    if not (math.isclose(gross, close['gross_close'], abs_tol=1e-12) and
            math.isclose(math.fsum(s['capital_weight'] for s in sleeves) + external_cash, 1., abs_tol=1e-12)):
        raise ValueError('V4_SNAPSHOT_SLEEVE_WEIGHTS_MISMATCH')
    for asset, notional in close_market['close_signed_notional'].items():
        weight = math.fsum(s['notional_weight'] for s in sleeves if s['asset'] == asset+'USDT')
        if not math.isclose(weight, close['units']*notional/close['nav'], abs_tol=1e-12):
            raise ValueError(f'V4_SNAPSHOT_INVENTORY_MISMATCH:{asset}')
    return book, {
        **state, 'strategy_id': VERSION, 'parameters': PARAMETERS, 'sleeves': sleeves,
        'short_capital_weight': math.fsum(s['capital_weight'] for s in sleeves if s['leg'] == 'short'),
        'short_notional_weight': -math.fsum(min(0., s['notional_weight']) for s in sleeves),
        'long_notional_weight': math.fsum(max(0., s['notional_weight']) for s in sleeves),
        'overlay': dict(next_open_multiple=next_multiple, open_gross_cap=PARAMETERS['open_gross_cap'],
                        gross_weight=gross, cash_weight=external_cash, capital_multiple_close=scale,
                        base_gross_weight=close_market['gross_close']/close_market['nav'],
                        weight_as_of='regular_close', cash_basis='external_cash_less_borrowing',
                        next_open_multiple_basis='target_v3_capital_per_v4_nav_before_opening_cap'),
    }
