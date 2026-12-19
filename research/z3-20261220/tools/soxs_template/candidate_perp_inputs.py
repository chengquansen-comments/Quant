"""Bounded public SOXSUSDT inputs; immutable evidence, no credentials or orders."""
import concurrent.futures
import csv
import datetime as dt
import hashlib
import io
import json
from pathlib import Path
import urllib.error
import urllib.request
import zipfile

from tools.data_center.storage import UTC, atomic_write, canonical
from .perp_funding_archives import parse_archive

ROOT = Path(__file__).resolve().parents[2] / 'data/local/soxs_template'
FUNDING = ROOT / 'perp_funding/archives_20261102T093628_985123Z'
SYMBOL = 'SOXSUSDT'
START_MS = 1784192700000
END_MS = int(dt.datetime(2026, 8, 7, tzinfo=UTC).timestamp() * 1000) - 1


def sha(body):
    return hashlib.sha256(body).hexdigest()


def parse_klines(body, checksum, filename):
    tokens = checksum.decode('ascii').strip().split()
    if len(tokens) != 2 or tokens[1].lstrip('*') != filename or tokens[0] != sha(body):
        raise ValueError('KLINE_CHECKSUM_MISMATCH')
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        expected = filename[:-4] + '.csv'
        if z.namelist() != [expected] or z.getinfo(expected).file_size > 30_000_000:
            raise ValueError('KLINE_MEMBER_INVALID')
        reader = csv.DictReader(io.StringIO(z.read(expected).decode('utf-8-sig')))
        if not {'open_time', 'open', 'high', 'low', 'close', 'close_time'} <= set(reader.fieldnames or []):
            raise ValueError('KLINE_SCHEMA')
        rows = []
        for r in reader:
            t = int(r['open_time'])
            if int(r['close_time']) != t + 59999 or t % 60000:
                raise ValueError('KLINE_INTERVAL')
            rows.append(dict(time=t, **{k: float(r[k]) for k in ('open', 'high', 'low', 'close')}))
    if [r['time'] for r in rows] != sorted({r['time'] for r in rows}):
        raise ValueError('KLINE_ORDER')
    return rows


def collect():
    folder = ROOT / 'candidate_perp_inputs' / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    folder.mkdir(parents=True)
    requests = []
    urls = []
    for kind in ('klines', 'markPriceKlines'):
        for month in ('2026-07', '2026-08'):
            name = f'{SYMBOL}-1m-{month}.zip'
            base = f'https://data.binance.vision/data/futures/um/monthly/{kind}/{SYMBOL}/1m/{name}'
            urls.extend([(f'{kind}/{name}', base), (f'{kind}/{name}.CHECKSUM', base + '.CHECKSUM')])
    urls.append(('funding_rest.json', f'https://fapi.binance.com/fapi/v1/fundingRate?symbol={SYMBOL}&startTime={START_MS}&endTime={END_MS}&limit=1000'))

    def get(item):
        name, url = item
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(url, timeout=18) as response:
                body = response.read(20_000_001)
                if len(body) > 20_000_000:
                    raise ValueError('RESPONSE_TOO_LARGE')
                status = response.status
            atomic_write(folder / name, body)
            return dict(path=name, url=url, status=status, sha256=sha(body), bytes=len(body))
        except Exception as exc:
            return dict(path=name, url=url, status=getattr(exc, 'code', None), error=type(exc).__name__)

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(get, urls):
            requests.append(result)
            print(json.dumps(result), flush=True)
    result = dict(symbol=SYMBOL, start_ms=START_MS, end_ms=END_MS, requests=requests,
                  collected_at=dt.datetime.now(UTC).isoformat(), private_account_read=False, orders_enabled=False)
    result['sha256'] = sha(canonical(result))
    atomic_write(folder / 'manifest.json', canonical(result))
    print('INPUT_MANIFEST ' + str(folder / 'manifest.json'), flush=True)
    return folder / 'manifest.json'


def load(path):
    path = Path(path)
    manifest = json.loads(path.read_bytes())
    if sha(canonical({k: v for k, v in manifest.items() if k != 'sha256'})) != manifest['sha256']:
        raise ValueError('INPUT_MANIFEST_HASH')
    for r in manifest['requests']:
        if r.get('status') == 200 and sha((path.parent / r['path']).read_bytes()) != r['sha256']:
            raise ValueError('INPUT_BODY_HASH')
    prices = {}
    for kind in ('klines', 'markPriceKlines'):
        rows = []
        for month in ('2026-07', '2026-08'):
            name = f'{SYMBOL}-1m-{month}.zip'
            body = (path.parent / kind / name).read_bytes()
            check = (path.parent / kind / (name + '.CHECKSUM')).read_bytes()
            rows.extend(parse_klines(body, check, name))
        prices[kind] = {r['time']: r for r in rows if START_MS <= r['time'] <= END_MS}
        if len(prices[kind]) != sum(START_MS <= r['time'] <= END_MS for r in rows):
            raise ValueError('CROSS_MONTH_DUPLICATE')
    funding = []
    for month in ('2026-07', '2026-08'):
        name = f'{SYMBOL}-fundingRate-{month}.zip'
        rows, _ = parse_archive((FUNDING / 'raw' / name).read_bytes(),
            (FUNDING / 'raw' / (name + '.CHECKSUM')).read_bytes(), SYMBOL, month, START_MS, END_MS)
        funding.extend(rows)
    rest = path.parent / 'funding_rest.json'
    exact = {}
    if rest.exists():
        from .perp_funding import validate_events
        exact = {r['funding_time']: r for r in validate_events(json.loads(rest.read_bytes()), SYMBOL, START_MS, END_MS)}
        for f in funding:
            if f['funding_time'] in exact:
                r = exact[f['funding_time']]
                if float(r['rate']) != float(f['rate']):
                    raise ValueError('FUNDING_SOURCE_RATE_CONFLICT')
                f['settlement_mark'] = r['settlement_mark']
    return manifest, prices, funding


if __name__ == '__main__':
    collect()
