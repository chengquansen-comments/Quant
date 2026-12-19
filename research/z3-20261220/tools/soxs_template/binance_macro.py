"""Public Binance commodity index observations, collected separately from read-only reports."""
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import urllib.parse
import urllib.request

from tools.data_center.sources import credentials
from tools.data_center.storage import UTC, canonical, atomic_write, failure_reason

ROOT = Path('H:/Quant/data/local/soxs_template/binance_macro')
DAY = 86400000
PAIRS = {'BN_WTI': 'CLUSDT', 'BN_BRENT': 'BZUSDT', 'BN_GOLD': 'XAUUSDT', 'BN_UVXY': 'UVXYUSDT'}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def validate_identity(metadata, pair):
    rows = [s for s in metadata['symbols'] if s['symbol'] == pair]
    require(len(rows) == 1, 'BINANCE_IDENTITY_MISSING_OR_AMBIGUOUS:' + pair)
    item = rows[0]
    expected_type = 'EQUITY' if pair == 'UVXYUSDT' else 'COMMODITY'
    require(item['status'] == 'TRADING' and item['pair'] == pair and item['quoteAsset'] == 'USDT'
            and item['contractType'] == 'TRADIFI_PERPETUAL' and item['underlyingType'] == expected_type,
            'BINANCE_UNDERLYING_IDENTITY_MISMATCH:' + pair)


