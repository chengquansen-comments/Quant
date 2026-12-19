"""Bounded official research fetch; immutable evidence, no shared data or trading I/O."""
import argparse
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request

from tools.data_center.sources import credentials
from tools.data_center.storage import UTC, atomic_write, canonical

ROOT = Path(__file__).resolve().parents[2]
START, END = '2016-01-04', '2026-10-14'
MACRO_START = '2015-01-01'
SYMBOLS = ('SOXS', 'SOXX', 'QQQ', 'SPY')
SERIES = ('DFII10', 'DTWEXBGS', 'NFCI', 'BAMLH0A0HYM2')


def sha(body):
    return hashlib.sha256(body).hexdigest()


def macro_rows(payload, start=MACRO_START, end=END):
    rows = payload.get('observations')
    if (not isinstance(rows, list) or payload.get('offset') != 0
            or payload.get('count') != len(rows)):
        raise ValueError('INCOMPLETE_FRED_RESPONSE')
    dates = [r['date'] for r in rows]
    if dates != sorted(set(dates)):
        raise ValueError('DUPLICATE_OR_UNSORTED_FRED')
    values, missing = [], []
    for row in rows:
        day = row['date']
        if dt.date.fromisoformat(day).isoformat() != day or not start <= day <= end:
            raise ValueError('FRED_DATE_OUTSIDE_REQUEST')
        if row['value'] == '.':
            missing.append(day)
            continue
        value = float(row['value'])
        if not math.isfinite(value):
            raise ValueError('NONFINITE_FRED_VALUE')
        values.append(dict(date=day, value=value))
    return dict(rows=values, missing_value_dates=missing, count=len(values),
                first=values[0]['date'] if values else None,
                last=values[-1]['date'] if values else None,
                historical_pit=False, published_at=None,
                visibility='CURRENT_VINTAGE_RELEASE_LAG_PROXY_NOT_PIT')


def collect():
    now = dt.datetime.now(UTC)
    folder = ROOT / 'data/local/soxs_template/decade_inputs' / now.strftime('%Y%m%dT%H%M%S_%fZ')
    keys = credentials(ROOT / 'config.agent.yaml')
    if not all(keys.get(k) for k in ('APCA_API_KEY_ID', 'APCA_API_SECRET_KEY', 'FRED_API_KEY')):
        raise ValueError('OFFICIAL_RESEARCH_CREDENTIALS_MISSING')
    proxy = keys.get('proxy')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler(
        {'http': proxy, 'https': proxy} if proxy else {}))
    manifest = dict(version=1, start=START, end=END, macro_start=MACRO_START,
        retrieved_at=now.isoformat(), feed='sip', orders_enabled=False,
        historical_pit=False, shared_data_modified=False, requests=[])

    def fetch(kind, base, params, headers=None):
        public_url = base + '?' + urllib.parse.urlencode(params)
        url = public_url
        if kind.startswith('macro_'):
            url += '&api_key=' + urllib.parse.quote(str(keys['FRED_API_KEY']), safe='')
        request = urllib.request.Request(url, headers={
            'User-Agent': 'QuantSaaS-decade-research/1.0', **(headers or {})})
        response = None
        for attempt in range(2):
            try:
                response = opener.open(request, timeout=40)
                break
            except urllib.error.HTTPError as exc:
                response = exc
                break
            except Exception as exc:
                if attempt:
                    raise RuntimeError('OFFICIAL_REQUEST_FAILED:' + kind + ':' + type(exc).__name__) from None
        with response:
            body = response.read()
            status = response.code
            record = dict(kind=kind, url=public_url, status=status,
                response_date=response.headers.get('Date'), sha256=sha(body))
        if any(str(keys[k]).encode() in body for k in ('APCA_API_KEY_ID', 'APCA_API_SECRET_KEY', 'FRED_API_KEY')):
            raise ValueError('RESPONSE_CONTAINS_CREDENTIAL')
        name = 'raw/' + record['sha256'] + '.json'
        atomic_write(folder / name, body)
        manifest['requests'].append({**record, 'path': name})
        if status != 200:
            raise RuntimeError('OFFICIAL_HTTP_' + str(status) + ':' + kind)
        payload = json.loads(body)
        print(json.dumps(dict(source=kind, status=status, bytes=len(body)), ensure_ascii=False), flush=True)
        return payload

    headers = {'APCA-API-KEY-ID': str(keys['APCA_API_KEY_ID']),
               'APCA-API-SECRET-KEY': str(keys['APCA_API_SECRET_KEY'])}
    try:
        for adjustment in ('raw', 'split'):
            token, seen = None, set()
            for page in range(8):
                params = dict(symbols=','.join(SYMBOLS), timeframe='1Day', start=START+'T00:00:00Z',
                    end=(dt.date.fromisoformat(END)+dt.timedelta(days=1)).isoformat()+'T00:00:00Z',
                    adjustment=adjustment, feed='sip', sort='asc', limit=10000)
                if token:
                    params['page_token'] = token
                payload = fetch('alpaca_'+adjustment, 'https://data.alpaca.markets/v2/stocks/bars', params, headers)
                token = payload.get('next_page_token')
                if not token:
                    break
                if token in seen:
                    raise ValueError('REPEATED_ALPACA_PAGE_TOKEN')
                seen.add(token)
            else:
                raise ValueError('ALPACA_PAGE_BUDGET_EXCEEDED')
        token, seen = None, set()
        for page in range(8):
            params = dict(symbols=','.join(SYMBOLS), types='cash_dividend,forward_split,reverse_split',
                start=START, end=(dt.date.fromisoformat(END)+dt.timedelta(days=120)).isoformat(),
                limit=1000, sort='asc')
            if token:
                params['page_token'] = token
            payload = fetch('alpaca_actions', 'https://data.alpaca.markets/v1/corporate-actions', params, headers)
            token = payload.get('next_page_token')
            if not token:
                break
            if token in seen:
                raise ValueError('REPEATED_ACTION_PAGE_TOKEN')
            seen.add(token)
        else:
            raise ValueError('ACTION_PAGE_BUDGET_EXCEEDED')
        for name in SERIES:
            fetch('macro_'+name, 'https://api.stlouisfed.org/fred/series/observations',
                dict(series_id=name, observation_start=MACRO_START, observation_end=END,
                     file_type='json', sort_order='asc', limit=100000, offset=0))
    except Exception as exc:
        atomic_write(folder/'failed.json', canonical({**manifest, 'status':'FAILED', 'error':str(exc)}))
        raise
    manifest['status'] = 'FETCHED_REQUIRES_AUDIT'
    manifest['content_sha256'] = sha(canonical(manifest))
    path = folder/'manifest.json'
    atomic_write(path, canonical(manifest))
    load_inputs(path)
    return path


