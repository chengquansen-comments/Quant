"""Replay the BTC cycle on Binance BTCUSDT USD-M perpetuals."""
import argparse
import datetime as dt
import json
import math
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode

from tools.data_center.storage import UTC, atomic_write, canonical
from tools.soxs_template.outer_research_study import sha
from tools.soxs_template.weather_mix_study import measure
from . import aiyuan_btc_cycle_spot as spot
from .aiyuan_btc_cycle_handoff import CASES, decision_variant
from .aiyuan_btc_cycle_inputs import cached


ROOT = spot.ROOT / 'aiyuan_btc_cycle_perp_inputs'
SPOT = spot.ROOT / 'aiyuan_btc_cycle_spot_20261120T002455_042367Z/binance_input.json'
API = 'https://fapi.binance.com/fapi/v1/'
FIRST = 1_567_958_400_000
STEP = spot.DAY // 6
SEED = 100_000.
FEE = .0005
MAINTENANCE = .03
COSTS = {'main': .0005, 'stress': .0025}
ENDPOINTS = ('klines', 'markPriceKlines', 'fundingRate')


def spot_end(source):
    return int(source['klines'][-1][6]) + 1


def fetch(end):
    def pages(endpoint):
        width = 120 * spot.DAY
        for start in range(FIRST, end, width):
            stop = min(start + width, end)
            params = dict(symbol='BTCUSDT', startTime=start, endTime=stop - 1, limit=1000)
            if endpoint != 'fundingRate':
                params['interval'] = '4h'
            raw = cached(ROOT / endpoint / f'{start}_{stop}.json', API + endpoint + '?' + urlencode(params))
            rows = json.loads(raw)
            if not isinstance(rows, list) or len(rows) >= params['limit']:
                raise ValueError(f'Invalid Binance {endpoint} page at {start}')
        print(endpoint, 'frozen', flush=True)

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(pages, ENDPOINTS))


def date_at(stamp):
    return dt.datetime.fromtimestamp(stamp / 1000, UTC).date().isoformat()


