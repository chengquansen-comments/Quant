"""Registered V6 overnight extreme limits using the V5 portfolio replay."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from itertools import product
from pathlib import Path

from . import weather_v5_overnight_extremes as tail
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import sha
from .weather_monthly_champion_monitor import market_clock


SHARED = tail.wider
BASE, V5 = SHARED.base, SHARED.base.v5
VERSION = 'soxs-soxl-independent-shared-soxx-low38-v6-attack125-cap170-overnight-extreme'
ACTIVE = V5.ACTIVE.with_name('active_independent_v6_limits.json')
REFERENCE = 'weather_v5_overnight_extremes_20261126T011921_909304Z'
CASE = 'tail65_fill75'
POLICY = (.65, .75)
PARAMETERS = dict(parent_id=V5.VERSION, rules=dict(normal_gap_bps=100, extreme_min_bps=200, extreme_max_bps=300,
    extreme_fraction=1., extreme_trigger=POLICY[0], executable_probability=POLICY[1], probability_edge=tail.PROBABILITY_EDGE,
    bar_minutes=15, macd=[12,26,9], rsi=14, z_period=20, realized_vol_bars=16,
    estimator='L2 LogisticRegression, C=0.5', label_horizon='prior_close_to_next_open',
    ordinary_first_until='next_regular_open', second_gap_bps=0, expiry='next_regular_close'),
    model_windows={k:list(BASE.WINDOWS[k]) for k in ('fit','tune')}, opening_gross_cap=V5.PARAMETERS['opening_gross_cap'])


def source_experiment():
    folder = V5.ROOT/'research'/REFERENCE
    binding = read_json(V5.ROOT/'backtest_catalog'/REFERENCE/'backtest_record.json')
    protocol = read_json(folder/'protocol.json')
    result = read_json(folder/'results.json')
    hashes = {**protocol['data_visibility']['hashes'],
              **{str(folder/name):digest for name,digest in binding['artifacts_sha256'].items()},
              str(Path(__file__).resolve()):sha(__file__)}
    if result['protocol_sha256'] != hashes[str(folder/'protocol.json')] or tuple(protocol['parameters']['policies'][CASE]) != POLICY:
        raise ValueError('V6 source experiment does not match its selected branch')
    verify_hashes(hashes)
    return protocol, result, hashes


def quote_samples(bundle, calendar, marks, next_session, opening):
    end = bundle['end']
    cutoff = calendar[end][1]
    minutes = (opening-cutoff)//60_000
    _, fixed, _ = bundle['v5_limits']
    rows = []
    for asset, side, gap in product(BASE.ASSETS, (1, -1), SHARED.GAPS):
        anchor = fixed.limit_price(asset, side, end, next_session)
        rows.append(dict(day=next_session, asset=asset, side=side, gap=gap, cutoff=cutoff, anchor=anchor,
                         x=tail.feature_vector(asset, side, gap, marks[asset][cutoff], minutes)))
    return rows


def load_bundle():
    protocol, result, evidence = source_experiment()
    root = V5.ROOT/'reports'
    bundle = V5.load_bundle()
    for previous, day, directory in BASE.gap_study.RECENT_INPUTS:
        BASE.plan.PRIOR, BASE.plan.DAY, BASE.plan.COLLECTED = previous, day, root/directory
        updated = BASE.plan.market_extension(bundle)
        bundle = BASE.plan.native_extension(bundle, updated, read_json(BASE.plan.COLLECTED/'binance_completed_session.json'))
    if bundle['end'] != protocol['data_visibility']['as_of']:
        raise ValueError('V6 data cutoff differs from its registered observations')

    calendar = V5.limit.continuous.source.schedule(BASE.indicators.direct.mark_inputs.PREVIOUS, bundle['end'])
    cutoff = calendar[bundle['end']][1]
    recent = read_json(root/'v5_indicator_20261125_inputs/fresh_5m_marks.json')
    marks = {}
    with ThreadPoolExecutor(max_workers=len(BASE.ASSETS)) as pool:
        jobs = {asset:pool.submit(SHARED.fifteen.historical_marks, asset, calendar) for asset in BASE.ASSETS}
        for asset, job in jobs.items():
            historical, hashes = job.result()
            if any(evidence.get(name) != digest for name,digest in hashes.items()):
                raise ValueError(f'Unsealed V6 marks {asset}')
            period = BASE.indicators.FIVE
            bars = recent['assets'][asset]
            if [r[0] for r in bars] != list(range(max(historical), cutoff, period)):
                raise ValueError(f'Incomplete V6 recent marks {asset}')
            closes = {**historical, **{r[0]+period:float(r[4]) for r in bars if (r[0]+period)%SHARED.fifteen.BAR==0}}
            marks[asset] = tail.tail_features(closes)

    rows = tail.label_rows(bundle, calendar, marks)
    groups = {key:BASE.between(rows, bounds) for key,bounds in BASE.WINDOWS.items()}
    closed_at = datetime.fromtimestamp(cutoff/1000, timezone.utc)
    _, next_session, opening = market_clock(closed_at+timedelta(seconds=1))
    examples = quote_samples(bundle, calendar, marks, next_session, int(opening.timestamp()*1000))
    estimates = {**SHARED.probabilities(groups['fit'], groups['tune']),
                 **SHARED.probabilities(groups['fit']+groups['tune'], groups['validation']+groups['latest_three']+examples)}
    tails = {(r['day'],r['asset'],r['side']):r['hit'] for r in rows if r['gap']==300}
    return {**bundle, 'v6_calendar': calendar, 'v6_estimates': estimates, 'v6_actual_tails': tails,
            'v6_samples': examples, 'v6_next_session': next_session, 'v6_source_protocol': protocol,
            'v6_source_results': result, 'v6_source_hashes': evidence}


def scenario_inputs(bundle, scenario):
    return V5.scenario_inputs(bundle, scenario)


def replay(bundle, inputs):
    model = tail.build_replay(bundle['v6_estimates'], POLICY, bundle['v6_calendar'])
    return model(bundle, inputs)


def fixed_replay(bundle, inputs):
    return replay(bundle, inputs)[0]


def snapshot(bundle, replayed):
    snapshot = V5.snapshot(bundle, replayed)
    next_session = bundle['v6_next_session']
    estimates = bundle['v6_estimates']
    quotes = {}
    for row in bundle['v6_samples']:
        asset, side = row['asset'], row['side']
        name = 'buy' if side > 0 else 'sell'
        if name in quotes.get(asset, {}):
            continue
        anchor = row['anchor']
        levels = estimates[next_session, asset, side]
        first = tail.tail_quote(estimates, POLICY, next_session, asset, side, anchor)
        second = V5.limit_prices(anchor, side)[1]
        quotes.setdefault(asset, {})[name] = dict(first=first, second=second, reference=anchor,
            mode='极限' if abs(first/anchor-1)>.015 else '常态',
            tail_probability=levels[300][0], historical_tail_probability=levels[300][1], probability_at_two_percent=levels[200][0])

    for sleeve in snapshot['sleeves']:
        order = sleeve['next_open'].get('limit_order')
        if order:
            side = 'buy' if order['signed_quantity'] > 0 else 'sell'
            order.update(quotes[order['asset'].removesuffix('USDT')][side])
    book, _, market, _, _, short, _ = replayed
    return {**snapshot,'strategy_id':VERSION,'parameters':PARAMETERS,'next_session':next_session,
            'first_quotes_by_asset':quotes,
            'next_joint_allocation':BASE.plan.allocation_signal(book,market,short,bundle['v5_limits'],bundle['end']),
            'execution':dict(order_clock='前收定第一档，隔夜持有到次开盘，余量换前收盘价，当次常规盘收盘失效')}