def load_inputs(path):
    path = Path(path).resolve()
    manifest = json.loads(path.read_bytes())
    identity = {k:v for k,v in manifest.items() if k != 'content_sha256'}
    if sha(canonical(identity)) != manifest.get('content_sha256'):
        raise ValueError('DECADE_MANIFEST_HASH_MISMATCH')
    if (manifest.get('version') != 1 or manifest.get('start') != START
            or manifest.get('end') != END or manifest.get('macro_start') != MACRO_START
            or manifest.get('feed') != 'sip' or manifest.get('historical_pit') is not False
            or manifest.get('orders_enabled') is not False):
        raise ValueError('DECADE_MANIFEST_CONTRACT')
    inputs = dict(raw={s:[] for s in SYMBOLS}, split={s:[] for s in SYMBOLS}, actions={}, macro={})
    pages = {}
    for request in manifest['requests']:
        kind, digest = request['kind'], request['sha256']
        if request['status'] != 200 or request['path'] != 'raw/'+digest+'.json':
            raise ValueError('INVALID_DECADE_EVIDENCE_PATH')
        body = (path.parent / request['path']).read_bytes()
        if sha(body) != digest:
            raise ValueError('DECADE_RAW_HASH_MISMATCH')
        payload = json.loads(body)
        if kind in ('alpaca_raw','alpaca_split'):
            for symbol, rows in payload['bars'].items():
                if symbol not in SYMBOLS:
                    raise ValueError('UNKNOWN_ALPACA_SYMBOL')
                inputs[kind[7:]][symbol].extend(rows)
        elif kind == 'alpaca_actions':
            for name, rows in payload['corporate_actions'].items():
                if name not in ('cash_dividends','forward_splits','reverse_splits'):
                    raise ValueError('UNKNOWN_ACTION_TYPE')
                inputs['actions'].setdefault(name, []).extend(rows)
        elif kind.startswith('macro_') and kind[6:] in SERIES:
            name = kind[6:]
            if name in inputs['macro']:
                raise ValueError('DUPLICATE_MACRO_REQUEST')
            inputs['macro'][name] = macro_rows(payload)
        else:
            raise ValueError('UNKNOWN_DECADE_SOURCE')
        if kind.startswith('alpaca_'):
            if kind in pages and not pages[kind]:
                raise ValueError('PAGE_AFTER_FINAL_PAGE')
            pages[kind] = payload.get('next_page_token')
    if set(inputs['macro']) != set(SERIES) or set(pages) != {'alpaca_raw','alpaca_split','alpaca_actions'} or any(pages.values()):
        raise ValueError('DECADE_INPUTS_INCOMPLETE')
    return manifest, inputs


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--collect', action='store_true', required=True)
    parser.parse_args()
    print(json.dumps({'manifest':str(collect())}, ensure_ascii=False))