def read_market(end):
    paths = {key: sorted((ROOT / key).glob('*.json')) for key in ENDPOINTS}
    def klines(key):
        rows = [row for path in paths[key] for row in json.loads(path.read_bytes())]
        indexed = {int(row[0]): row for row in rows}
        assert indexed and len(indexed) == len(rows)
        return indexed

    trades, marks = (klines(key) for key in ENDPOINTS[:2])
    common = max(min(trades), min(marks))
    first = -((spot.OFFSET - common) // spot.DAY) * spot.DAY + spot.OFFSET
    funding, fallback = {}, 0
    for path in paths['fundingRate']:
        for row in json.loads(path.read_bytes()):
            raw = int(row['fundingTime'])
            # Binance records some 8-hour settlements a few milliseconds after their scheduled time.
            stamp = round(raw / STEP) * STEP
            if not first <= stamp < end:
                continue
            assert abs(raw - stamp) < 1000 and stamp not in funding and row['symbol'] == 'BTCUSDT'
            rate = float(row['fundingRate'])
            price = float(row['markPrice'] or marks[stamp][1])
            fallback += not row['markPrice']
            assert math.isfinite(rate) and math.isfinite(price) and price > 0
            funding[stamp] = (rate, price)
    assert set(funding) == {t for t in range(first, end, STEP) if t % (STEP * 2) == 0}
    market = []
    for timestamp in range(first, end, STEP):
        trade, mark = trades[timestamp], marks[timestamp]
        assert int(trade[6]) == int(mark[6]) == timestamp + STEP - 1
        opening, high, low, close = map(float, mark[1:5])
        assert 0 < low <= min(opening, close) <= max(opening, close) <= high and math.isfinite(high)
        assert float(trade[1]) > 0 and math.isfinite(float(trade[1]))
        market.append((timestamp, float(trade[1]), float(trade[5]), opening, low, close,
                       *funding.get(timestamp, (0., opening))))
    return market, dict(funding_events=len(funding), funding_open_mark_fallbacks=fallback,
                        input_sha256={p.relative_to(ROOT).as_posix(): sha(p) for files in paths.values() for p in files})


def perpetual_replay(market, states, normal, slippage, with_funding=True):
    balance, quantity = SEED, 0.
    fees = funding_paid = turnover = 0.
    lowest_margin_ratio = math.inf
    prior_target = None
    ledger = [dict(date=date_at(market[0][0]), nav=1.)]
    fills, funding = [], []
    for stamp, opening, volume, mark, low, close, rate, funding_mark in market:
        day = date_at(stamp)
        before = balance + quantity * mark
        if quantity and before <= MAINTENANCE * quantity * mark:
            return dict(status='margin_limit', timestamp=stamp, equity=before)
        if stamp % spot.DAY == spot.OFFSET:
            state = states[day]['target']
            target = {'normal': normal, 'spot': 1., 'cash': 0.}[state]
            exposure = quantity * mark / before
            if target != prior_target or (state == 'normal' and abs(exposure - target) > .10):
                direction = 1 if target > exposure else -1
                fill_price = opening * (1 + direction * slippage)
                effective = fill_price * (1 + direction * FEE)
                delta = (target * before - quantity * mark) / (mark + target * (effective - mark))
                if delta and (not target or abs(delta) * opening >= 500):
                    assert volume > 0, day
                    fee = abs(delta) * fill_price * FEE
                    balance -= delta * fill_price + fee
                    quantity = quantity + delta if target else 0.
                    after = balance + quantity * mark
                    assert quantity >= 0 and after > 0 and math.isclose(quantity * mark / after, target, abs_tol=1e-12)
                    fees += fee
                    turnover += abs(delta) * fill_price
                    fills.append(dict(timestamp=stamp, signal_date=day, state=state, target=target,
                                      delta_btc=delta, execution=fill_price, fee=fee))
                prior_target = target
        payment = quantity * rate * funding_mark if with_funding else 0.
        if quantity:
            margin = (balance + quantity * low - max(0., payment)) / (quantity * low)
            lowest_margin_ratio = min(lowest_margin_ratio, margin)
            if margin <= MAINTENANCE:
                return dict(status='margin_limit', timestamp=stamp, equity_ratio=margin)
        if payment:
            funding.append(dict(timestamp=stamp, amount=payment, rate=rate, mark=funding_mark, btc=quantity))
        balance -= payment
        funding_paid += payment
        if (stamp + STEP) % spot.DAY == spot.OFFSET:
            net = (balance + quantity * close) / SEED
            assert net > 0
            ledger.append(dict(date=date_at(stamp + STEP), nav=net, btc=quantity,
                               leverage=quantity * close / (net * SEED)))
    assert math.isclose(funding_paid, math.fsum(r['amount'] for r in funding), abs_tol=1e-8)
    return dict(status='complete', ledger=ledger, fills=fills, funding=funding, fees=fees,
                net_funding_paid=funding_paid, traded_notional=turnover,
                lowest_margin_ratio=lowest_margin_ratio if fills else None)


def run(source, end, folder):
    market, evidence = read_market(end)
    first_date, last_date = date_at(market[0][0]), date_at(end)
    daily = list(spot.bars(source))
    frozen = {d.isoformat(): tuple(map(float, row[1:5])) for (d, _, _), row in zip(daily, source['klines'], strict=True)}
    decision = decision_variant(*CASES['floor_reentry_weight_10pp'])
    states = decision(frozen, {})
    check_date = date_at(end - 100 * spot.DAY)
    assert decision({d: row for d, row in frozen.items() if d <= check_date}, {}) == {
        d: s for d, s in states.items() if d <= check_date}
    buy_start = date_at(market[0][0] + spot.DAY)
    windows = dict(full=(buy_start, last_date), through2023=(buy_start, '2023-12-31'),
                   since2024=('2024-01-01', last_date))
    windows.update({str(y): (f'{y}-01-01', min(f'{y}-12-31', last_date)) for y in range(2020, 2027)})
    results = {}
    funding_diagnostic = {}
    same_daily = [row for row in daily if first_date <= row[0].isoformat() <= last_date]
    spot_signals = [dict(date=d.isoformat(), state='hold_spot' if states[d.isoformat()]['target'] != 'cash' else 'cash')
                    for d, _, _ in same_daily]
    for scenario, slip in COSTS.items():
        spot_book = spot.replay(same_daily, spot_signals, FEE + slip)
        result = {'spot': dict(metrics={k: measure(spot_book['ledger'], *w) for k, w in windows.items()},
                               trades=len(spot_book['fills']))}
        for label, normal in (('perp_1x', 1.), ('perp_1p4x', 1.4), ('perp_2x', 2.)):
            book = perpetual_replay(market, states, normal, slip)
            if book['status'] != 'complete':
                result[label] = book
                continue
            prefix = perpetual_replay(market[:-600], states, normal, slip)
            assert prefix['ledger'] == book['ledger'][:-100]
            assert [row['date'] for row in book['ledger']] == [row['date'] for row in spot_book['ledger']]
            result[label] = {k: v for k, v in book.items() if k not in ('ledger', 'fills', 'funding')}
            result[label].update(metrics={k: measure(book['ledger'], *w) for k, w in windows.items()},
                                 trades=len(book['fills']), funding_count=len(book['funding']))
            if scenario == 'main':
                atomic_write(folder / f'{label}.json', canonical(book))
                without = perpetual_replay(market, states, normal, slip, with_funding=False)
                assert not without.get('net_funding_paid')
                funding_diagnostic[label] = (measure(without['ledger'], *windows['full'])
                                             if without['status'] == 'complete' else without)
        results[scenario] = result
    atomic_write(folder / 'results.json', canonical(dict(windows=windows, seed=SEED, assumption_fee=FEE,
        slippage=COSTS, maintenance=MAINTENANCE, marking_hours=4, first_open=market[0][0],
        spot_sha256=sha(SPOT), evidence=evidence, results=results, funding_diagnostic=funding_diagnostic)))
    print(folder, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true')
    args = parser.parse_args()
    source = json.loads(SPOT.read_bytes())
    end = spot_end(source)
    if args.fetch:
        fetch(end)
    else:
        stamp = dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
        run(source, end, ROOT.parent / ('aiyuan_btc_cycle_perp_' + stamp))
