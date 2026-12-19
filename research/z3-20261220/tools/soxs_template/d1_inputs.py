"""Seal the Alpaca SIP inputs for D1. This entry point only reads market data."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import gzip
import json
import math
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.error import URLError

from tools.data_center.sources import credentials, upstream
from tools.data_center.storage import UTC, atomic_write, canonical
from . import dual_tactical_shorts as direct
from .backtest_catalog import catalog_lock, read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_direction_breadth_inputs import dated_rosters


PATH = direct.ROOT / 'd1_inputs' / 'sip_through_20261123_v1'
FIVE = 5 * direct.MIN
DAILY_START = '2026-06-01'
ETFS = ('SOXX', 'QQQ')


def clock():
    return direct.mark_inputs.schedule(direct.FIRST, direct.CASE)


def visible_rosters(days, rosters):
    # Use only rosters known before the session, with a calendar-day embargo.
    return {day: next(r for r in reversed(rosters) if r['accepted'][:10] < day) for day in days}


def query(api, auth, symbols, timeframe, start, end):
    params = dict(symbols=','.join(symbols), timeframe=timeframe, start=start, end=end,
                  adjustment='split', feed='sip', limit=10000, sort='asc')
    pages, seen = [], set()
    while True:
        url = f'{api.MARKET_DATA_BASE}/v2/stocks/bars?{urlencode(params)}'
        for attempt in range(3):
            try:
                data = api.request_json(url, *auth)
                break
            except (TimeoutError, URLError):
                if attempt == 2:
                    raise
        if not isinstance(data.get('bars'), dict) or data['bars'].keys() - set(symbols):
            raise ValueError('D1_SIP_SYMBOL_MISMATCH')
        pages.append(data)
        token = data.get('next_page_token')
        if not token:
            return dict(request={k: v for k, v in params.items() if k != 'page_token'}, pages=pages)
        if token in seen or len(pages) >= 25:
            raise ValueError('D1_SIP_PAGINATION')
        seen.add(token)
        params['page_token'] = token


def fetch():
    PATH.mkdir(parents=True, exist_ok=True)
    with catalog_lock(PATH):
        manifest = PATH / 'manifest.json'
        if manifest.is_file():
            verify_hashes(read_json(manifest)['files'])
            return manifest
        config = credentials(Path(__file__).resolve().parents[2] / 'config.agent.yaml')
        auth = tuple(config.get(k) for k in ('APCA_API_KEY_ID', 'APCA_API_SECRET_KEY'))
        if not all(auth):
            raise ValueError('D1_SIP_CREDENTIALS_UNAVAILABLE')
        if proxy := config.get('proxy'):
            os.environ['HTTPS_PROXY'] = proxy
        api = upstream('broad_universe')
        schedule = clock()
        rosters, evidence = dated_rosters()
        chosen = visible_rosters(schedule, rosters)
        days = list(schedule)
        daily_end = datetime.fromtimestamp(schedule[direct.CASE][1]/1000, UTC).isoformat()
        jobs = [('daily', ETFS, '1Day', f'{DAILY_START}T00:00:00+00:00', daily_end)]
        for i in range(0, len(days), 5):
            batch = days[i:i+5]
            names = set(ETFS).union(*(chosen[d]['weights'] for d in batch))
            start = datetime.fromtimestamp(schedule[batch[0]][0]/1000, UTC).isoformat()
            end = datetime.fromtimestamp(schedule[batch[-1]][1]/1000, UTC).isoformat()
            jobs.append((batch[0], sorted(names), '5Min', start, end))

        def archive(job):
            name, *params = job
            path = PATH / f'{name}.json.gz'
            if not path.is_file():
                payload = query(api, auth, *params)
                atomic_write(path, gzip.compress(canonical(payload), mtime=0))
            else:
                request = json.loads(gzip.decompress(path.read_bytes()))['request']
                symbols, timeframe, start, end = params
                if (request['symbols'], request['timeframe'], request['start'], request['end'], request['feed'],
                    request['adjustment']) != (','.join(symbols), timeframe, start, end, 'sip', 'split'):
                    raise ValueError('D1_SIP_ARCHIVE_REQUEST_MISMATCH')
            print('D1 SIP', name, flush=True)
            return str(path), sha(path)

        with ThreadPoolExecutor(max_workers=4) as pool:
            files = dict(pool.map(archive, jobs))
        save(PATH, manifest.name, dict(files={**evidence, **files}, response_files=list(files),
                                      collected_at=datetime.now(UTC).isoformat(), feed='sip', adjustment='split'))
        return manifest


def bar_prices(item):
    opening, high, low, close = (float(item[k]) for k in 'ohlc')
    if not (0 < low <= min(opening, close) <= max(opening, close) <= high < math.inf):
        raise ValueError('D1_SIP_INVALID_OHLC')
    return opening, close


def load():
    manifest = PATH / 'manifest.json'
    record = read_json(manifest)
    evidence = {**record['files'], str(manifest): sha(manifest)}
    verify_hashes(evidence)
    schedule = clock()
    rosters, roster_hashes = dated_rosters()
    if any(evidence.get(p) != hashed for p, hashed in roster_hashes.items()):
        raise ValueError('D1_SIP_ROSTER_HASH_MISMATCH')
    chosen = visible_rosters(schedule, rosters)
    minutes = {name: {} for name in set(ETFS).union(*(r['weights'] for r in chosen.values()))}
    daily = {name: {} for name in ETFS}
    for path in record['response_files']:
        payload = json.loads(gzip.decompress(Path(path).read_bytes()))
        is_daily = payload['request']['timeframe'] == '1Day'
        for page in payload['pages']:
            for name, rows in page['bars'].items():
                for row in rows:
                    day = row['t'][:10]
                    if is_daily:
                        if day in daily[name] or day > direct.CASE:
                            raise ValueError('D1_SIP_DAILY_DUPLICATE_OR_LOOKAHEAD')
                        daily[name][day] = bar_prices(row)[1]
                        continue
                    if day not in schedule or name not in chosen[day]['weights'] and name not in ETFS:
                        continue
                    stamp = int(datetime.fromisoformat(row['t'].replace('Z', '+00:00')).timestamp()*1000)
                    start, end = schedule[day]
                    if not start <= stamp < end:
                        continue
                    if (stamp-start) % FIVE or stamp in minutes[name]:
                        raise ValueError('D1_SIP_INTRADAY_DUPLICATE_OR_CLOCK')
                    minutes[name][stamp] = bar_prices(row)
    return schedule, chosen, minutes, daily, evidence


if __name__ == '__main__':
    print(fetch())
