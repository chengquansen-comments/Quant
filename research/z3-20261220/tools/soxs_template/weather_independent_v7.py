"""V7日线减仓和低位反转资金档位，沿用V6的双腿撮合。"""

from . import weather_independent_v6_limits as v6
from . import weather_v6_low_reversal_exit as study


VERSION = 'soxs-soxl-independent-shared-soxx-low38-v7-daily-cut-low2-rsi-extension'
ACTIVE = v6.ACTIVE.with_name('active_independent_v7.json')
ROOT = v6.V5.ROOT
SOURCE, CASE = study.STUDY + '_20261127T004423_097191Z', 'extend_rsi_4_10'
CUT_CAP, CUT_DAYS = .75, 5
ADX_LIMIT, LOW_RSI, HIGH_RSI = 25, 40, 60
EXIT_RULE = study.Exit(10, 'rsi', 4.)
INDICATORS = study.prior.INDICATORS
PARAMETERS = dict(
    parent_id=v6.VERSION,
    opening_gross_cap=v6.PARAMETERS['opening_gross_cap'],
    daily_cut=dict(marker='z10', z_days=10, z_below=-1., z_drop=.15, turnover_days=20,
                   turnover_multiple=1.30, lowest_close_days=5, mean_days=10,
                   recent_high_days=20, near_high=.92, cap=CUT_CAP, max_sessions=CUT_DAYS),
    reversal=dict(band_days=INDICATORS.BAND_DAYS, band_sigma=INDICATORS.STDDEVS,
                  indicator_days=INDICATORS.INDICATOR_DAYS, adx_below=ADX_LIMIT, rsi_below=LOW_RSI,
                  high_state_rsi=HIGH_RSI, requested_multiple=study.prior.FULL_GEAR, initial_sessions=5,
                  extend_rsi_delta=EXIT_RULE.strength, max_sessions=EXIT_RULE.limit))

load_bundle = v6.load_bundle
scenario_inputs = v6.scenario_inputs


def portfolio_targets(bundle, plans, short):
    selected = study.selected
    history = bundle['days']
    bars = bundle['market']['SOXX']
    previous = {**bundle['previous'], bundle['v6_next_session']: bundle['end']}
    sessions = [*bundle['sample'], bundle['v6_next_session']]
    flags = selected.local.bands.states(bars, history)
    cuts = {previous[day] for day in selected.cap_days(sessions, previous, flags, 'z10', CUT_CAP, CUT_DAYS)}
    reduced = {day: min(plan, CUT_CAP) if day in cuts else plan for day, plan in plans.items()}
    info = study.prior.indicator_features(bars, history)
    states, confirms = INDICATORS.reversals(
        dict.fromkeys(history, {'cycle': 'normal'}), info, (ADX_LIMIT, LOW_RSI, HIGH_RSI))
    loans = study.targets(history, info, states, confirms, EXIT_RULE)
    allowed = selected.attack.protection(bundle, short, plans)
    adjusted = study.prior.run_targets(plans, reduced, loans, allowed)
    last = bundle['end']
    return adjusted, reduced, dict(daily_cut=last in cuts, low_reversal=last in loans,
                                   low_reversal_applied=adjusted[last] > reduced[last])


def capital_replay(bundle, inputs, market, plans):
    costs = v6.V5.v4.PARAMETERS['costs'][inputs['v4_scenario']]
    return v6.V5.capped_replay(bundle['sample'], market, plans, gross_cap=PARAMETERS['opening_gross_cap'],
                               trade_fee=costs['external_trade_fee'], borrow_rate=costs['external_borrow'])


def replay(bundle, inputs):
    _, reference, market, orders, plans, short, long = v6.replay(bundle, inputs)
    adjusted, reduced, overlay = portfolio_targets(bundle, plans, short)
    book = capital_replay(bundle, inputs, market, adjusted)
    return (book, reference, market, orders, adjusted, short, long), reduced, overlay


def fixed_replay(bundle, inputs):
    return replay(bundle, inputs)[0][0]


def snapshot(bundle, replayed, overlay):
    state = v6.snapshot(bundle, replayed)
    return {**state, 'strategy_id': VERSION, 'parameters': PARAMETERS, 'v7_signals': overlay}
