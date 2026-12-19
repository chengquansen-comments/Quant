"""Freeze Binance ETH/SOL hourly trade and mark candles for the JM1 replay."""
import argparse
import hashlib
import json
import math
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode

from . import eth_sol_roll_inputs as frozen
from .aiyuan_btc_cycle_inputs import cached


HOUR = 3_600_000
FIRST = 1_601_841_600_000  # 2020-10-04 20:00 UTC, JM1 full-window start.
END = frozen.END
ROOT = frozen.ROOT.parent / 'eth_sol_hourly_inputs'
ENDPOINTS = ('klines', 'markPriceKlines')
PAGE_HOURS = 900


def pages():
    width = PAGE_HOURS * HOUR
    for symbol in frozen.SYMBOLS:
        for source in ENDPOINTS:
            for start in range(FIRST, END, width):
                end = min(start + width, END)
                params = urlencode(dict(symbol=symbol, interval='1h', startTime=start, endTime=end - 1, limit=1000))
                yield symbol, source, start, end, ROOT / symbol / source / f'{start}_{end}.json', frozen.API + source + '?' + params


def parse(blob, start, end):
    rows = json.loads(blob)
    if not isinstance(rows, list) or len(rows) != (end - start) // HOUR:
        raise ValueError(f'Incomplete hourly page for {start}–{end}')
    for t, row in zip(range(start, end, HOUR), rows, strict=True):
        if int(row[0]) != t or int(row[6]) != t + HOUR - 1:
            raise ValueError(f'Unexpected hour boundary at {t}')
        open_, high, low, close, volume = map(float, row[1:6])
        if not (0 < low <= min(open_, close) <= max(open_, close) <= high < math.inf
                and math.isfinite(volume) and volume >= 0):
            raise ValueError(f'Invalid hourly market data at {t}')
        yield (t, open_, high, low, close, volume)


def fetch():
    def page(spec):
        _, _, start, end, path, url = spec
        data = cached(path, url)
        list(parse(data, start, end))

    specs = list(pages())
    with ThreadPoolExecutor(max_workers=8) as pool:
        for i, _ in enumerate(pool.map(page, specs), 1):
            if i % 50 == 0 or i == len(specs):
                print(f'Hourly pages frozen: {i}/{len(specs)}', flush=True)


def load_markets(four_hour):
    indexed = {s: {source: {} for source in ENDPOINTS} for s in frozen.SYMBOLS}
    evidence = {}
    for symbol, source, start, end, path, _ in pages():
        data = path.read_bytes()
        evidence[path.relative_to(ROOT).as_posix()] = hashlib.sha256(data).hexdigest()
        indexed[symbol][source].update((row[0], row) for row in parse(data, start, end))
    out, differences = {}, {}
    for symbol in frozen.SYMBOLS:
        trades, marks = (indexed[symbol][key] for key in ENDPOINTS)
        funding = {}
        for row in four_hour[symbol]:
            t, opening, _, mark, low, close, rate, funding_mark = row[:8]
            if not FIRST <= t < END:
                continue
            hours = [marks[t + k * HOUR] for k in range(4)]
            hourly = (trades[t][1], hours[0][1], min(r[3] for r in hours), hours[-1][4])
            for field, parent, observed in zip(('trade_open', 'mark_open', 'mark_low', 'mark_close'),
                                               (opening, mark, low, close), hourly, strict=True):
                if parent != observed:
                    differences.setdefault(symbol, []).append(dict(
                        timestamp=t, field=field, four_hour=parent, hourly=observed))
            if rate:
                funding[t] = (rate, funding_mark)
            if len(row) == 9:
                for actual, hourly_rate, basis in row[8]:
                    hour = round(actual / HOUR) * HOUR
                    if abs(hour - actual) >= 1000 or hour in funding:
                        raise ValueError(f'Unexpected funding boundary for {symbol}: {actual}')
                    funding[hour] = (hourly_rate, basis)
        out[symbol] = [(t, trades[t][1], trades[t][5], mark, low, close, *funding.get(t, (0., mark)))
                       for t, (_, mark, _, low, close, _) in marks.items()]
    return out, evidence, differences


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='download missing hourly pages')
    if parser.parse_args().fetch:
        fetch()
    four_hour, _ = frozen.load_market()
    market, hashes, differences = load_markets(four_hour)
    print({s: len(rows) for s, rows in market.items()}, 'pages:', len(hashes),
          'four-hour differences:', {s: len(items) for s, items in differences.items()})
