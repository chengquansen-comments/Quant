"""Load BTCUSDT USD-M trade/mark hours and frozen funding on the JM7 clock."""
import argparse
import hashlib
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode

from . import aiyuan_btc_cycle_perp as perp
from . import eth_sol_hourly_inputs as hourly
from .aiyuan_btc_cycle_inputs import cached


BTC = 'BTCUSDT'
ROOT = hourly.ROOT.parent / 'jm7_btc_inputs'
FIRST, END, HOUR = hourly.FIRST, hourly.END, hourly.HOUR


def pages():
    width = hourly.PAGE_HOURS * HOUR
    for source in hourly.ENDPOINTS:
        for start in range(FIRST, END, width):
            stop = min(start + width, END)
            params = urlencode(dict(symbol=BTC, interval='1h', startTime=start, endTime=stop - 1, limit=1000))
            yield source, start, stop, ROOT / source / f'{start}_{stop}.json', hourly.frozen.API + source + '?' + params


def fetch():
    def download(item):
        _, start, stop, path, url = item
        list(hourly.parse(cached(path, url), start, stop))

    batch = list(pages())
    with ThreadPoolExecutor(max_workers=8) as pool:
        for i, _ in enumerate(pool.map(download, batch), 1):
            if i % 30 == 0 or i == len(batch):
                print(f'BTCUSDT hourly pages frozen: {i}/{len(batch)}', flush=True)


def load():
    rows = {source: {} for source in hourly.ENDPOINTS}
    evidence = {}
    for source, start, stop, path, _ in pages():
        blob = path.read_bytes()
        evidence[path.relative_to(ROOT.parent).as_posix()] = hashlib.sha256(blob).hexdigest()
        rows[source].update((row[0], row) for row in hourly.parse(blob, start, stop))
    funding_rows, audit = perp.read_market(END)
    evidence.update({f'{perp.ROOT.name}/{p}': digest for p, digest in audit['input_sha256'].items()})
    trades, marks = (rows[key] for key in hourly.ENDPOINTS)
    four = {row[0]: row for row in funding_rows if FIRST <= row[0] < END}
    market = [(t, trades[t][1], trades[t][5], mark, low, close,
               *(four[t][6:8] if t in four else (0., mark)))
              for t, (_, mark, _, low, close, _) in marks.items()]
    return market, list(four.values()), evidence


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='download missing hourly pages')
    if parser.parse_args().fetch:
        fetch()
    market, _, evidence = load()
    print(f'BTCUSDT: {len(market)} hours, {len(evidence)} input hashes')