def completed_values(payload, server_time):
    require(isinstance(payload, list), 'BINANCE_INVALID_KLINES')
    rows = []
    for bar in payload:
        require(len(bar) >= 7, 'BINANCE_BAD_KLINE_SCHEMA')
        opened, closed = int(bar[0]), int(bar[6])
        if closed >= server_time:
            continue
        require(opened % DAY == 0 and closed == opened + DAY - 1, 'BINANCE_BAD_UTC_DAILY_BOUNDARY')
        o, h, l, c = map(float, bar[1:5])
        require(all(math.isfinite(v) for v in (o, h, l, c)) and 0 < l <= min(o, c) <= max(o, c) <= h,
                'BINANCE_INVALID_OHLC')
        rows.append((opened, c))
    require(rows == sorted(set(rows)) and len({r[0] for r in rows}) == len(rows), 'BINANCE_DUPLICATE_OR_UNSORTED')
    require(len(rows) >= 2 and rows[-1][0] == (server_time // DAY - 1) * DAY
            and rows[-2][0] == rows[-1][0] - DAY, 'BINANCE_MISSING_LATEST_COMPLETE_DAYS')
    return rows[-2:]


def collect(root=ROOT, fetch=None, now=None):
    now = now or dt.datetime.now(UTC)
    if fetch is None:
        config = credentials('H:/Quant/config.agent.yaml')
        if config.get('proxy'):
            os.environ['HTTP_PROXY'] = os.environ['HTTPS_PROXY'] = config['proxy']
        def fetch(endpoint, params):
            url = 'https://fapi.binance.com' + endpoint + '?' + urllib.parse.urlencode(params)
            with urllib.request.urlopen(url, timeout=30) as response:
                return json.load(response)
    raw_refs = {}
    def get(name, endpoint, params):
        payload = fetch(endpoint, params)
        body = canonical(dict(endpoint=endpoint, params=params, payload=payload))
        digest = hashlib.sha256(body).hexdigest()
        atomic_write(root / 'raw' / (digest + '.json'), body)
        raw_refs[name] = digest
        return payload
    result = {'status': 'BLOCKED', 'series': {}, 'raw_sha256': raw_refs, 'orders_enabled': False}
    try:
        server = int(get('clock', '/fapi/v1/time', {})['serverTime'])
        require(abs(server - int(now.timestamp() * 1000)) <= 120000, 'BINANCE_CLOCK_DIVERGENCE')
        info = get('metadata', '/fapi/v1/exchangeInfo', {})
        result['server_time'] = server
        for name, pair in PAIRS.items():
            try:
                validate_identity(info, pair)
                payload = get(name, '/fapi/v1/indexPriceKlines', {'pair': pair, 'interval': '1d', 'limit': 4})
                values = completed_values(payload, server)
                result['series'][name] = dict(status='PASS_CURRENT_OBSERVED_ONLY', symbol=pair,
                    source='Binance USD-M TradFi contract index price', price_type='indexPriceKlines',
                    observation_date=dt.datetime.fromtimestamp(values[-1][0] / 1000, UTC).date().isoformat(),
                    value=values[-1][1], day_return_pct=(values[-1][1] / values[-2][1] - 1) * 100,
                    unit='Binance index quote; USDT contract reference', timezone='UTC',
                    published_at=None, visibility='FIRST_OBSERVED; NOT_FRED_OR_LBMA_FIXING',
                    historical_pit='NOT_CLAIMED')
            except Exception as exc:
                result['series'][name] = dict(status='BLOCKED', symbol=pair, reason=failure_reason(exc))
        if all(v['status'] != 'BLOCKED' for v in result['series'].values()):
            result['status'] = 'PASS_CURRENT_OBSERVED_ONLY'
    except Exception as exc:
        result['error'] = failure_reason(exc)
    result['available_at'] = max(int(now.timestamp() * 1000), int(dt.datetime.now(UTC).timestamp() * 1000))
    body = canonical(result)
    digest = hashlib.sha256(body).hexdigest()
    atomic_write(root / 'snapshots' / (digest + '.json'), body)
    atomic_write(root / 'latest.json', canonical({'sha256': digest}))
    return result


def read_snapshot(as_of, root=ROOT):
    try:
        digest = json.loads((root / 'latest.json').read_bytes())['sha256']
        require(len(digest) == 64 and all(c in '0123456789abcdef' for c in digest), 'BAD_SNAPSHOT_HASH')
        body = (root / 'snapshots' / (digest + '.json')).read_bytes()
        require(hashlib.sha256(body).hexdigest() == digest, 'BINANCE_SNAPSHOT_HASH_MISMATCH')
        snap = json.loads(body)
        require(snap['available_at'] <= as_of, 'BINANCE_SNAPSHOT_NOT_YET_VISIBLE')
        raw = {}
        for name, sha in snap['raw_sha256'].items():
            require(len(sha) == 64 and all(c in '0123456789abcdef' for c in sha), 'BAD_RAW_HASH')
            data = (root / 'raw' / (sha + '.json')).read_bytes()
            require(hashlib.sha256(data).hexdigest() == sha, 'BINANCE_RAW_HASH_MISMATCH')
            raw[name] = json.loads(data)
        for name, pair in PAIRS.items():
            require(snap['series'].get(name, {}).get('status') == 'PASS_CURRENT_OBSERVED_ONLY',
                    'BINANCE_COLLECTION_BLOCKED:' + name)
            validate_identity(raw['metadata']['payload'], pair)
            require(raw[name]['endpoint'] == '/fapi/v1/indexPriceKlines'
                    and raw[name]['params'] == {'pair': pair, 'interval': '1d', 'limit': 4}, 'BINANCE_REQUEST_MISMATCH')
            # A bar open when fetched must never become complete as the cache ages.
            values = completed_values(raw[name]['payload'], snap['server_time'])
            require(values[-1][0] == (as_of // DAY - 1) * DAY, 'BINANCE_CACHE_STALE')
            day = dt.datetime.fromtimestamp(values[-1][0] / 1000, UTC).date().isoformat()
            require(snap['series'][name]['value'] == values[-1][1]
                    and snap['series'][name]['observation_date'] == day, 'BINANCE_VALUE_MISMATCH')
            snap['series'][name]['available_at'] = snap['available_at']
        return snap
    except Exception as exc:
        return {'status': 'BLOCKED', 'series': {name: {'status': 'BLOCKED', 'symbol': pair,
                'reason': failure_reason(exc)} for name, pair in PAIRS.items()}}


if __name__ == '__main__':
    report = collect()
    print(json.dumps({'binance_macro': report['status'], 'series': report['series']}, ensure_ascii=False))
    raise SystemExit(2 if report['status'] == 'BLOCKED' else 0)
