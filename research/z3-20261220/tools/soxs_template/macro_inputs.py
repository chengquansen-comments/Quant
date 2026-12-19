"""Independent current-vintage macro evidence; never historical PIT or trade inputs."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request

from tools.data_center.storage import Store, UTC, atomic_write, canonical, day_ms, failure_reason
from tools.data_center.sources import credentials
from .monitor import DATA, ROOT, Evidence

START, END = '2016-10-06', '2026-10-14'
MODE = 'CURRENT_VINTAGE_RELEASE_LAG_PROXY_NOT_PIT'
LOCAL_SERIES = ('DGS2', 'DGS10', 'DTWEXBGS', 'NFCI', 'BAMLH0A0HYM2')
FRED_URL = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFII10&cosd=' + START + '&coed=' + END


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _sha(body):
    return hashlib.sha256(body).hexdigest()


def _digest(value):
    _require(isinstance(value, str) and len(value) == 64 and all(c in '0123456789abcdef' for c in value),
             'INVALID_CONTENT_HASH')
    return value


def _blob(folder, body):
    digest = _sha(body)
    atomic_write(folder / 'raw' / (digest + '.blob'), body)
    return digest


def _local_latest(rows):
    latest = {}
    for row in rows:
        day = dt.datetime.fromtimestamp(row['observation_time'] / 1000, UTC).date().isoformat()
        _require(row['observation_time'] == day_ms(day), 'NON_DAILY_OBSERVATION_TIME')
        if not START <= day <= END:
            continue
        previous = latest.get(day)
        key = (row['vintage_start'], row['collected_at'])
        if previous is None or key > (previous['vintage_start'], previous['collected_at']):
            latest[day] = row
        elif key == (previous['vintage_start'], previous['collected_at']):
            _require(row == previous, 'AMBIGUOUS_LATEST_OBSERVATION:' + day)
    return [latest[day] for day in sorted(latest)]


def _values(rows):
    values, missing, invalid = [], [], []
    for row in rows:
        day = row.get('date') or dt.datetime.fromtimestamp(row['observation_time'] / 1000, UTC).date().isoformat()
        value = row['value']
        if value is None:
            missing.append(day)
        elif isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and row.get('quality', 'PASS') == 'PASS':
            values.append({'date': day, 'value': float(value)})
        else:
            invalid.append(day)
    return values, missing, invalid


def _metadata(name, observed, values, missing, invalid):
    first, last = dt.date.fromisoformat(START), dt.date.fromisoformat(END)
    candidates = [(first + dt.timedelta(days=i)).isoformat() for i in range((last - first).days + 1)
                  if (first + dt.timedelta(days=i)).weekday() in ((4,) if name == 'NFCI' else range(5))]
    return dict(count=len(values), first=values[0]['date'] if values else None,
                last=values[-1]['date'] if values else None, observation_count=len(observed),
                missing_value_dates=missing, missing_value_count=len(missing), invalid_value_dates=invalid,
                calendar_candidate_gaps=sorted(set(candidates) - set(observed)),
                gap_definition='Weekdays (NFCI Fridays), including source holidays and unavailable history; not confirmed missing releases',
                published_at=None, historical_pit=False, visibility=MODE,
                publication_time_status='UNKNOWN_PER_OBSERVATION; source release calendar is only a lag proxy')


def _parse_fred(body):
    decoded = body.decode('utf-8-sig')
    if decoded.lstrip().startswith('{'):
        payload = json.loads(decoded)
        _require(isinstance(payload.get('observations'), list) and payload.get('offset') == 0
                 and payload.get('count') == len(payload['observations']), 'FRED_JSON_INCOMPLETE_OR_SCHEMA')
        observations = [(r['date'], r['value']) for r in payload['observations']]
    else:
        reader = csv.DictReader(io.StringIO(decoded))
        _require(reader.fieldnames in (['observation_date', 'DFII10'], ['DATE', 'DFII10']), 'FRED_CSV_SCHEMA')
        observations = [(r[reader.fieldnames[0]], r['DFII10']) for r in reader]
    rows, seen = [], set()
    for day, value in observations:
        _require(dt.date.fromisoformat(day).isoformat() == day, 'FRED_DATE_FORMAT')
        _require(day not in seen, 'FRED_DUPLICATE_DATE:' + day)
        seen.add(day)
        if START <= day <= END:
            rows.append({'date': day, 'value': None if value in ('', '.') else float(value)})
    _require(rows == sorted(rows, key=lambda r: r['date']), 'FRED_UNSORTED_DATES')
    _require(bool(rows), 'FRED_EMPTY_WINDOW')
    return rows


def _fetch_dfii():
    config = credentials('H:/Quant/config.agent.yaml')
    proxy = config.get('proxy')
    handlers = [urllib.request.ProxyHandler({'http': proxy, 'https': proxy})] if proxy else []
    opener = urllib.request.build_opener(*handlers)
    url, source_url = FRED_URL, FRED_URL
    if config.get('FRED_API_KEY'):
        params = dict(series_id='DFII10', observation_start=START, observation_end=END,
                      file_type='json', sort_order='asc', limit=100000, offset=0)
        source_url = 'https://api.stlouisfed.org/fred/series/observations?' + urllib.parse.urlencode(params)
        # Credentials stay in memory; only the key-free request identity is archived.
        url = source_url + '&api_key=' + urllib.parse.quote(str(config['FRED_API_KEY']), safe='')
    request = urllib.request.Request(url, headers={'User-Agent': 'QuantSaaS-independent-macro-research/1.0'})
    try:
        response = opener.open(request, timeout=45)
    except urllib.error.HTTPError as exc:
        response = exc
    with response:
        return response.read(), {'status': response.code, 'content_type': response.headers.get('Content-Type'),
                                 'response_date': response.headers.get('Date'), 'source_url': source_url}


def collect(folder: Path = ROOT / 'macro_inputs') -> Path:
    folder = Path(folder).resolve()
    now = dt.datetime.now(UTC)
    snapshot = dict(version=1, start=START, end=END, collected_at=now.isoformat(),
                    visibility=MODE, historical_pit=False, orders_enabled=False, series={}, raw_sha256={})
    store, evidence = Store(DATA, read_only=True), Evidence(DATA)
    try:
        for name in LOCAL_SERIES:
            candidates = store.rows('observations', 'source=? AND series=? AND observation_time>=? AND observation_time<=?',
                                    ('fred', name, day_ms(START), day_ms(END)), as_of=int(now.timestamp() * 1000))
            selected = _local_latest(candidates)
            for row in selected:
                evidence.observation(row)
            digest = _blob(folder, canonical(selected))
            snapshot['raw_sha256'][name] = digest
            values, missing, invalid = _values(selected)
            observed = [dt.datetime.fromtimestamp(row['observation_time'] / 1000, UTC).date().isoformat() for row in selected]
            snapshot['series'][name] = dict(rows=values, source='LOCAL_DATA_CENTER_CURRENT_VISIBLE_FRED',
                source_url='https://fred.stlouisfed.org/series/' + name, status='AVAILABLE' if values else 'UNAVAILABLE',
                selected_rows_sha256=digest, raw_refs={r['raw_ref']: evidence.files[r['raw_ref']] for r in selected},
                local_collected_at_min=min((r['collected_at'] for r in selected), default=None),
                local_collected_at_max=max((r['collected_at'] for r in selected), default=None),
                local_published_at_unknown_count=sum(r['published_at'] is None for r in selected),
                selection='Latest (vintage_start,collected_at) per observation date, then finite nonmissing PASS only; no older-value fallback',
                **_metadata(name, observed, values, missing, invalid))
    finally:
        store.close()
    item = dict(rows=[], source='OFFICIAL_FRED_CURRENT_VINTAGE', source_url=FRED_URL, status='UNAVAILABLE',
                **_metadata('DFII10', [], [], [], []))
    snapshot['series']['DFII10'] = item
    try:
        body, response = _fetch_dfii()
        snapshot['raw_sha256']['DFII10'] = _blob(folder, body)
        item['response'] = response
        item['source_url'] = response['source_url']
        _require(response['status'] == 200, 'FRED_HTTP_' + str(response['status']))
        parsed = _parse_fred(body)
        values, missing, invalid = _values(parsed)
        item.update(_metadata('DFII10', [r['date'] for r in parsed], values, missing, invalid))
        item.update(rows=values, status='AVAILABLE' if values else 'UNAVAILABLE')
    except Exception as exc:
        item['error'] = failure_reason(exc)
    content = canonical(snapshot)
    path = folder / 'snapshots' / (_sha(content) + '.json')
    atomic_write(path, content)
    load_snapshot(path)
    return path


def load_snapshot(path: Path) -> dict:
    path = Path(path).resolve()
    digest = _digest(path.stem)
    body = path.read_bytes()
    _require(_sha(body) == digest, 'SNAPSHOT_HASH_MISMATCH')
    snapshot = json.loads(body)
    _require(snapshot['version'] == 1 and snapshot['start'] == START and snapshot['end'] == END
             and snapshot['visibility'] == MODE and snapshot['historical_pit'] is False, 'SNAPSHOT_CONTRACT_MISMATCH')
    _require(set(snapshot['series']) == {*LOCAL_SERIES, 'DFII10'}, 'SNAPSHOT_SERIES_MISMATCH')
    for name, value in snapshot['raw_sha256'].items():
        _require(name in snapshot['series'], 'UNKNOWN_RAW_SERIES')
        raw = (path.parent.parent / 'raw' / (_digest(value) + '.blob')).read_bytes()
        _require(_sha(raw) == value, 'RAW_HASH_MISMATCH:' + name)
    for name, item in snapshot['series'].items():
        previous = ''
        for row in item['rows']:
            day, value = row['date'], row['value']
            _require(dt.date.fromisoformat(day).isoformat() == day and START <= day <= END and previous < day,
                     'DUPLICATE_OR_UNSORTED_DATE:' + name)
            _require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value), 'INVALID_VALUE:' + name)
            previous = day
        _require(item['count'] == len(item['rows']) and item['visibility'] == MODE
                 and item['historical_pit'] is False and item['published_at'] is None, 'SERIES_CONTRACT_MISMATCH:' + name)
        if name in LOCAL_SERIES:
            _require(item['selected_rows_sha256'] == snapshot['raw_sha256'].get(name), 'LOCAL_EVIDENCE_MISSING:' + name)
        elif item['status'] == 'AVAILABLE':
            _require(name in snapshot['raw_sha256'], 'HTTP_EVIDENCE_MISSING')
    return snapshot


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--collect', action='store_true', required=True)
    parser.add_argument('--folder', type=Path, default=ROOT / 'macro_inputs')
    args = parser.parse_args()
    result_path = collect(args.folder)
    result = load_snapshot(result_path)
    print(json.dumps({'snapshot': str(result_path), 'visibility': MODE, 'series': {
        name: {k: item.get(k) for k in ('status', 'count', 'first', 'last', 'missing_value_count', 'error')}
        for name, item in result['series'].items()}}, ensure_ascii=False))
