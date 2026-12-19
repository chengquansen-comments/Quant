"""Freeze or read ETH and SOL USDⓈ-M perpetual inputs for the BTC-cycle portfolio."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import io
import json
import math
from urllib.parse import urlencode
from zipfile import ZipFile

from . import aiyuan_btc_cycle_perp as btc
from .aiyuan_btc_cycle_inputs import cached


SYMBOLS = ('ETHUSDT', 'SOLUSDT')
ROOT = btc.spot.ROOT / 'eth_sol_roll_inputs'
API = 'https://www.binance.com/fapi/v1/'
FIRST = 1_600_113_600_000  # First full SOL session, 2020-09-14 20:00 UTC.
END = 1_795_118_400_000    # Last frozen BTC close, 2026-11-19 20:00 UTC, exclusive.
DAY = btc.spot.DAY
STEP = btc.STEP
HOUR = DAY // 24
NOV_START, DEC_START = 1667260800000, 1669852800000
SOL_ARCHIVES = {
    'funding': 'fundingRate/SOLUSDT/SOLUSDT-fundingRate-2022-11.zip',
    'marks': 'markPriceKlines/SOLUSDT/1h/SOLUSDT-1h-2022-11.zip',
}


def _archive_path(suffix):
    return ROOT / 'SOLUSDT' / suffix.split('/')[-1]


def _pages(symbol, endpoint):
    for start in range(FIRST, END, 120 * DAY):
        stop = min(start + 120 * DAY, END)
        path = ROOT / symbol / endpoint / f'{start}_{stop}.json'
        query = dict(symbol=symbol, startTime=start, endTime=stop - 1, limit=1000)
        if endpoint != 'fundingRate':
            query['interval'] = '4h'
        yield start, stop, path, API + endpoint + '?' + urlencode(query)


def fetch():
    def page(spec):
        _, _, path, url = spec
        rows = json.loads(cached(path, url))
        if not isinstance(rows, list) or not 0 < len(rows) < 1000:
            raise ValueError(f'Invalid or truncated Binance response: {path}')

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(page, (spec for symbol in SYMBOLS for endpoint in btc.ENDPOINTS
                             for spec in _pages(symbol, endpoint))))
    for suffix in SOL_ARCHIVES.values():
        cached(_archive_path(suffix), 'https://data.binance.vision/data/futures/um/monthly/' + suffix)


def _sol_november(funding, hashes):
    tables = {}
    for name, suffix in SOL_ARCHIVES.items():
        path = _archive_path(suffix)
        payload = path.read_bytes()
        hashes[path.relative_to(ROOT).as_posix()] = hashlib.sha256(payload).hexdigest()
        with ZipFile(io.BytesIO(payload)) as archive:
            with archive.open(path.stem + '.csv') as stream:
                tables[name] = list(csv.DictReader(io.TextIOWrapper(stream, encoding='ascii')))
    # Binance changed this contract's settlement interval from 8h to 4h, then 2h.
    schedule = {round(int(r['calc_time']) / HOUR) * HOUR: float(r['last_funding_rate'])
                for r in tables['funding']}
    observed = {s: float(r['fundingRate']) for s, r in funding.items() if NOV_START <= s < DEC_START}
    if schedule != observed:
        raise ValueError('SOLUSDT: November 2022 funding disagrees with official settlement archive')
    marks = {int(r['open_time']): float(r['open']) for r in tables['marks']}
    if set(marks) != set(range(NOV_START, DEC_START, HOUR)):
        raise ValueError('SOLUSDT: incomplete November 2022 hourly mark price coverage')
    return set(schedule), marks


def read_market(symbol):
    if symbol not in SYMBOLS:
        raise ValueError(f'Unknown contract {symbol}')
    hashes, indexed = {}, {}
    for endpoint in btc.ENDPOINTS:
        index = {}
        for start, stop, path, _ in _pages(symbol, endpoint):
            payload = path.read_bytes()
            hashes[path.relative_to(ROOT).as_posix()] = hashlib.sha256(payload).hexdigest()
            rows = json.loads(payload)
            if not isinstance(rows, list) or not 0 < len(rows) < 1000:
                raise ValueError(f'Invalid page size in {path}')
            for row in rows:
                if endpoint == 'fundingRate':
                    raw = int(row['fundingTime'])
                    stamp = round(raw / HOUR) * HOUR
                    if row['symbol'] != symbol or abs(stamp - raw) >= 1000:
                        raise ValueError(f'Unexpected funding event in {path}: {row}')
                else:
                    stamp = int(row[0])
                    if stamp % STEP or int(row[6]) != stamp + STEP - 1:
                        raise ValueError(f'Invalid 4h candle boundary in {path}: {stamp}')
                if not start <= stamp < stop or stamp in index:
                    raise ValueError(f'Duplicate or off-page {endpoint} timestamp in {path}: {stamp}')
                index[stamp] = row
        indexed[endpoint] = index

    expected = set(range(FIRST, END, STEP))
    trades, marks, funding = (indexed[key] for key in btc.ENDPOINTS)
    if trades.keys() != expected or marks.keys() != expected:
        raise ValueError(f'{symbol}: incomplete trade or mark price history')
    scheduled = {stamp for stamp in expected if stamp % (2 * STEP) == 0}
    hourly_marks = {}
    if symbol == 'SOLUSDT' and FIRST <= NOV_START and END >= DEC_START:
        november, hourly_marks = _sol_november(funding, hashes)
        scheduled = {s for s in scheduled if not NOV_START <= s < DEC_START} | november
    if funding.keys() != scheduled:
        missing = sorted(scheduled - funding.keys())
        extra = sorted(funding.keys() - scheduled)
        raise ValueError(f'{symbol}: unexpected funding coverage, missing={missing[:3]}, extra={extra[:3]}')

    settlements, intrabar = {}, {}
    fallback = hourly_fallback = 0
    for stamp, event in sorted(funding.items()):
        rate = float(event['fundingRate'])
        if event['markPrice']:
            funding_mark = float(event['markPrice'])
        elif stamp in marks:
            funding_mark = float(marks[stamp][1])
            fallback += 1
        else:
            funding_mark = hourly_marks[stamp]
            fallback += 1
            hourly_fallback += 1
        if not (math.isfinite(rate) and 0 < funding_mark < math.inf):
            raise ValueError(f'{symbol}: invalid funding settlement at {stamp}')
        if stamp % STEP == 0:
            settlements[stamp] = (rate, funding_mark)
        else:
            intrabar.setdefault(stamp - stamp % STEP, []).append(
                (int(event['fundingTime']), rate, funding_mark))

    market = []
    for stamp in range(FIRST, END, STEP):
        trade = trades[stamp]
        opening, volume = float(trade[1]), float(trade[5])
        mark, high, low, close = map(float, marks[stamp][1:5])
        if not (0 < opening < math.inf and 0 < volume < math.inf and math.isfinite(close)
                and 0 < low <= min(mark, close) <= max(mark, close) <= high < math.inf):
            raise ValueError(f'{symbol}: invalid price or volume at {stamp}')
        bar = (stamp, opening, volume, mark, low, close, *settlements.get(stamp, (0., mark)))
        market.append((*bar, intrabar[stamp]) if stamp in intrabar else bar)
    return market, dict(bars=len(market), funding_events=len(funding), funding_open_mark_fallbacks=fallback,
                        intrabar_funding_events=len(funding) - len(settlements),
                        hourly_open_mark_fallbacks=hourly_fallback,
                        input_sha256=hashes)


def load_market():
    market, evidence = {}, {}
    for symbol in SYMBOLS:
        market[symbol], evidence[symbol] = read_market(symbol)
    return market, evidence


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='freeze missing public exchange pages first')
    if parser.parse_args().fetch:
        fetch()
    _, evidence = load_market()
    print(json.dumps({s: {k: v for k, v in item.items() if k != 'input_sha256'}
                      for s, item in evidence.items()}, indent=2))
