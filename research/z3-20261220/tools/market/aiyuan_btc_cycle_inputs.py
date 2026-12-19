"""Fetch public inputs for the AIYuan BTC cycle replica."""
import datetime as dt
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from tools.data_center.storage import atomic_write


ROOT = Path(__file__).resolve().parents[2] / 'data/local/market_research/aiyuan_btc_cycle_aligned_inputs'
FIRST = dt.datetime(2015, 7, 21, 20, tzinfo=dt.timezone.utc)
LAST = dt.datetime(2026, 9, 2, 20, tzinfo=dt.timezone.utc)
COINBASE = 'https://api.exchange.coinbase.com/products/BTC-USD/candles'
GUIDE = 'https://aiyuan.ai/signals/guide/c/553ff210-39b9-49f0-b996-05eae5ee0c21'


def cached(path, url):
    if path.is_file():
        return path.read_bytes()
    for attempt in range(4):
        try:
            with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=25) as response:
                content = response.read()
            if not content:
                raise ValueError(f'Empty response: {url}')
            atomic_write(path, content)
            return content
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def fetch():
    etf = 'https://query1.finance.yahoo.com/v8/finance/chart/'
    window = '?period1=1704067200&period2=1788470000&interval=1d&events=div%2Csplits'
    inputs = {'guide.html': GUIDE,
              'brief.json': 'https://aiyuan.ai/guides/btc-cycle-v1-brief.json',
              'coinmetrics.csv': 'https://raw.githubusercontent.com/coinmetrics/data/master/csv/btc.csv',
              'IBIT.json': etf + 'IBIT' + window, 'BITU.json': etf + 'BITU' + window,
              'BTCUSD.json': etf + 'BTC-USD?period1=1410912000&period2=1712188800&interval=1d',
              'effr.json': ('https://markets.newyorkfed.org/api/rates/unsecured/effr/search.json'
                            '?startDate=2016-12-20&endDate=2024-04-02')}
    lock = threading.Lock()
    next_slot = 0.

    def candle_page(start):
        nonlocal next_slot
        end = min(start + dt.timedelta(days=12), LAST)
        path = ROOT / 'hourly' / (start.date().isoformat() + '.json')
        if not path.is_file():
            with lock:
                delay = max(0., next_slot - time.monotonic())
                next_slot = time.monotonic() + delay + .24
            time.sleep(delay)
        query = urlencode(dict(start=start.isoformat(), end=end.isoformat(), granularity=3600))
        result = json.loads(cached(path, COINBASE + '?' + query))
        if not isinstance(result, list) or not result:
            raise ValueError(f'Invalid hourly page: {start}')
        return len(result)

    starts = [FIRST + dt.timedelta(days=i) for i in range(0, (LAST - FIRST).days, 12)]
    with ThreadPoolExecutor(max_workers=10) as pool:
        files = {name: pool.submit(cached, ROOT / name, url) for name, url in inputs.items()}
        pages = list(pool.map(candle_page, starts))
        for name, task in files.items():
            print(name, len(task.result()), flush=True)
    print(len(pages), 'hourly pages', ROOT, flush=True)


if __name__ == '__main__':
    fetch()
