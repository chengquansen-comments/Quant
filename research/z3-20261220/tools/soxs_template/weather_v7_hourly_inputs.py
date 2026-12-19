"""Freeze split-adjusted ETF half-hour quotes for the V7 hourly research."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import gzip
from http.client import IncompleteRead
import json
import os
from pathlib import Path
from urllib.error import URLError
from itertools import product

from tools.data_center.sources import credentials, upstream
from tools.data_center.storage import atomic_write, canonical
from . import d1_inputs as sip
from . import weather_independent_v7 as v7
from . import weather_v3_capped_overnight as mark_source
from .backtest_catalog import read_json
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


PATH = v7.ROOT/'v7_hourly_inputs/sip_proxy_v1'
ASSETS = ('SOXS', 'SOXL', 'SPY')
FIRST, LAST = '2017-01-01', '2026-07-28'


def fetch():
    config = credentials(Path(__file__).resolve().parents[2]/'config.agent.yaml')
    auth = tuple(config.get(k) for k in ('APCA_API_KEY_ID', 'APCA_API_SECRET_KEY'))
    if not all(auth):
        raise ValueError('SIP market-data credentials unavailable')
    if proxy := config.get('proxy'):
        os.environ['HTTPS_PROXY'] = proxy
    api = upstream('broad_universe')
    query = local_variant(sip.query, 'len(pages) >= 25', 'len(pages) >= 100')
    starts = [f'{y:04}-{m:02}-01' for y in range(2017, 2027) for m in (1, 7)]
    ends = [f'{y:04}-{m:02}-{day:02}' for y in range(2017, 2027) for m, day in ((6, 30), (12, 31))]
    spans = [(start, min(end, LAST)) for start, end in zip(starts, ends, strict=True)]

    def capture(bounds):
        left, right = bounds
        path = PATH/f'{left}_{right}.json.gz'
        start, end = left+'T00:00:00Z', right+'T23:59:59Z'
        if not path.is_file():
            for attempt in range(4):
                try:
                    payload = query(api, auth, ASSETS, '30Min', start, end)
                    break
                except (IncompleteRead, URLError, TimeoutError, json.JSONDecodeError):
                    if attempt == 3:
                        raise
            atomic_write(path, gzip.compress(canonical(payload), mtime=0))
        payload = json.loads(gzip.decompress(path.read_bytes()))
        expected = dict(symbols=','.join(ASSETS), timeframe='30Min', start=start, end=end,
                        adjustment='split', feed='sip')
        if any(payload['request'].get(k) != v for k, v in expected.items()) or payload['pages'][-1]['next_page_token']:
            raise ValueError(f'SIP page identity or coverage mismatch for {left}/{right}')
        print('SIP', left, right, flush=True)
        return str(path), sha(path)

    with ThreadPoolExecutor(max_workers=7) as pool:
        files = dict(pool.map(capture, spans))
    save(PATH, 'manifest.json', dict(files=files, assets=ASSETS, scope=(FIRST, LAST), timeframe='30Min'))


def load(files):
    bars = {a: {} for a in ASSETS}
    for path in files:
        payload = json.loads(gzip.decompress(Path(path).read_bytes()))
        for page in payload['pages']:
            for asset, rows in page['bars'].items():
                for row in rows:
                    timestamp = int(datetime.fromisoformat(row['t']).timestamp()*1000)
                    if timestamp in bars[asset] or int(row['n']) <= 0:
                        raise ValueError(f'Invalid SIP bar {asset}/{timestamp}')
                    bars[asset][timestamp] = sip.bar_prices(row)
    return bars


def native_marks(calendar):
    days = {d for d in calendar if d >= v7.v6.V5.FIRST}
    minutes = {i for d in days for i in range(*calendar[d], 60_000)}
    proxy = credentials(Path(__file__).resolve().parents[2]/'config.agent.yaml').get('proxy')
    slots = [f'2026-{m:02}' for m in range(7, 11)]
    slots += [d for d in sorted(days) if '2026-11-01' <= d <= '2026-11-20']
    bars, evidence = {a: {} for a in ASSETS}, {}
    def archive(pair):
        asset, rows, hashes = mark_source._archive(*pair, proxy)
        return asset, {r['time']: (r['open'], r['close']) for r in rows if r['time'] in minutes}, hashes

    with ThreadPoolExecutor(max_workers=2) as pool:
        for asset, rows, hashes in pool.map(archive, product(ASSETS, slots)):
            bars[asset].update(rows)
            evidence.update(hashes)
    for _, day, directory in v7.v6.BASE.gap_study.RECENT_INPUTS:
        path = v7.ROOT/'reports'/directory/'binance_completed_session.json'
        raw = read_json(path)
        if raw['as_of'] != day:
            raise ValueError(f'Native mark identity mismatch {day}')
        for asset in ASSETS:
            bars[asset].update((r['time'], (r['open'], r['close']))
                               for r in raw['assets'][asset]['markPriceKlines'])
        evidence[str(path)] = sha(path)
    if any(set(tape) != minutes for tape in bars.values()):
        raise ValueError('Native regular minute mark coverage mismatch')
    return bars, evidence


if __name__ == '__main__':
    fetch()
