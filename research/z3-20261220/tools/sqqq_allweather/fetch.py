"""Read-only Alpaca research snapshots; no broker orders or shared-data changes."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import urllib.parse

from tools.data_center.sources import credentials, upstream
from tools.data_center.storage import atomic_write, canonical

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'data/local/sqqq_allweather'
SYMBOLS = ('SQQQ', 'QQQ', 'IEF', 'TLT', 'GLD', 'DBC', 'BIL')
START, END = '2016-10-14', '2026-10-16'


def main():
    config = credentials(ROOT / 'config.agent.yaml')
    if config.get('proxy'):
        os.environ['HTTP_PROXY'] = os.environ['HTTPS_PROXY'] = config['proxy']
    api = upstream('broad_universe')
    manifest = {'start': START, 'end': END, 'feed': 'sip', 'sha256': {},
                'retrieved_at': dt.datetime.now(dt.timezone.utc).isoformat()}
    for adjustment in ('raw', 'split', 'all'):
        rows = {s: [] for s in SYMBOLS}
        token = None
        while True:
            query = dict(symbols=','.join(SYMBOLS), timeframe='1Day', start=START+'T00:00:00Z',
                         end='2026-10-17T00:00:00Z', feed='sip', adjustment=adjustment, limit=10000)
            if token:
                query['page_token'] = token
            payload = api.request_json('https://data.alpaca.markets/v2/stocks/bars?'+
                                     urllib.parse.urlencode(query), config['APCA_API_KEY_ID'],
                                     config['APCA_API_SECRET_KEY'])
            for symbol, bars in payload['bars'].items():
                rows[symbol].extend(bars)
            token = payload.get('next_page_token')
            if not token:
                break
        data = canonical(rows)
        name = adjustment+'.json'
        atomic_write(OUT / 'inputs' / name, data)
        manifest['sha256'][name] = hashlib.sha256(data).hexdigest()
        print(adjustment, {s: len(r) for s, r in rows.items()}, flush=True)
    actions, token = [], None
    while True:
        query = dict(symbols=','.join(SYMBOLS), types='cash_dividend', start=START, end=END, limit=1000)
        if token:
            query['page_token'] = token
        payload = api.request_json('https://data.alpaca.markets/v1/corporate-actions?'+
                                 urllib.parse.urlencode(query), config['APCA_API_KEY_ID'],
                                 config['APCA_API_SECRET_KEY'])
        actions.extend(payload['corporate_actions'].get('cash_dividends', []))
        token = payload.get('next_page_token')
        if not token:
            break
    data = canonical(actions)
    atomic_write(OUT / 'inputs/dividends.json', data)
    manifest['sha256']['dividends.json'] = hashlib.sha256(data).hexdigest()
    atomic_write(OUT / 'inputs/manifest.json', canonical(manifest))
    print('dividends', len(actions), flush=True)


if __name__ == '__main__':
    main()
